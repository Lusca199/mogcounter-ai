import datetime
import random
import asyncpg
import config

# Cache de rastreamento de mogs consecutivos em memória
tracking_cache = {
    "last_mogged_id": None,
    "consecutive_count": 0,
}

pool = None


async def init_db():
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

    print("🗄️ Banco de Dados (PostgreSQL) inicializado e conectado via Pool compartilhado!")
    return pool


async def close_db():
    """Encerra o pool de conexões graciosamente."""
    global pool
    if pool is not None:
        await pool.close()
        pool = None
        print("🗄️ Pool do PostgreSQL encerrado.")


def track_consecutive(user_id):
    """Verifica se o usuário é o mesmo da última moggada."""
    uid = str(user_id)
    if tracking_cache["last_mogged_id"] == uid:
        tracking_cache["consecutive_count"] += 1
    else:
        tracking_cache["last_mogged_id"] = uid
        tracking_cache["consecutive_count"] = 1

    return tracking_cache["consecutive_count"]


async def process_mog(attacker_id, attacker_name, target_id, target_name):
    """
    Processa a transferência de aura de acordo com a regra de Roubo Proporcional.
    Retorna: (Aura Final do Atacante, Aura Final do Alvo, Roubado).
    Roubado negativo indica Reversal.
    """
    if pool is None:
        return 0, 0, 0

    async with pool.acquire() as db:
        await db.execute(
            "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) ON CONFLICT (user_id) DO NOTHING",
            str(attacker_id), attacker_name,
        )
        await db.execute(
            "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) ON CONFLICT (user_id) DO NOTHING",
            str(target_id), target_name,
        )

        async with db.transaction():
            attacker_row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", str(attacker_id)
            )
            target_row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", str(target_id)
            )

            attacker_aura = attacker_row["aura"] if attacker_row else 0
            target_aura = target_row["aura"] if target_row else 0

            diff = target_aura - attacker_aura
            roubo = 1

            # Reversal: 33% de chance se o alvo tiver mais aura
            if diff > 0 and random.random() < 0.33:
                novo_atacante = attacker_aura - roubo
                novo_alvo = target_aura + roubo
                await db.execute(
                    "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                    novo_atacante, attacker_name, str(attacker_id),
                )
                await db.execute(
                    "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                    novo_alvo, target_name, str(target_id),
                )
                return novo_atacante, novo_alvo, -roubo

            if diff >= 10:
                roubo = 3
            elif diff >= 5:
                roubo = 2
            else:
                roubo = 1

            novo_atacante = attacker_aura + roubo
            novo_alvo = target_aura - roubo

            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                novo_atacante, attacker_name, str(attacker_id),
            )
            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                novo_alvo, target_name, str(target_id),
            )

            return novo_atacante, novo_alvo, roubo


async def add_mog(user_id, user_name, amount=-1):
    """Adiciona ou remove aura diretamente (ex.: eventos do Rollem)."""
    if pool is None:
        return 0

    async with pool.acquire() as db:
        await db.execute(
            "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) ON CONFLICT (user_id) DO NOTHING",
            str(user_id), user_name,
        )

        async with db.transaction():
            row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", str(user_id)
            )
            current_aura = row["aura"] if row else 0
            new_aura = current_aura + amount

            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                new_aura, user_name, str(user_id),
            )

            return new_aura


async def process_cassino(user_id, user_name, bet_amount):
    """Processa aposta no cassino. Retorna: (Venceu: bool | None, Nova Aura: int)."""
    if pool is None:
        return None, 0

    async with pool.acquire() as db:
        await db.execute(
            "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) ON CONFLICT (user_id) DO NOTHING",
            str(user_id), user_name,
        )

        async with db.transaction():
            row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", str(user_id)
            )
            current_aura = row["aura"] if row else 0

            if bet_amount <= 0 or current_aura < bet_amount:
                return None, current_aura

            win = random.random() < 0.50
            new_aura = current_aura + bet_amount if win else current_aura - bet_amount

            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                new_aura, user_name, str(user_id),
            )

            return win, new_aura


