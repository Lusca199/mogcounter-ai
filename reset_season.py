import asyncio
import asyncpg
import config


async def main():
    if not config.DATABASE_URL:
        print("Erro: DATABASE_URL não encontrada no .env.")
        return

    print("Conectando ao banco de dados...")
    pool = await asyncpg.create_pool(config.DATABASE_URL)

    try:
        async with pool.acquire() as db:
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

            async with db.transaction():
                print("Iniciando o reset da temporada...")
                top_10 = await db.fetch(
                    "SELECT user_id, user_name, aura FROM mogs ORDER BY aura DESC LIMIT 10"
                )
                season_num = await db.fetchval(
                    "SELECT COALESCE(MAX(season_id), 0) + 1 FROM season_history"
                )

                print(f"Arquivando Temporada #{season_num} (Top 10)...")
                for rank, row in enumerate(top_10, start=1):
                    await db.execute(
                        "INSERT INTO season_history (season_id, user_id, user_name, aura, rank) VALUES ($1, $2, $3, $4, $5)",
                        season_num, row["user_id"], row["user_name"], row["aura"], rank,
                    )

                print("Zerando aura de todos os usuários...")
                await db.execute("UPDATE mogs SET aura = 0")

                print("Limpando contadores diários e farms...")
                await db.execute("DELETE FROM daily_farms")

            print("Reset de Temporada Concluído com Sucesso!")
    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
