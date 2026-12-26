"""Camada de persistência PostgreSQL compartilhada do MogCounter AI."""

import datetime
import random
import re
import asyncpg

import config
from utils.tiers import (
    CARD_FINISHES,
    CARD_OPACITIES,
    SHOP_ITEMS,
    TAGLINE_MAX_LEN,
    calculate_daily_reward,
    calculate_duel_tax,
    calculate_mog_steal,
    calculate_transfer_tax,
    get_aura_tier,
)
from version import SEASON_LABEL, VERSION

# Cache de rastreamento de mogs consecutivos em memória
tracking_cache = {
    "last_mogged_id": None,
    "consecutive_count": 0,
}

pool: asyncpg.Pool | None = None

_MOGS_NEW_COLUMNS = (
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS mogs_given INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS mogs_received INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS duels_won INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS duels_lost INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS win_streak INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS best_streak INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS peak_aura INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS shield_until TIMESTAMPTZ DEFAULT NULL",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS bounty INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS last_daily DATE DEFAULT NULL",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS daily_streak INTEGER DEFAULT 0",
    "ALTER TABLE mogs ADD COLUMN IF NOT EXISTS avatar_url TEXT DEFAULT ''",
)

_PREFS_NEW_COLUMNS = (
    "ALTER TABLE user_preferences ADD COLUMN IF NOT EXISTS finish TEXT DEFAULT 'matte'",
    "ALTER TABLE user_preferences ADD COLUMN IF NOT EXISTS bg_opacity TEXT DEFAULT 'subtle'",
    "ALTER TABLE user_preferences ADD COLUMN IF NOT EXISTS tagline TEXT DEFAULT ''",
    "ALTER TABLE user_preferences ADD COLUMN IF NOT EXISTS bg_blob BYTEA DEFAULT NULL",
    "ALTER TABLE user_preferences ADD COLUMN IF NOT EXISTS bg_mime TEXT DEFAULT ''",
    "ALTER TABLE user_preferences ADD COLUMN IF NOT EXISTS bg_updated_at TIMESTAMPTZ DEFAULT NULL",
)


async def init_db() -> asyncpg.Pool | None:
    """Inicializa o pool único de conexões PostgreSQL e garante o schema (idempotente)."""
    global pool
    if pool is not None:
        return pool

    if not config.DATABASE_URL:
        print("❌ ERRO CRÍTICO: Variável DATABASE_URL não encontrada no .env!")
        return None

    pool = await asyncpg.create_pool(config.DATABASE_URL, min_size=1, max_size=10)

    async with pool.acquire() as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS mogs (
                user_id TEXT PRIMARY KEY,
                user_name TEXT,
                aura INTEGER DEFAULT 0
            )
        """)
        for ddl in _MOGS_NEW_COLUMNS:
            await db.execute(ddl)

        await db.execute(
            "UPDATE mogs SET peak_aura = GREATEST(COALESCE(peak_aura, 0), aura) "
            "WHERE aura > COALESCE(peak_aura, 0)"
        )

        await db.execute("""
            CREATE TABLE IF NOT EXISTS daily_farms (
                user_id TEXT,
                farm_date DATE,
                farm_count INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, farm_date)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id TEXT PRIMARY KEY,
                card_color TEXT,
                background_url TEXT
            )
        """)
        for ddl in _PREFS_NEW_COLUMNS:
            await db.execute(ddl)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_items (
                user_id TEXT NOT NULL,
                item_key TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, item_key)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS aura_ledger (
                id SERIAL PRIMARY KEY,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                event_type TEXT NOT NULL,
                actor_id TEXT,
                actor_name TEXT,
                target_id TEXT,
                target_name TEXT,
                delta INTEGER DEFAULT 0,
                details TEXT DEFAULT ''
            )
        """)
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_aura_ledger_created_at "
            "ON aura_ledger (created_at DESC, id DESC)"
        )
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_aura_ledger_actor_id "
            "ON aura_ledger (actor_id)"
        )
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_aura_ledger_target_id "
            "ON aura_ledger (target_id)"
        )
        await db.execute("""
            CREATE TABLE IF NOT EXISTS season_history (
                season_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id TEXT,
                user_name TEXT,
                aura INTEGER,
                rank INTEGER
            )
        """)

    print(f"🗄️ Banco de Dados (PostgreSQL · Patch {VERSION} · {SEASON_LABEL}) inicializado via Pool compartilhado!")
    return pool


async def close_db() -> None:
    """Encerra o pool de conexões graciosamente."""
    global pool
    if pool is not None:
        await pool.close()
        pool = None
        print("🗄️ Pool do PostgreSQL encerrado.")


def track_consecutive(user_id) -> int:
    """Verifica se o usuário é o mesmo da última moggada."""
    uid = str(user_id)
    if tracking_cache["last_mogged_id"] == uid:
        tracking_cache["consecutive_count"] += 1
    else:
        tracking_cache["last_mogged_id"] = uid
        tracking_cache["consecutive_count"] = 1

    return tracking_cache["consecutive_count"]


async def _ensure_user(db: asyncpg.Connection, user_id: str, user_name: str) -> None:
    await db.execute(
        "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) "
        "ON CONFLICT (user_id) DO NOTHING",
        user_id,
        user_name,
    )


async def _lock_two_users(
    db: asyncpg.Connection,
    first_user: tuple[str, str],
    second_user: tuple[str, str],
) -> tuple[asyncpg.Record, asyncpg.Record]:
    """Garante existência e adquire locks FOR UPDATE em ordem crescente de user_id."""
    id_a, _ = first_user
    id_b, _ = second_user
    ordered = sorted({id_a: first_user, id_b: second_user}.items(), key=lambda item: item[0])

    for uid, (_, uname) in ordered:
        await _ensure_user(db, uid, uname)

    locked: dict[str, asyncpg.Record] = {}
    for uid, _ in ordered:
        row = await db.fetchrow(
            "SELECT *, (shield_until IS NOT NULL AND shield_until > NOW()) AS shield_active "
            "FROM mogs WHERE user_id = $1 FOR UPDATE",
            uid,
        )
        if row is not None:
            locked[uid] = row

    return locked[id_a], locked[id_b]


