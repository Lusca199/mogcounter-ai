# Arquitetura e Decisões Técnicas — MogCounter AI v4.0

> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

## 1. Visão Geral da Arquitetura

O MogCounter AI v4.0 adota uma arquitetura modular em Python assíncrono (`asyncio`), unificando o bot do Discord, o Web Dashboard e a persistência em banco de dados em um único processo coordenado por pool compartilhado.

```text
main.py
 ├── config.py              # Carregamento centralizado de .env
 ├── database.py            # Pool asyncpg compartilhado + transações FOR UPDATE / isolamento de deadlock
 ├── web_dashboard/
 │    ├── main.py           # FastAPI (endpoints HTML e API JSON com sanitização rigorosa)
 │    └── templates/        # Templates Jinja2 (leaderboard.html, index.html)
 ├── cogs/
 │    ├── loja.py           # Sistema de Loja, Mochila e Inventário (Escudo 2h, Amuleto Crítico, Moeda Viciada)
 │    ├── pvp.py            # !mog, Reversal, Bounties e eventos de aura
 │    ├── duelo.py          # Duelo Rápido / Tático MD3 com Aura Sink de 5%
 │    ├── economia.py       # !cassino e transações
 │    ├── info.py           # Comandos informais, perfil e ranking
 │    └── eventos.py        # Ouvintes de eventos e integração Rollem
 ├── utils/
 │    ├── tiers.py          # Pure business logic, tiers de aura (Sovereign a Obliterated) e catálogo de preços
 │    ├── image.py          # Gerador de MogCard 2D (Pillow, fontes portáteis e avatares aiohttp)
 │    └── audio.py          # Invasão de canais de voz via FFmpeg
 └── tests/                 # Suíte de testes unitários (stdlib unittest)
```

---

## 2. Schema Completo do PostgreSQL

- **`mogs`**: `user_id` (TEXT PK), `user_name` (TEXT), `aura` (INTEGER), `peak_aura` (INTEGER), `win_streak` (INTEGER), `best_streak` (INTEGER), `mogs_given` (INTEGER), `mogs_received` (INTEGER), `duels_won` (INTEGER), `duels_lost` (INTEGER), `bounty` (INTEGER), `shield_expires_at` (TIMESTAMP).
- **`user_items`**: `id` (SERIAL PK), `user_id` (TEXT), `item_key` (TEXT), `quantity` (INTEGER), `expires_at` (TIMESTAMP).
- **`aura_ledger`**: `id` (SERIAL PK), `created_at` (TIMESTAMP), `event_type` (TEXT), `actor_id` (TEXT), `actor_name` (TEXT), `target_id` (TEXT), `target_name` (TEXT), `delta` (INTEGER), `details` (TEXT).
- **`user_preferences`**: `user_id` (TEXT PK), `card_color` (TEXT), `background_url` (TEXT).
- **`season_history`**: `season_id` (INTEGER), `created_at` (TIMESTAMP), `user_id` (TEXT), `user_name` (TEXT), `aura` (INTEGER), `rank` (INTEGER).

---

## 3. Ordem de Bloqueio Deadlock-Free

Para transações envolvendo múltiplos usuários (ex: `!mog`, `!duelo`, `!doar`), o banco ordena rigorosamente os IDs em ordem alfabética ou numérica antes de executar `SELECT ... FOR UPDATE`, eliminando qualquer possibilidade de deadlock em concorrência pesada.

---

## 4. Engenharia de Interface Anti-Vibecode (UI Craft)

- **Tokens OKLCH & Cores Neutras Matizadas**: Paleta de fundo escuro fosco (`#0f1115`, `#15171d`) com acentos funcionais de alta legibilidade.
- **UI Stack de 5 Estados**: Tratamento robusto de Ideal, Empty, Loading, Partial e Error em todos os componentes visuais.
- **Segurança XSS e CSS-Injection**: Validação estrita de cores hexadecimais (`_HEX_COLOR_RE`) e URLs seguras HTTPS (`_UNSAFE_URL_CHARS_RE`).
