# Guia de Teste Local — MogCounter AI

> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

## Opção 1 — Recomendada (Docker Compose: Bot + PostgreSQL)

Evita qualquer conflito de versão do Python no host e já traz `ffmpeg`, `libopus0` e `PostgreSQL 16`.

```bash
cp .env.example .env
# Edite o .env e insira seu DISCORD_TOKEN
docker compose up --build
```

Verifique se o dashboard e o banco subiram:
```bash
curl http://localhost:8080/health
```

## Opção 2 — Execução direta em Python (com Postgres local ou externo)

1. Suba um PostgreSQL (ou use Neon/Supabase) e ajuste `DATABASE_URL` no `.env`.
2. Crie o ambiente virtual e rode:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Expondo o Web Dashboard para outros usuários no Discord (opcional)

O bot do Discord funciona 100% localmente sem túnel. Para que o botão **"Ver Carta Holográfica 3D"** do `!perfil` funcione para outras pessoas no servidor:
1. Abra um túnel apontando para a porta `8080` (ex.: `cloudflared tunnel --url http://localhost:8080`).
2. Coloque a URL gerada em `DASHBOARD_URL` no `.env` e reinicie o bot.