async def _consume_item(db: asyncpg.Connection, user_id: str, item_key: str) -> bool:
    """Consome atomicamente 1 unidade de um item dentro da transação ativa."""
    row = await db.fetchrow(
        """
        UPDATE user_items
        SET quantity = quantity - 1
        WHERE user_id = $1 AND item_key = $2 AND quantity > 0
        RETURNING quantity
        """,
        str(user_id),
        item_key,
    )
    return row is not None


async def _log_ledger(
    db: asyncpg.Connection,
    event_type: str,
    actor_id: str | None,
    actor_name: str | None,
    target_id: str | None,
    target_name: str | None,
    delta: int = 0,
    details: str = "",
) -> None:
    """Registra evento auditável no aura_ledger dentro da transação corrente."""
    await db.execute(
        """
        INSERT INTO aura_ledger (event_type, actor_id, actor_name, target_id, target_name, delta, details)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        """,
        event_type,
        str(actor_id) if actor_id is not None else None,
        actor_name,
        str(target_id) if target_id is not None else None,
        target_name,
        int(delta),
        details or "",
    )


async def process_mog(attacker_id, attacker_name, target_id, target_name) -> dict:
    """
    Processa um !mog com suporte a Escudo, Amuleto Crítico, Reversal, Crítico e Bounty.
    `delta` reflete a variação da aura do atacante pelo mog (negativo em Reversal, 0 se bloqueado).
    `bounty_claimed` é reportado separadamente e já está somado em `attacker_aura`.
    """
    empty = {
        "outcome": "error",
        "attacker_aura": 0,
        "target_aura": 0,
        "delta": 0,
        "bounty_claimed": 0,
        "used_crit_charm": False,
        "attacker_streak": 0,
    }
    atk_id = str(attacker_id)
    tgt_id = str(target_id)
    if pool is None or atk_id == tgt_id:
        return empty

    async with pool.acquire() as db:
        async with db.transaction():
            atk_row, tgt_row = await _lock_two_users(
                db, (atk_id, attacker_name), (tgt_id, target_name)
            )
            attacker_aura = int(atk_row["aura"] or 0)
            target_aura = int(tgt_row["aura"] or 0)
            attacker_streak = int(atk_row["win_streak"] or 0)

            # 1) Escudo do alvo bloqueia o mog antes do consumo do Amuleto Crítico
            if bool(tgt_row["shield_active"]):
                await db.execute(
                    "UPDATE mogs SET user_name = $1 WHERE user_id = $2",
                    attacker_name,
                    atk_id,
                )
                await db.execute(
                    "UPDATE mogs SET shield_until = NULL, user_name = $1 WHERE user_id = $2",
                    target_name,
                    tgt_id,
                )
                await _log_ledger(
                    db,
                    "shield_blocked",
                    atk_id,
                    attacker_name,
                    tgt_id,
                    target_name,
                    0,
                    "Escudo de Aura consumido",
                )
                return {
                    "outcome": "shielded",
                    "attacker_aura": attacker_aura,
                    "target_aura": target_aura,
                    "delta": 0,
                    "bounty_claimed": 0,
                    "used_crit_charm": False,
                    "attacker_streak": attacker_streak,
                }

            # 2) Consome Amuleto Crítico se o atacante possuir
            used_crit_charm = await _consume_item(db, atk_id, "crit_charm")
            diff = target_aura - attacker_aura

            # 3) Reversal (anulado por Amuleto Crítico)
            if not used_crit_charm and diff > 0 and random.random() < 0.33:
                new_atk = attacker_aura - 1
                new_tgt = target_aura + 1
                new_tgt_streak = int(tgt_row["win_streak"] or 0) + 1

                await db.execute(
                    """
                    UPDATE mogs
                    SET aura = $1,
                        user_name = $2,
                        win_streak = 0,
                        mogs_received = COALESCE(mogs_received, 0) + 1
                    WHERE user_id = $3
                    """,
                    new_atk,
                    attacker_name,
                    atk_id,
                )
                await db.execute(
                    """
                    UPDATE mogs
                    SET aura = $1,
                        user_name = $2,
                        win_streak = $3,
                        best_streak = GREATEST(COALESCE(best_streak, 0), $3),
                        peak_aura = GREATEST(COALESCE(peak_aura, 0), $1),
                        mogs_given = COALESCE(mogs_given, 0) + 1
                    WHERE user_id = $4
                    """,
                    new_tgt,
                    target_name,
                    new_tgt_streak,
                    tgt_id,
                )
                await _log_ledger(
                    db,
                    "reversal",
                    atk_id,
                    attacker_name,
                    tgt_id,
                    target_name,
                    -1,
                    "Reversal aplicado",
                )
                return {
                    "outcome": "reversal",
                    "attacker_aura": new_atk,
                    "target_aura": new_tgt,
                    "delta": -1,
                    "bounty_claimed": 0,
                    "used_crit_charm": False,
                    "attacker_streak": 0,
                }

            # 4) Mog normal ou crítico + reivindicação de bounty
            crit_chance = 0.35 if used_crit_charm else 0.10
            is_crit = random.random() < crit_chance
            roubo = calculate_mog_steal(attacker_aura, target_aura, crit=is_crit)
            bounty_claimed = max(0, int(tgt_row["bounty"] or 0))

            new_atk = attacker_aura + roubo + bounty_claimed
            new_tgt = target_aura - roubo
            new_atk_streak = attacker_streak + 1

            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    mogs_given = COALESCE(mogs_given, 0) + 1,
                    win_streak = $3,
                    best_streak = GREATEST(COALESCE(best_streak, 0), $3),
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $4
                """,
                new_atk,
                attacker_name,
                new_atk_streak,
                atk_id,
            )
            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    mogs_received = COALESCE(mogs_received, 0) + 1,
                    win_streak = 0,
                    bounty = 0,
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $3
                """,
                new_tgt,
                target_name,
                tgt_id,
            )

            detail_parts = []
            if is_crit:
                detail_parts.append("crit")
            if used_crit_charm:
                detail_parts.append("crit_charm")
            await _log_ledger(
                db,
                "mog",
                atk_id,
                attacker_name,
                tgt_id,
                target_name,
                roubo,
                ",".join(detail_parts),
            )
            if bounty_claimed > 0:
                await _log_ledger(
                    db,
                    "bounty",
                    atk_id,
                    attacker_name,
                    tgt_id,
                    target_name,
                    bounty_claimed,
                    f"Bounty coletado de {target_name}",
                )

            return {
                "outcome": "crit" if is_crit else "mog",
                "attacker_aura": new_atk,
                "target_aura": new_tgt,
                "delta": roubo,
                "bounty_claimed": bounty_claimed,
                "used_crit_charm": used_crit_charm,
                "attacker_streak": new_atk_streak,
            }


