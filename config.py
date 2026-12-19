import os
from dotenv import load_dotenv

# Carrega .env antes de qualquer módulo ler variáveis de ambiente
load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
PORT = int(os.getenv("PORT", "8080"))
DASHBOARD_URL = os.getenv("DASHBOARD_URL", f"http://localhost:{PORT}").rstrip("/")

_rollem_raw = os.getenv("ROLLEM_IDS", "1059297209607192576,143105655519838208")
ROLLEM_IDS = [int(x.strip()) for x in _rollem_raw.split(",") if x.strip().isdigit()]
