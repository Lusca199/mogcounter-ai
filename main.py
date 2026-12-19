import os
import discord
from discord.ext import commands
import uvicorn

import config  # Garante load_dotenv() antes de importar database/web_dashboard
import database
from web_dashboard.main import app as fast_app


class MogCounterBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.voice_states = True
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self._web_server = None

    async def setup_hook(self):
        # 1. Inicializa o pool compartilhado do PostgreSQL
        await database.init_db()

        # 2. Inicia o Web Dashboard FastAPI no mesmo event loop
        uv_config = uvicorn.Config(
            app=fast_app,
            host="0.0.0.0",
            port=config.PORT,
            log_level="info",
        )
        self._web_server = uvicorn.Server(uv_config)
        self.loop.create_task(self._web_server.serve())

        # 3. Carrega todas as engrenagens (cogs)
        for filename in sorted(os.listdir("./cogs")):
            if filename.endswith(".py") and not filename.startswith("__"):
                await self.load_extension(f"cogs.{filename[:-3]}")

    async def close(self):
        if self._web_server is not None:
            self._web_server.should_exit = True
        await database.close_db()
        await super().close()


if __name__ == "__main__":
    if config.DISCORD_TOKEN:
        bot = MogCounterBot()
        bot.run(config.DISCORD_TOKEN)
    else:
        print("❌ DISCORD_TOKEN ausente no .env!")