async def add_mog(user_id, user_name, amount: int = -1, reason: str = "rollem_bad") -> int:
    """Adiciona ou remove aura diretamente (ex.: eventos do Rollem), atualizando peak_aura e ledger."""
    if pool is None:
        return 0

    uid = str(user_id)
    delta = int(amount)
    async with pool.acquire() as db:
        async with db.transaction():
            await _ensure_user(db, uid, user_name)
            row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", uid
            )
            current_aura = int(row["aura"] or 0) if row else 0
            new_aura = current_aura + delta

            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $3
                """,
                new_aura,
                user_name,
                uid,
            )
            await _log_ledger(db, reason, uid, user_name, None, None, delta, reason)
            return new_aura


async def process_cassino(user_id, user_name, bet_amount: int) -> dict:
    """Processa aposta no cassino com suporte a Moeda Viciada (60%) e Jackpot (2.5x)."""
    if pool is None:
        return {"status": "error", "new_aura": 0, "delta": 0, "used_lucky_coin": False}

    uid = str(user_id)
    bet = int(bet_amount)
    async with pool.acquire() as db:
        async with db.transaction():
            await _ensure_user(db, uid, user_name)
            row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", uid
            )
            current_aura = int(row["aura"] or 0) if row else 0

            if bet <= 0 or current_aura < bet:
                return {
                    "status": "insufficient",
                    "new_aura": current_aura,
                    "delta": 0,
                    "used_lucky_coin": False,
                }

            used_lucky_coin = await _consume_item(db, uid, "lucky_coin")
            win_chance = 0.60 if used_lucky_coin else 0.50

            if random.random() < win_chance:
                if random.random() < 0.05:
                    status = "jackpot"
                    delta = max(bet + 1, int(bet * 2.5))
                else:
                    status = "win"
                    delta = bet
            else:
                status = "loss"
                delta = -bet

            new_aura = current_aura + delta
            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $3
                """,
                new_aura,
                user_name,
                uid,
            )
            coin_tag = ", moeda" if used_lucky_coin else ""
            await _log_ledger(
                db,
                "cassino",
                uid,
                user_name,
                None,
                None,
                delta,
                f"{status} (aposta {bet}{coin_tag})",
            )
            return {
                "status": status,
                "new_aura": new_aura,
                "delta": delta,
                "used_lucky_coin": used_lucky_coin,
            }


async def process_daily_farm(user_id, user_name) -> tuple[bool, int, int]:
    """Processa ganho diário por sorte alta no Rollem (máx. 2/dia)."""
    if pool is None:
        return False, 0, 0

    uid = str(user_id)
    async with pool.acquire() as db:
        await _ensure_user(db, uid, user_name)

        async with db.transaction():
            today = datetime.date.today()

            await db.execute(
                "INSERT INTO daily_farms (user_id, farm_date, farm_count) VALUES ($1, $2, 0) "
                "ON CONFLICT (user_id, farm_date) DO NOTHING",
                uid,
                today,
            )
            farm_row = await db.fetchrow(
                "SELECT farm_count FROM daily_farms WHERE user_id = $1 AND farm_date = $2 FOR UPDATE",
                uid,
                today,
            )
            current_count = int(farm_row["farm_count"] or 0) if farm_row else 0

            if current_count >= 2:
                aura_row = await db.fetchrow(
                    "SELECT aura FROM mogs WHERE user_id = $1", uid
                )
                current_aura = int(aura_row["aura"] or 0) if aura_row else 0
                return False, current_aura, 0

            new_count = current_count + 1
            await db.execute(
                "UPDATE daily_farms SET farm_count = $1 WHERE user_id = $2 AND farm_date = $3",
                new_count,
                uid,
                today,
            )

            aura_row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", uid
            )
            current_aura = int(aura_row["aura"] or 0) if aura_row else 0
            new_aura = current_aura + 1

            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $3
                """,
                new_aura,
                user_name,
                uid,
            )
            await _log_ledger(
                db,
                "rollem_luck",
                uid,
                user_name,
                None,
                None,
                1,
                f"Farm diário {new_count}/2",
            )
            return True, new_aura, 2 - new_count


async def claim_daily(user_id, user_name) -> dict:
    """Resgata recompensa diária progressiva (3 até 8 aura conforme streak)."""
    if pool is None:
        return {"claimed": False, "reward": 0, "streak": 0, "new_aura": 0}

    uid = str(user_id)
    async with pool.acquire() as db:
        async with db.transaction():
            await _ensure_user(db, uid, user_name)
            row = await db.fetchrow(
                "SELECT aura, last_daily, daily_streak FROM mogs WHERE user_id = $1 FOR UPDATE",
                uid,
            )
            current_aura = int(row["aura"] or 0)
            last_daily = row["last_daily"]
            current_streak = int(row["daily_streak"] or 0)
            today = datetime.date.today()

            if last_daily == today:
                return {
                    "claimed": False,
                    "reward": 0,
                    "streak": current_streak,
                    "new_aura": current_aura,
                }

            if last_daily == today - datetime.timedelta(days=1):
                new_streak = current_streak + 1
            else:
                new_streak = 1

            reward = calculate_daily_reward(new_streak)
            new_aura = current_aura + reward

            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    last_daily = $3,
                    daily_streak = $4,
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $5
                """,
                new_aura,
                user_name,
                today,
                new_streak,
                uid,
            )
            await _log_ledger(
                db,
                "daily",
                uid,
                user_name,
                None,
                None,
                reward,
                f"Streak dia {new_streak}",
            )
            return {
                "claimed": True,
                "reward": reward,
                "streak": new_streak,
                "new_aura": new_aura,
            }


