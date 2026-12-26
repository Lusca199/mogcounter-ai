> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

# Changelog — MogCounter AI

Todas as mudanças notáveis do **MogCounter AI** são documentadas neste arquivo, seguindo rigorosamente o modelo de versionamento **estilo Dota 2** (Eras, Gameplay Updates e Letter Patches).

---

## [1.00] — Season 1 (2026-12-26)

Inauguração oficial da **Season 1** do MogCounter AI! Esta atualização marco (`1.00`) estabelece a fundação competitiva definitiva do bot, unificando Discord, Web Dashboard em FastAPI e renderização gráfica de alta fidelidade.

### 🌟 Visão Geral da Season 1
- **Temporada Competitiva Ativa**: Reinício limpo do ranking com arquivo histórico de temporadas (`season_history`), reset de auras e introdução do Hall da Fama permanente.
- **Identidade Visual & UI Craft**: Adesão estrita à engenharia de interface anti-vibecode, utilizando paleta em dark mode fosco (OKLCH), neutros matizados e tabelas estruturadas sem sopa de cards.

### ⚙️ Geral & Web Dashboard
- **FastAPI Core**: Web dashboard de alta performance rodando na porta `8080`, servindo rotas HTML e endpoints JSON (`/api/leaderboard`, `/api/card/{id}`, `/api/ledger`).
- **Bancada de Simulação Live**: Simulador interativo em tempo real no navegador para customização de MogCards sem exigir autenticação OAuth2, com geração instantânea do comando `!customizar`.
- **Persistência de Fundo WebP**: Conversão e salvamento automático de imagens enviadas por anexo em formato WebP (`360×500`) diretamente no PostgreSQL (`bg_blob`), evitando quebras de links do CDN do Discord.

### ⚔️ Combate & Recompensas
- **PvP de Aura (`!mog`)**: Sistema de roubo proporcional com suporte a chance de Reversal e Crítico (10% base / 35% com amuleto).
- **Bounties de Aura (`!bounty`, `!bounties`)**: Sistema de recompensas pela cabeça de oponentes com valor mínimo de 5 auras.
- **Duelo 1v1 (`!duelo`)**: Desafio direto (Aceitar/Rejeitar, 50/50) com queima de 5% (*Aura Sink*) para controle inflacionário da economia.
- **Recompensa Diária Progressiva (`!daily`)**: Sequência (*streak*) progressiva com teto de 8 auras diárias.

### 💰 Economia & Loja
- **Cassino (`!cassino`)**: Jogo 50/50 (ou 60/40 com *Moeda Viciada*) com chance de jackpot de 2.5x.
- **Loja e Mochila (`!loja`, `!comprar`, `!mochila`)**: Aquisição de itens táticos essenciais (`shield` com duração de 2h, `crit_charm`, `lucky_coin`).
- **Doações Seguras (`!doar`)**: Transferências entre jogadores com taxa de 5% para valores `>= 20` (mínimo de 1 de taxa).

### 🎨 MogCard 2D/3D & Renderização
- **Gerador Pillow (`!perfil`)**: Renderização síncrona de cartões de identificação de aura com suporte a 4 acabamentos físicos (`matte`, `anodized`, `grid`, `halftone`) e 3 níveis de opacidade (`subtle`, `medium`, `bold`).
- **Tratamento Anti-Deadlock**: Transações protegidas com `SELECT ... FOR UPDATE` e ordenação estrita de chaves.

### 🚀 Infraestrutura Self-Host 24/7
- **Docker Compose**: Orquestração unificada do bot, FastAPI e PostgreSQL 16 na porta `5433`.
- **Deploy Contínuo**: Suporte a sincronização via `rsync` e rebuild zero-downtime em servidores dedicados.

---

## Pré-Temporada (0.x — Fase de Engenharia Pré-1.00)

Período de prototipagem, protótipos de arquitetura, testes de estresse do pool `asyncpg`, validação de fontes Pillow, modelagem inicial do schema do PostgreSQL e refinamento das regras de economia e PvP.
