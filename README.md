# MogCounter AI v4.0

> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

Bot de Discord interativo de última geração com sistema de economia/PvP de **Aura**, inventário, loja, bounties de aura, duelos, cassino, **MogCard 2D** renderizado via `Pillow`, e **Web Dashboard** com API JSON construída em `FastAPI`.

---

## 1. Visão Geral v4.0

O MogCounter AI v4.0 traz uma arquitetura robusta dividida em módulos limpos, com validação anti-vibecode, pool PostgreSQL unificado via `asyncpg`, e cobertura completa de testes unitários.

---

## 2. Tabela Completa de Comandos

| Comando | Descrição |
| --- | --- |
| `!mog @usuario` | Rouba aura de outro usuário com base na diferença e chance de crítico/reversal. |
| `!bounty [@usuario]` | Consulta ou define uma recompensa (*bounty*) em aura pela cabeça de um usuário (mínimo 5). |
| `!bounties` | Lista todos os bounties ativos no servidor ordenados por valor. |
| `!duelo @usuario <valor>` | Desafia um oponente para um duelo direto 1v1 (Aceitar/Rejeitar, 50/50 com Aura Sink de 5%). |
| `!cassino <valor \| all>` | Jogo de azar 50/50 (ou 60/40 com *Moeda Viciada*) com multiplicadores de jackpot. |
| `!daily` | Coleta a recompensa diária com bônus de sequência (*streak* +3 até 8 max). |
| `!doar @usuario <valor>` | Transfere aura para outro jogador (taxa de 5% para valores >= 20, mín. 1). |
| `!loja` | Abre o catálogo de itens mágicos disponíveis na loja. |
| `!comprar <item>` | Compra um item da loja (`shield`, `crit_charm`, `lucky_coin`). |
| `!mochila` | Exibe seus itens ativos no inventário e tempo restante. |
| `!perfil [@usuario]` | Renderiza e exibe o MogCard 2D oficial e link para o Web Dashboard. |
| `!ranking` | Exibe o Top 10 de Aura do servidor. |
| `!historico [@usuario]` | Exibe o ledger de eventos recentes de aura, duelos e transações. |
| `!temporadas` | Consulta o status da temporada atual e histórico de resets. |
| `!customizar <cor/fundo>` | Permite personalizar a cor de destaque ou imagem de fundo do seu MogCard. |
| `!ajuda` | Lista todos os comandos disponíveis no bot. |
| `!att` | Exibe o changelog atualizado da versão. |

---

## 3. Web Dashboard & Rotas da API JSON

O Web Dashboard roda em FastAPI na porta `8080` e expõe interfaces HTML e endpoints JSON:

- **`GET /`**: Home e Leaderboard interativo com visual técnico-industrial em dark mode fosco (OKLCH).
- **`GET /card/{user_id}`**: Visualizador do MogCard 2D/3D do jogador com estatísticas completas.
- **`GET /health`**: Endpoint de saúde da aplicação (`{"status": "ok", "db_connected": true/false}`).
- **`GET /api/leaderboard`**: Retorna os principais jogadores, bounties ativos e visão geral em JSON.
- **`GET /api/card/{user_id}`**: Retorna os dados completos do card e eventos do usuário em JSON.
- **`GET /api/ledger`**: Retorna o histórico recente de eventos do servidor (filtrável por `user_id`).

---

## 4. Docker Compose & Portas

O projeto utiliza Docker Compose para orquestração:
- **Bot e Dashboard**: Acessível em `http://localhost:8080`.
- **PostgreSQL 16**: Exposto na porta hospedeira **`5433`** (mapeada para a porta interna `5432`).

---

## 5. Como Executar a Suite de Testes

Para rodar todos os testes unitários (stdlib `unittest`):

```bash
docker compose exec bot python3 -m unittest discover -s tests -v
```

Ou localmente:

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```