async def transfer_aura(
    sender_id, sender_name, receiver_id, receiver_name, amount: int
) -> dict:
    """Transfere aura entre usuários aplicando taxa de 5% para valores >= 20."""
    empty = {
        "ok": False,
        "reason": "error",
        "sender_aura": 0,
        "receiver_aura": 0,
        "net_amount": 0,
        "tax": 0,
    }
    s_id = str(sender_id)
    r_id = str(receiver_id)
    amt = int(amount)

    if pool is None:
        empty["reason"] = "db_unavailable"
        return empty
    if s_id == r_id:
        empty["reason"] = "self_transfer"
        return empty
    if amt <= 0:
        empty["reason"] = "invalid_amount"
        return empty

    async with pool.acquire() as db:
        async with db.transaction():
            s_row, r_row = await _lock_two_users(
                db, (s_id, sender_name), (r_id, receiver_name)
            )
            sender_aura = int(s_row["aura"] or 0)
            receiver_aura = int(r_row["aura"] or 0)

            if sender_aura < amt:
                return {
                    "ok": False,
                    "reason": "insufficient",
                    "sender_aura": sender_aura,
                    "receiver_aura": receiver_aura,
                    "net_amount": 0,
                    "tax": 0,
                }

            tax, net_amount = calculate_transfer_tax(amt)
            new_sender = sender_aura - amt
            new_receiver = receiver_aura + net_amount

            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                new_sender,
                sender_name,
                s_id,
            )
            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $3
                """,
                new_receiver,
                receiver_name,
                r_id,
            )
            await _log_ledger(
                db,
                "transfer",
                s_id,
                sender_name,
                r_id,
                receiver_name,
                net_amount,
                f"bruto={amt}, taxa={tax}",
            )
            return {
                "ok": True,
                "reason": "",
                "sender_aura": new_sender,
                "receiver_aura": new_receiver,
                "net_amount": net_amount,
                "tax": tax,
            }


async def place_bounty(
    placer_id, placer_name, target_id, target_name, amount: int
) -> dict:
    """Coloca recompensa (mín. 5 aura) sobre a cabeça de outro usuário."""
    p_id = str(placer_id)
    t_id = str(target_id)
    amt = int(amount)

    if pool is None:
        return {"ok": False, "reason": "db_unavailable", "placer_aura": 0, "target_bounty": 0}
    if p_id == t_id:
        return {"ok": False, "reason": "self_bounty", "placer_aura": 0, "target_bounty": 0}
    if amt < 5:
        return {"ok": False, "reason": "min_amount", "placer_aura": 0, "target_bounty": 0}

    async with pool.acquire() as db:
        async with db.transaction():
            p_row, t_row = await _lock_two_users(
                db, (p_id, placer_name), (t_id, target_name)
            )
            placer_aura = int(p_row["aura"] or 0)
            current_bounty = int(t_row["bounty"] or 0)

            if placer_aura < amt:
                return {
                    "ok": False,
                    "reason": "insufficient",
                    "placer_aura": placer_aura,
                    "target_bounty": current_bounty,
                }

            new_placer_aura = placer_aura - amt
            new_target_bounty = current_bounty + amt

            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                new_placer_aura,
                placer_name,
                p_id,
            )
            await db.execute(
                "UPDATE mogs SET bounty = $1, user_name = $2 WHERE user_id = $3",
                new_target_bounty,
                target_name,
                t_id,
            )
            await _log_ledger(
                db,
                "bounty_placed",
                p_id,
                placer_name,
                t_id,
                target_name,
                -amt,
                f"Recompensa total: {new_target_bounty}",
            )
            return {
                "ok": True,
                "reason": "",
                "placer_aura": new_placer_aura,
                "target_bounty": new_target_bounty,
            }


async def get_active_bounties(limit: int = 10) -> list[dict]:
    """Lista os usuários com recompensas ativas ordenados pelo maior bounty."""
    if pool is None:
        return []

    safe_limit = max(1, min(100, int(limit)))
    async with pool.acquire() as db:
        rows = await db.fetch(
            """
            SELECT user_id, user_name, aura, COALESCE(bounty, 0) AS bounty
            FROM mogs
            WHERE COALESCE(bounty, 0) > 0
            ORDER BY bounty DESC, aura DESC
            LIMIT $1
            """,
            safe_limit,
        )
        return [
            {
                "user_id": row["user_id"],
                "user_name": row["user_name"],
                "aura": int(row["aura"] or 0),
                "bounty": int(row["bounty"] or 0),
            }
            for row in rows
        ]


async def buy_item(user_id, user_name, item_key: str) -> dict:
    """Compra um item da loja (Escudo ativa diretamente por 2h; demais vão ao inventário)."""
    key = str(item_key).strip().lower()
    item = SHOP_ITEMS.get(key)
    if item is None:
        return {"ok": False, "reason": "unknown_item", "item_name": "", "price": 0, "new_aura": 0}

    name = item["name"]
    price = int(item["price"])
    if pool is None:
        return {"ok": False, "reason": "db_unavailable", "item_name": name, "price": price, "new_aura": 0}

    uid = str(user_id)
    async with pool.acquire() as db:
        async with db.transaction():
            await _ensure_user(db, uid, user_name)
            row = await db.fetchrow(
                "SELECT aura, (shield_until IS NOT NULL AND shield_until > NOW()) AS shield_active "
                "FROM mogs WHERE user_id = $1 FOR UPDATE",
                uid,
            )
            current_aura = int(row["aura"] or 0)

            if key == "shield" and bool(row["shield_active"]):
                return {
                    "ok": False,
                    "reason": "shield_already_active",
                    "item_name": name,
                    "price": price,
                    "new_aura": current_aura,
                }

            if current_aura < price:
                return {
                    "ok": False,
                    "reason": "insufficient",
                    "item_name": name,
                    "price": price,
                    "new_aura": current_aura,
                }

            new_aura = current_aura - price
            if key == "shield":
                await db.execute(
                    "UPDATE mogs SET aura = $1, user_name = $2, "
                    "shield_until = NOW() + INTERVAL '2 hours' WHERE user_id = $3",
                    new_aura,
                    user_name,
                    uid,
                )
            else:
                await db.execute(
                    "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                    new_aura,
                    user_name,
                    uid,
                )
                await db.execute(
                    """
                    INSERT INTO user_items (user_id, item_key, quantity)
                    VALUES ($1, $2, 1)
                    ON CONFLICT (user_id, item_key)
                    DO UPDATE SET quantity = user_items.quantity + 1
                    """,
                    uid,
                    key,
                )

            await _log_ledger(
                db,
                "shop_buy",
                uid,
                user_name,
                None,
                None,
                -price,
                f"Comprou {name} ({key})",
            )
            return {
                "ok": True,
                "reason": "",
                "item_name": name,
                "price": price,
                "new_aura": new_aura,
            }


async def get_inventory(user_id) -> dict:
    """Retorna os itens consumíveis e o status do Escudo de Aura de um usuário."""
    if pool is None:
        return {"items": {}, "shield_until": None, "shield_active": False}

    uid = str(user_id)
    async with pool.acquire() as db:
        mog_row = await db.fetchrow(
            "SELECT shield_until, (shield_until IS NOT NULL AND shield_until > NOW()) AS shield_active "
            "FROM mogs WHERE user_id = $1",
            uid,
        )
        item_rows = await db.fetch(
            "SELECT item_key, quantity FROM user_items WHERE user_id = $1 AND quantity > 0",
            uid,
        )
        return {
            "items": {row["item_key"]: int(row["quantity"]) for row in item_rows},
            "shield_until": mog_row["shield_until"] if mog_row else None,
            "shield_active": bool(mog_row["shield_active"]) if mog_row else False,
        }


async def process_duel(
    attacker_id,
    attacker_name,
    target_id,
    target_name,
    bet_amount: int,
    winner_id_override=None,
) -> dict:
    """Processa duelo clássico ou tático (via winner_id_override) com taxa de queima de 5%."""
    error = {
        "status": "error",
        "winner_id": None,
        "attacker_aura": 0,
        "target_aura": 0,
        "net_gain": 0,
        "tax": 0,
    }
    atk_id = str(attacker_id)
    tgt_id = str(target_id)
    bet = int(bet_amount)

    if pool is None or atk_id == tgt_id or bet <= 0:
        return error

    override_str: str | None = None
    if winner_id_override is not None:
        override_str = str(winner_id_override)
        if override_str not in (atk_id, tgt_id):
            return error

    async with pool.acquire() as db:
        async with db.transaction():
            atk_row, tgt_row = await _lock_two_users(
                db, (atk_id, attacker_name), (tgt_id, target_name)
            )
            atk_aura = int(atk_row["aura"] or 0)
            tgt_aura = int(tgt_row["aura"] or 0)

            if atk_aura < bet or tgt_aura < bet:
                return {
                    "status": "insufficient",
                    "winner_id": None,
                    "attacker_aura": atk_aura,
                    "target_aura": tgt_aura,
                    "net_gain": 0,
                    "tax": 0,
                }

            winner_id = override_str if override_str is not None else random.choice([atk_id, tgt_id])
            tax, net_gain = calculate_duel_tax(bet)

            if winner_id == atk_id:
                new_atk = atk_aura + net_gain
                new_tgt = tgt_aura - bet
                atk_won, tgt_won = 1, 0
                new_atk_streak = int(atk_row["win_streak"] or 0) + 1
                new_tgt_streak = 0
                winner_name = attacker_name
                loser_id, loser_name = tgt_id, target_name
            else:
                new_atk = atk_aura - bet
                new_tgt = tgt_aura + net_gain
                atk_won, tgt_won = 0, 1
                new_atk_streak = 0
                new_tgt_streak = int(tgt_row["win_streak"] or 0) + 1
                winner_name = target_name
                loser_id, loser_name = atk_id, attacker_name

            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    duels_won = COALESCE(duels_won, 0) + $3,
                    duels_lost = COALESCE(duels_lost, 0) + $4,
                    win_streak = $5,
                    best_streak = GREATEST(COALESCE(best_streak, 0), $5),
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $6
                """,
                new_atk,
                attacker_name,
                atk_won,
                tgt_won,
                new_atk_streak,
                atk_id,
            )
            await db.execute(
                """
                UPDATE mogs
                SET aura = $1,
                    user_name = $2,
                    duels_won = COALESCE(duels_won, 0) + $3,
                    duels_lost = COALESCE(duels_lost, 0) + $4,
                    win_streak = $5,
                    best_streak = GREATEST(COALESCE(best_streak, 0), $5),
                    peak_aura = GREATEST(COALESCE(peak_aura, 0), $1)
                WHERE user_id = $6
                """,
                new_tgt,
                target_name,
                tgt_won,
                atk_won,
                new_tgt_streak,
                tgt_id,
            )
            await _log_ledger(
                db,
                "duel",
                winner_id,
                winner_name,
                loser_id,
                loser_name,
                net_gain,
                f"aposta={bet}, taxa={tax}",
            )
            return {
                "status": "ok",
                "winner_id": winner_id,
                "attacker_aura": new_atk,
                "target_aura": new_tgt,
                "net_gain": net_gain,
                "tax": tax,
            }


