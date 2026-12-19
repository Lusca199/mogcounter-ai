# Arquitetura e Decisões Técnicas — MogCounter AI

> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

## Visão geral

O sistema roda em um **único processo assíncrono Python** (`asyncio`), executando simultaneamente:
1. **Cliente Discord (`discord.py`)** conectado de saída via WebSocket/Gateway.
2. **Servidor Web (`FastAPI` + `uvicorn`)** embarcado no `setup_hook()` do bot.
3. **Camada de Dados (`database.py`)** com pool único `asyncpg` conectado ao PostgreSQL.

```text
main.py
 ├── config.py              # Carregamento único de .env e parsing de variáveis
 ├── database.py            # Pool compartilhado asyncpg + transações FOR UPDATE
 ├── web_dashboard/main.py  # FastAPI (lifespan, /health, /, /card/{user_id})
 ├── cogs/
 │    ├── pvp.py            # !mog, Reversal, triggers de áudio/imagem
 │    ├── duelo.py          # !duelo com discord.ui.View e Aura Sink (5%)
 │    ├── economia.py       # !cassino
 │    ├── info.py           # !perfil (2D + link 3D), !ranking, !att
 │    └── eventos.py        # on_ready, on_command_error, parser do bot Rollem
 └── utils/
      ├── audio.py          # Invasão de voz via FFmpegPCMAudio (timeout 30s)
      └── image.py          # Renderização Pillow em thread separada (asyncio.to_thread)
```

## Decisões arquiteturais adotadas

1. **Ordem determinística de bootstrap**: `config.py` é o primeiro módulo importado em `main.py`, eliminando o bug anterior em que `web_dashboard/main.py` lia `DATABASE_URL` como `None` antes do `load_dotenv()`.
2. **Pool único e encerramento limpo**: `database.init_db()` é idempotente e cria todas as tabelas (`mogs`, `daily_farms`, `user_preferences`). `MogCounterBot.close()` sinaliza parada ao `uvicorn` e fecha o pool via `database.close_db()`.
3. **Concorrência segura em saldo**: operações que alteram Aura (`process_mog`, `add_mog`, `process_cassino`, `process_daily_farm`, `process_duel`) utilizam transações com `SELECT ... FOR UPDATE`.
4. **CPU-bound fora do event loop**: a geração de PNG no Pillow roda via `asyncio.to_thread()`, mantendo o heartbeat do Discord e o FastAPI responsivos.
5. **Independência de provedor**: removido todo acoplamento ao Railway (`scripts/`, `deployments.json`, `generate_runner.py`, `run_reset.sh`, URL hardcoded no `!perfil`). O projeto roda igualmente em Docker local, VPS ou qualquer PaaS.
6. **Privacidade por padrão**: `.gitignore` bloqueia `.env`, `*.pdf`, `*.log` e `logs.*.json` para prevenir commits acidentais de documentos pessoais ou dumps.

## Schema do PostgreSQL

- `mogs (user_id TEXT PK, user_name TEXT, aura INTEGER DEFAULT 0)`
- `daily_farms (user_id TEXT, farm_date DATE, farm_count INTEGER DEFAULT 0, PK(user_id, farm_date))`
- `user_preferences (user_id TEXT PK, card_color TEXT, background_url TEXT)`
- `season_history (season_id INTEGER, created_at TIMESTAMP, user_id TEXT, user_name TEXT, aura INTEGER, rank INTEGER)` — criada sob demanda por `reset_season.py`.
