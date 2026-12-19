# MogCounter AI

> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

Continuação arquitetural e limpa do **MogCounter** — bot de Discord interativo com sistema de economia/PvP de **Aura**, invasão sonora em canais de voz, integração passiva com o bot Rollem, **MogCard 2D** (`Pillow`) e **Web Dashboard 3D** (`FastAPI` + `Jinja2`).

## O que mudou nesta continuação

- **Repositório limpo e seguro**: histórico reiniciado sem arquivos pessoais, logs antigos ou artefatos específicos do Railway.
- **Configuração centralizada ([config.py](config.py))**: `load_dotenv()` carregado antes de qualquer módulo; `DASHBOARD_URL` e `PORT` configuráveis via `.env`.
- **Pool único de PostgreSQL**: Bot e Web Dashboard compartilham o mesmo pool `asyncpg`, com inicialização idempotente e encerramento gracioso.
- **FastAPI moderno**: migração de `@app.on_event("startup")` para `lifespan` e endpoint `/health`.
- **Fonte portátil**: `DejaVuSans-Bold.ttf` incluída em `assets/fonts/` para renderização consistente do card 2D em qualquer ambiente.
- **Docker Compose pronto**: sobe bot + PostgreSQL 16 localmente em um único comando.

## Comandos principais

| Comando | Descrição |
| --- | --- |
| `!mog @usuario` | Roubo proporcional de Aura (com chance de *Reversal* contra alvos mais ricos e eventos sonoros/visuais em sequências). |
| `!duelo @usuario <valor>` | Duelo 1v1 com aposta interativa por botões e taxa de queima (*Aura Sink*) de 5%. |
| `!cassino <valor \| all>` | Aposta 50/50 para dobrar ou perder a quantia apostada. |
| `!perfil [@usuario]` | Gera o MogCard 2D e exibe botão para o MogCard 3D no Web Dashboard. |
| `!ranking` | Exibe o Top 10 de Aura do servidor. |
| `!att` | Exibe o changelog resumido no Discord. |

## Como rodar rápido (Docker Compose)

```bash
cp .env.example .env
# Preencha DISCORD_TOKEN no .env
docker compose up --build
```

O dashboard sobe em `http://localhost:8080` (verifique em `http://localhost:8080/health`).

## Documentação

- [Arquitetura e Decisões Técnicas](docs/ARCHITECTURE.md)
- [Requisitos e Regras de Negócio](docs/REQUIREMENTS_AND_RULES.md)
- [Guia de Teste Local](docs/TESTE_LOCAL.md)