def _clean_tagline(val: str | None) -> str:
    """Remove quebras de linha/controle, colapsa espaços e limita a TAGLINE_MAX_LEN."""
    if not val:
        return ""
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(val))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:TAGLINE_MAX_LEN].rstrip()


def _default_card_preferences(uid: str) -> dict:
    return {
        "user_id": uid,
        "card_color": "",
        "background_url": "",
        "has_bg_blob": False,
        "bg_version": 0,
        "finish": "matte",
        "bg_opacity": "subtle",
        "tagline": "",
    }


def _prefs_row_to_dict(uid: str, row: asyncpg.Record | None) -> dict:
    prefs = _default_card_preferences(uid)
    if not row:
        return prefs

    finish = row["finish"]
    bg_opacity = row["bg_opacity"]
    has_bg_blob = bool(row["has_bg_blob"])
    bg_updated_at = row["bg_updated_at"]

    prefs["card_color"] = row["card_color"] or ""
    prefs["background_url"] = row["background_url"] or ""
    prefs["has_bg_blob"] = has_bg_blob
    prefs["bg_version"] = (
        int(bg_updated_at.timestamp())
        if has_bg_blob and bg_updated_at is not None
        else 0
    )
    prefs["finish"] = finish if finish in CARD_FINISHES else "matte"
    prefs["bg_opacity"] = bg_opacity if bg_opacity in CARD_OPACITIES else "subtle"
    prefs["tagline"] = _clean_tagline(row["tagline"])
    return prefs


