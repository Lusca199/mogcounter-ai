"""Script de encerramento e reset de temporada do MogCounter AI."""

import asyncio
import database
from version import VERSION


async def main() -> None:
    print(f"Conectando ao banco de dados e garantindo schema (Patch {VERSION})...")
    pool = await database.init_db()
    if pool is None:
        print("Erro: não foi possível inicializar o pool do banco de dados.")
        return

    try:
        async with pool.acquire() as db:
            async with db.transaction():
                print("Iniciando o reset da temporada...")
                top_10 = await db.fetch(
                    "SELECT user_id, user_name, aura FROM mogs "
                    "ORDER BY aura DESC, COALESCE(peak_aura, 0) DESC LIMIT 10"
                )
                season_num = await db.fetchval(
                    "SELECT COALESCE(MAX(season_id), 0) + 1 FROM season_history"
                )

                if top_10:
                    print(f"Arquivando Temporada #{season_num} (Top {len(top_10)})...")
                    for rank, row in enumerate(top_10, start=1):
                        await db.execute(
                            "INSERT INTO season_history (season_id, user_id, user_name, aura, rank) "
                            "VALUES ($1, $2, $3, $4, $5)",
                            season_num,
                            row["user_id"],
                            row["user_name"],
                            row["aura"],
                            rank,
                        )
                else:
                    print("Nenhum jogador encontrado para arquivar.")

                print("Resetando aura, bounty, win_streak e shield_until (preservando preferências, best_streak e peak_aura)...")
                await db.execute(
                    """
                    UPDATE mogs
                    SET aura = 0,
                        bounty = 0,
                        win_streak = 0,
                        shield_until = NULL
                    """
                )

                print("Limpando contadores diários e farms...")
                await db.execute("DELETE FROM daily_farms")

                if top_10:
                    await database._log_ledger(
                        db,
                        "season_reset",
                        None,
                        "Sistema",
                        None,
                        None,
                        0,
                        f"Temporada #{season_num} arquivada ({len(top_10)} jogadores)",
                    )

            print("Reset de Temporada Concluído com Sucesso!")
    finally:
        await database.close_db()


if __name__ == "__main__":
    asyncio.run(main())