async def process_daily_farm(user_id, user_name):
    """Processa ganho diário por sorte alta no Rollem (máx. 2/dia)."""
    if pool is None:
        return False, 0, 0

    async with pool.acquire() as db:
        await db.execute(
            "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) ON CONFLICT (user_id) DO NOTHING",
            str(user_id), user_name,
        )

        async with db.transaction():
            today = datetime.date.today()

            await db.execute(
                "INSERT INTO daily_farms (user_id, farm_date, farm_count) VALUES ($1, $2, 0) ON CONFLICT (user_id, farm_date) DO NOTHING",
                str(user_id), today,
            )

            farm_row = await db.fetchrow(
                "SELECT farm_count FROM daily_farms WHERE user_id = $1 AND farm_date = $2 FOR UPDATE",
                str(user_id), today,
            )

            current_count = farm_row["farm_count"] if farm_row else 0

            if current_count >= 2:
                aura_row = await db.fetchrow(
                    "SELECT aura FROM mogs WHERE user_id = $1", str(user_id)
                )
                current_aura = aura_row["aura"] if aura_row else 0
                return False, current_aura, 0

            new_count = current_count + 1
            await db.execute(
                "UPDATE daily_farms SET farm_count = $1 WHERE user_id = $2 AND farm_date = $3",
                new_count, str(user_id), today,
            )

            aura_row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", str(user_id)
            )
            current_aura = aura_row["aura"] if aura_row else 0
            new_aura = current_aura + 1

            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                new_aura, user_name, str(user_id),
            )

            return True, new_aura, 2 - new_count


async def get_leaderboard():
    """Retorna o Top 10 usuários com mais aura."""
    if pool is None:
        return []

    async with pool.acquire() as db:
        return await db.fetch("SELECT user_name, aura FROM mogs ORDER BY aura DESC LIMIT 10")


async def get_user_stats(user_id):
    """Busca aura e posição no ranking de um usuário."""
    if pool is None:
        return None

    async with pool.acquire() as db:
        row = await db.fetchrow(
            "SELECT aura, user_name FROM mogs WHERE user_id = $1", str(user_id)
        )
        if not row:
            return None
        aura = row["aura"]
        name = row["user_name"]

        count_row = await db.fetchrow("SELECT COUNT(*) FROM mogs WHERE aura > $1", aura)
        rank = count_row["count"] + 1
        return {"name": name, "aura": aura, "rank": rank}


async def get_user_card_data(user_id):
    """Busca dados consolidados (aura, rank e preferências visuais) para o Web Dashboard."""
    data = {
        "user_name": "Desconhecido",
        "aura": 0,
        "rank": "?",
        "card_color": "#3b82f6",
        "bg_url": "",
    }
    if pool is None:
        return data

    async with pool.acquire() as db:
        row = await db.fetchrow(
            "SELECT user_name, aura FROM mogs WHERE user_id = $1", str(user_id)
        )
        if row:
            data["user_name"] = row["user_name"]
            data["aura"] = row["aura"]
            count_row = await db.fetchrow(
                "SELECT COUNT(*) FROM mogs WHERE aura > $1", row["aura"]
            )
            data["rank"] = count_row["count"] + 1

        pref = await db.fetchrow(
            "SELECT card_color, background_url FROM user_preferences WHERE user_id = $1",
            str(user_id),
        )
        if pref:
            if pref["card_color"]:
                data["card_color"] = pref["card_color"]
            if pref["background_url"]:
                data["bg_url"] = pref["background_url"]

    return data


async def process_duel(attacker_id, attacker_name, target_id, target_name, bet_amount):
    """Processa duelo entre dois usuários com taxa de queima de 5% (Aura Sink)."""
    if pool is None:
        return None, 0, 0, 0

    async with pool.acquire() as db:
        await db.execute(
            "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) ON CONFLICT (user_id) DO NOTHING",
            str(attacker_id), attacker_name,
        )
        await db.execute(
            "INSERT INTO mogs (user_id, user_name, aura) VALUES ($1, $2, 0) ON CONFLICT (user_id) DO NOTHING",
            str(target_id), target_name,
        )

        async with db.transaction():
            attacker_row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", str(attacker_id)
            )
            target_row = await db.fetchrow(
                "SELECT aura FROM mogs WHERE user_id = $1 FOR UPDATE", str(target_id)
            )

            atk_aura = attacker_row["aura"] if attacker_row else 0
            tgt_aura = target_row["aura"] if target_row else 0

            if atk_aura < bet_amount or tgt_aura < bet_amount:
                return "saldo_insuficiente", atk_aura, tgt_aura, 0

            winner_id = random.choice([attacker_id, target_id])
            taxa = int(bet_amount * 0.05)
            ganho_liquido = bet_amount - taxa

            if winner_id == attacker_id:
                novo_atk = atk_aura + ganho_liquido
                novo_tgt = tgt_aura - bet_amount
            else:
                novo_atk = atk_aura - bet_amount
                novo_tgt = tgt_aura + ganho_liquido

            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                novo_atk, attacker_name, str(attacker_id),
            )
            await db.execute(
                "UPDATE mogs SET aura = $1, user_name = $2 WHERE user_id = $3",
                novo_tgt, target_name, str(target_id),
            )

            return winner_id, novo_atk, novo_tgt, ganho_liquido