async def update_user_avatar(user_id, user_name: str, avatar_url: str) -> None:
    """Atualiza o avatar_url de um usuário já existente em mogs sem criar novos registros."""
    url = (avatar_url or "").strip()
    if pool is None or not url or not url.startswith("https://"):
        return

    async with pool.acquire() as db:
        await db.execute(
            "UPDATE mogs SET avatar_url = $2 WHERE user_id = $1",
            str(user_id),
            url,
        )


async def get_card_preferences(user_id) -> dict:
    """Retorna as preferências visuais do card de um usuário (com defaults semânticos)."""
    uid = str(user_id)
    if pool is None:
        return _default_card_preferences(uid)

    async with pool.acquire() as db:
        row = await db.fetchrow(
            """
            SELECT
                card_color,
                background_url,
                finish,
                bg_opacity,
                tagline,
                (bg_blob IS NOT NULL) AS has_bg_blob,
                bg_updated_at
            FROM user_preferences
            WHERE user_id = $1
            """,
            uid,
        )
        return _prefs_row_to_dict(uid, row)


async def get_card_bg_blob(user_id) -> tuple[bytes, str] | None:
    """Retorna (bytes, mime_type) da imagem de fundo persistida no banco, se existir."""
    if pool is None:
        return None

    uid = str(user_id)
    async with pool.acquire() as db:
        row = await db.fetchrow(
            "SELECT bg_blob, bg_mime FROM user_preferences "
            "WHERE user_id = $1 AND bg_blob IS NOT NULL",
            uid,
        )
        if not row or row["bg_blob"] is None:
            return None
        return (bytes(row["bg_blob"]), row["bg_mime"] or "image/webp")


