> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

# Arquitetura e Decisões Técnicas — MogCounter AI 1.00 (Season 1)

## 1. Visão Geral da Arquitetura

O MogCounter AI 1.00 adota uma arquitetura modular em Python assíncrono (`asyncio`), unificando o bot do Discord, o Web Dashboard e a persistência em banco de dados em um único processo coordenado por pool compartilhado.

```text
main.py
 ├── config.py              # Carregamento centralizado de .env
 ├── version.py             # Definição oficial de versão (1.00) e Season (1)
 ├── database.py            # Pool asyncpg compartilhado + transações FOR UPDATE / isolamento de deadlock
 ├── web_dashboard/
 │    ├── main.py           # FastAPI (endpoints HTML e API JSON com sanitização rigorosa)
 │    └── templates/        # Templates Jinja2 (leaderboard.html, index.html)
 ├── cogs/
 │    ├── loja.py           # Sistema de Loja, Mochila e Inventário (Escudo 2h, Amuleto Crítico, Moeda Viciada)
 │    ├── pvp.py            # !mog, Reversal, Bounties e eventos de aura
 │    ├── duelo.py          # Desafio direto 1v1 (Aceitar/Rejeitar) com Aura Sink de 5%
 │    ├── economia.py       # !cassino e transações
 │    ├── info.py           # Comandos informais, perfil e ranking
 │    └── eventos.py        # Ouvintes de eventos e integração Rollem
 └── utils/
      ├── tiers.py          # Pure business logic, tiers de aura (Sovereign a Obliterated) e catálogo de preços
      ├── image.py          # Gerador de MogCard 2D (Pillow, fontes portáteis e avatares aiohttp)
      └── audio.py          # Invasão de canais de voz via FFmpeg
 └── tests/                 # Suíte de testes unitários (stdlib unittest)
```

---

## 2. Schema Completo do PostgreSQL

- **`mogs`**: `user_id` (TEXT PK), `user_name` (TEXT), `aura` (INTEGER), `peak_aura` (INTEGER), `win_streak` (INTEGER), `best_streak` (INTEGER), `mogs_given` (INTEGER), `mogs_received` (INTEGER), `duels_won` (INTEGER), `duels_lost` (INTEGER), `bounty` (INTEGER), `shield_until` (TIMESTAMPTZ), `last_daily` (DATE), `daily_streak` (INTEGER), `avatar_url` (TEXT).
- **`user_items`**: `user_id` (TEXT), `item_key` (TEXT), `quantity` (INTEGER) — PK composta `(user_id, item_key)`.
- **`aura_ledger`**: `id` (SERIAL PK), `created_at` (TIMESTAMPTZ), `event_type` (TEXT), `actor_id` (TEXT), `actor_name` (TEXT), `target_id` (TEXT), `target_name` (TEXT), `delta` (INTEGER), `details` (TEXT).
- **`user_preferences`**: `user_id` (TEXT PK), `card_color` (TEXT — vazio herda cor dinâmica do Tier), `background_url` (TEXT), `finish` (TEXT: `matte`, `anodized`, `grid`, `halftone`), `bg_opacity` (TEXT: `subtle`, `medium`, `bold`), `tagline` (TEXT até 28 chars), `bg_blob` (BYTEA WebP `360×500`), `bg_mime` (TEXT), `bg_updated_at` (TIMESTAMPTZ).
- **`season_history`**: `season_id` (INTEGER), `created_at` (TIMESTAMP), `user_id` (TEXT), `user_name` (TEXT), `aura` (INTEGER), `rank` (INTEGER).

---

## 3. Ordem de Bloqueio Deadlock-Free

Para transações envolvendo múltiplos usuários (ex: `!mog`, `!duelo`, `!doar`), o banco ordena rigorosamente os IDs em ordem alfabética ou numérica antes de executar `SELECT ... FOR UPDATE`, eliminando qualquer possibilidade de deadlock em concorrência pesada.

---

## 4. Engenharia de Interface Anti-Vibecode (UI Craft)

- **Tokens OKLCH & Cores Neutras Matizadas**: Paleta de fundo escuro fosco (`#0f1115`, `#15171d`) com acentos funcionais de alta legibilidade.
- **UI Stack de 5 Estados**: Tratamento robusto de Ideal, Empty, Loading, Partial e Error em todos os componentes visuais.
- **Segurança XSS e CSS-Injection**: Validação estrita de cores hexadecimais (`_HEX_COLOR_RE`), callsigns (`_sanitize_tagline`) e URLs seguras HTTPS ou rotas locais de blob (`/api/card/{id}/bg`), servidas com `X-Content-Type-Options: nosniff`.
- **Paridade Visual 2D ↔ 3D e Bancada Live**: O gerador PNG (`utils/image.py`) e o Card 3D HTML (`web_dashboard/templates/index.html`) compartilham exatamente o mesmo contrato de cor/herança de Tier, 4 acabamentos físicos contidos, 3 níveis de opacidade com proteção de contraste, inclinação 3D mouse/touch e simulador ao vivo no navegador (sem exigir OAuth2).