async def update_card_preferences(
    user_id,
    card_color: str | None = None,
    background_url: str | None = None,
    finish: str | None = None,
    bg_opacity: str | None = None,
    tagline: str | None = None,
    bg_blob: bytes | None = None,
    bg_mime: str | None = None,
    clear_bg_blob: bool = False,
) -> dict:
    """Atualiza preferências visuais do card preservando campos omitidos (None)."""
    uid = str(user_id)
    if pool is None:
        res = _default_card_preferences(uid)
        if card_color is not None:
            res["card_color"] = card_color.strip().lower()
        if background_url is not None and bg_blob is None:
            res["background_url"] = background_url.strip()
        if finish is not None:
            res["finish"] = finish if finish in CARD_FINISHES else "matte"
        if bg_opacity is not None:
            res["bg_opacity"] = bg_opacity if bg_opacity in CARD_OPACITIES else "subtle"
        if tagline is not None:
            res["tagline"] = _clean_tagline(tagline)
        return res

    async with pool.acquire() as db:
        async with db.transaction():
            await db.execute(
                """
                INSERT INTO user_preferences (user_id, card_color, background_url, finish, bg_opacity, tagline)
                VALUES ($1, '', '', 'matte', 'subtle', '')
                ON CONFLICT (user_id) DO NOTHING
                """,
                uid,
            )
            current = await db.fetchrow(
                """
                SELECT
                    card_color,
                    background_url,
                    finish,
                    bg_opacity,
                    tagline,
                    (bg_blob IS NOT NULL) AS has_bg_blob,
                    bg_updated_at
                FROM user_preferences
                WHERE user_id = $1
                FOR UPDATE
                """,
                uid,
            )
            cur_prefs = _prefs_row_to_dict(uid, current)

            new_color = (
                card_color.strip().lower()
                if card_color is not None
                else cur_prefs["card_color"]
            )
            new_finish = (
                (finish if finish in CARD_FINISHES else "matte")
                if finish is not None
                else cur_prefs["finish"]
            )
            new_opacity = (
                (bg_opacity if bg_opacity in CARD_OPACITIES else "subtle")
                if bg_opacity is not None
                else cur_prefs["bg_opacity"]
            )
            new_tagline = (
                _clean_tagline(tagline)
                if tagline is not None
                else cur_prefs["tagline"]
            )

            if bg_blob is not None:
                mime_val = (bg_mime or "image/webp").strip() or "image/webp"
                row = await db.fetchrow(
                    """
                    UPDATE user_preferences
                    SET card_color = $2,
                        background_url = '',
                        finish = $3,
                        bg_opacity = $4,
                        tagline = $5,
                        bg_blob = $6,
                        bg_mime = $7,
                        bg_updated_at = NOW()
                    WHERE user_id = $1
                    RETURNING
                        card_color,
                        background_url,
                        finish,
                        bg_opacity,
                        tagline,
                        (bg_blob IS NOT NULL) AS has_bg_blob,
                        bg_updated_at
                    """,
                    uid,
                    new_color,
                    new_finish,
                    new_opacity,
                    new_tagline,
                    bytes(bg_blob),
                    mime_val,
                )
            elif background_url is not None or clear_bg_blob:
                new_bg_url = (
                    background_url.strip()
                    if background_url is not None
                    else cur_prefs["background_url"]
                )
                row = await db.fetchrow(
                    """
                    UPDATE user_preferences
                    SET card_color = $2,
                        background_url = $3,
                        finish = $4,
                        bg_opacity = $5,
                        tagline = $6,
                        bg_blob = NULL,
                        bg_mime = '',
                        bg_updated_at = NULL
                    WHERE user_id = $1
                    RETURNING
                        card_color,
                        background_url,
                        finish,
                        bg_opacity,
                        tagline,
                        (bg_blob IS NOT NULL) AS has_bg_blob,
                        bg_updated_at
                    """,
                    uid,
                    new_color,
                    new_bg_url,
                    new_finish,
                    new_opacity,
                    new_tagline,
                )
            else:
                row = await db.fetchrow(
                    """
                    UPDATE user_preferences
                    SET card_color = $2,
                        finish = $3,
                        bg_opacity = $4,
                        tagline = $5
                    WHERE user_id = $1
                    RETURNING
                        card_color,
                        background_url,
                        finish,
                        bg_opacity,
                        tagline,
                        (bg_blob IS NOT NULL) AS has_bg_blob,
                        bg_updated_at
                    """,
                    uid,
                    new_color,
                    new_finish,
                    new_opacity,
                    new_tagline,
                )

            return _prefs_row_to_dict(uid, row)


async def get_leaderboard(limit: int = 10) -> list[dict]:
    """Retorna o Top N jogadores com estatísticas de ranking."""
    if pool is None:
        return []

    safe_limit = max(1, min(100, int(limit)))
    async with pool.acquire() as db:
        rows = await db.fetch(
            """
            SELECT
                user_id,
                user_name,
                aura,
                COALESCE(win_streak, 0) AS win_streak,
                COALESCE(bounty, 0) AS bounty,
                COALESCE(mogs_given, 0) AS mogs_given,
                COALESCE(mogs_received, 0) AS mogs_received,
                COALESCE(avatar_url, '') AS avatar_url
            FROM mogs
            ORDER BY aura DESC, COALESCE(peak_aura, 0) DESC, user_name ASC
            LIMIT $1
            """,
            safe_limit,
        )
        return [
            {
                "user_id": row["user_id"],
                "user_name": row["user_name"],
                "aura": int(row["aura"] or 0),
                "win_streak": int(row["win_streak"] or 0),
                "bounty": int(row["bounty"] or 0),
                "mogs_given": int(row["mogs_given"] or 0),
                "mogs_received": int(row["mogs_received"] or 0),
                "avatar_url": row["avatar_url"] or "",
            }
            for row in rows
        ]


def _ledger_row_to_dict(row: asyncpg.Record) -> dict:
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "event_type": row["event_type"],
        "actor_id": row["actor_id"],
        "actor_name": row["actor_name"],
        "target_id": row["target_id"],
        "target_name": row["target_name"],
        "delta": int(row["delta"] or 0),
        "details": row["details"] or "",
    }


async def _fetch_user_stats_on_conn(db: asyncpg.Connection, uid: str) -> dict | None:
    row = await db.fetchrow(
        """
        SELECT
            user_id,
            user_name,
            aura,
            COALESCE(mogs_given, 0) AS mogs_given,
            COALESCE(mogs_received, 0) AS mogs_received,
            COALESCE(duels_won, 0) AS duels_won,
            COALESCE(duels_lost, 0) AS duels_lost,
            COALESCE(win_streak, 0) AS win_streak,
            COALESCE(best_streak, 0) AS best_streak,
            COALESCE(peak_aura, 0) AS peak_aura,
            COALESCE(bounty, 0) AS bounty,
            (shield_until IS NOT NULL AND shield_until > NOW()) AS shield_active,
            COALESCE(daily_streak, 0) AS daily_streak,
            COALESCE(avatar_url, '') AS avatar_url
        FROM mogs
        WHERE user_id = $1
        """,
        uid,
    )
    if not row:
        return None

    aura = int(row["aura"] or 0)
    rank_count = await db.fetchval("SELECT COUNT(*) FROM mogs WHERE aura > $1", aura)
    return {
        "user_id": row["user_id"],
        "name": row["user_name"],
        "aura": aura,
        "rank": int(rank_count or 0) + 1,
        "mogs_given": int(row["mogs_given"]),
        "mogs_received": int(row["mogs_received"]),
        "duels_won": int(row["duels_won"]),
        "duels_lost": int(row["duels_lost"]),
        "win_streak": int(row["win_streak"]),
        "best_streak": int(row["best_streak"]),
        "peak_aura": int(row["peak_aura"]),
        "bounty": int(row["bounty"]),
        "shield_active": bool(row["shield_active"]),
        "daily_streak": int(row["daily_streak"]),
        "avatar_url": row["avatar_url"] or "",
    }


async def get_user_stats(user_id) -> dict | None:
    """Busca estatísticas completas e posição no ranking de um usuário."""
    if pool is None:
        return None

    async with pool.acquire() as db:
        return await _fetch_user_stats_on_conn(db, str(user_id))


async def get_user_card_data(user_id) -> dict:
    """Busca dados consolidados (stats, preferências, tier e últimos 8 eventos) para o card/dashboard."""
    uid = str(user_id)
    data = {
        "found": False,
        "user_id": uid,
        "name": "Desconhecido",
        "user_name": "Desconhecido",
        "aura": 0,
        "rank": "?",
        "mogs_given": 0,
        "mogs_received": 0,
        "duels_won": 0,
        "duels_lost": 0,
        "win_streak": 0,
        "best_streak": 0,
        "peak_aura": 0,
        "bounty": 0,
        "shield_active": False,
        "daily_streak": 0,
        "avatar_url": "",
        "card_color": "",
        "custom_color": "",
        "bg_url": "",
        "has_bg_blob": False,
        "bg_version": 0,
        "finish": "matte",
        "bg_opacity": "subtle",
        "tagline": "",
        "tier": get_aura_tier(0),
        "recent_events": [],
    }
    if pool is None:
        return data

    async with pool.acquire() as db:
        stats = await _fetch_user_stats_on_conn(db, uid)
        if stats is not None:
            data.update(stats)
            data["found"] = True
            data["user_name"] = stats["name"]
            data["avatar_url"] = stats.get("avatar_url") or ""
            data["tier"] = get_aura_tier(stats["aura"])

        pref = await db.fetchrow(
            """
            SELECT
                card_color,
                background_url,
                finish,
                bg_opacity,
                tagline,
                (bg_blob IS NOT NULL) AS has_bg_blob,
                bg_updated_at
            FROM user_preferences
            WHERE user_id = $1
            """,
            uid,
        )
        if pref:
            parsed = _prefs_row_to_dict(uid, pref)
            data["card_color"] = parsed["card_color"]
            data["custom_color"] = parsed["card_color"]
            data["finish"] = parsed["finish"]
            data["bg_opacity"] = parsed["bg_opacity"]
            data["tagline"] = parsed["tagline"]
            data["has_bg_blob"] = parsed["has_bg_blob"]
            data["bg_version"] = parsed["bg_version"]
            if parsed["has_bg_blob"]:
                data["bg_url"] = f"/api/card/{uid}/bg?v={parsed['bg_version']}"
            else:
                data["bg_url"] = parsed["background_url"]

        ledger_rows = await db.fetch(
            """
            SELECT id, created_at, event_type, actor_id, actor_name, target_id, target_name, delta, details
            FROM aura_ledger
            WHERE actor_id = $1 OR target_id = $1
            ORDER BY created_at DESC, id DESC
            LIMIT 8
            """,
            uid,
        )
        data["recent_events"] = [_ledger_row_to_dict(row) for row in ledger_rows]

    return data


async def get_recent_ledger(user_id=None, limit: int = 15) -> list[dict]:
    """Retorna os últimos eventos do aura_ledger (global ou filtrados por usuário)."""
    if pool is None:
        return []

    safe_limit = max(1, min(100, int(limit)))
    async with pool.acquire() as db:
        if user_id is None:
            rows = await db.fetch(
                """
                SELECT id, created_at, event_type, actor_id, actor_name, target_id, target_name, delta, details
                FROM aura_ledger
                ORDER BY created_at DESC, id DESC
                LIMIT $1
                """,
                safe_limit,
            )
        else:
            rows = await db.fetch(
                """
                SELECT id, created_at, event_type, actor_id, actor_name, target_id, target_name, delta, details
                FROM aura_ledger
                WHERE actor_id = $1 OR target_id = $1
                ORDER BY created_at DESC, id DESC
                LIMIT $2
                """,
                str(user_id),
                safe_limit,
            )
        return [_ledger_row_to_dict(row) for row in rows]


async def get_season_history(limit: int = 15) -> list[dict]:
    """Retorna registros históricos das temporadas arquivadas."""
    if pool is None:
        return []

    safe_limit = max(1, min(100, int(limit)))
    async with pool.acquire() as db:
        rows = await db.fetch(
            """
            SELECT season_id, created_at, user_id, user_name, aura, rank
            FROM season_history
            ORDER BY season_id DESC, rank ASC
            LIMIT $1
            """,
            safe_limit,
        )
        return [
            {
                "season_id": row["season_id"],
                "created_at": row["created_at"],
                "user_id": row["user_id"],
                "user_name": row["user_name"],
                "aura": int(row["aura"] or 0),
                "rank": int(row["rank"] or 0),
            }
            for row in rows
        ]


async def get_server_overview() -> dict:
    """Retorna métricas agregadas do servidor para o dashboard e embeds."""
    if pool is None:
        return {
            "total_players": 0,
            "total_aura": 0,
            "active_bounties": 0,
            "total_events": 0,
        }

    async with pool.acquire() as db:
        agg = await db.fetchrow(
            """
            SELECT
                COUNT(*)::int AS total_players,
                COALESCE(SUM(aura), 0)::int AS total_aura,
                COUNT(*) FILTER (WHERE COALESCE(bounty, 0) > 0)::int AS active_bounties
            FROM mogs
            """
        )
        total_events = await db.fetchval("SELECT COUNT(*)::int FROM aura_ledger")
        return {
            "total_players": int(agg["total_players"] or 0) if agg else 0,
            "total_aura": int(agg["total_aura"] or 0) if agg else 0,
            "active_bounties": int(agg["active_bounties"] or 0) if agg else 0,
            "total_events": int(total_events or 0),
        }
