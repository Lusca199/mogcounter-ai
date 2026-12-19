# Requisitos e Regras de Negócio — MogCounter AI

> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

## Requisitos Funcionais

- **RF01 — PvP de Aura (`!mog`)**: transferir Aura do alvo para o atacante com cooldown individual de 15 segundos.
- **RF02 — Duelo 1v1 (`!duelo`)**: permitir apostas diretas entre dois usuários com confirmação via botões interativos (timeout de 60s) e cooldown de 30s.
- **RF03 — Cassino (`!cassino`)**: permitir apostas contra a banca (`valor` ou `all`/`tudo`) com chance justa de 50%.
- **RF04 — Monitoramento Rollem**: detectar mensagens do bot Rollem e aplicar punições de azar ou recompensas de sorte automaticamente.
- **RF05 — Perfil e Ranking (`!perfil`, `!ranking`)**: gerar card visual 2D em PNG, fornecer link para o card 3D interativo e listar o Top 10.
- **RF06 — Eventos Sonoros**: conectar ao canal de voz da vítima (quando disponível) e reproduzir trilhas curtas com limite máximo de 30s.
- **RF07 — Reset de Temporada (`reset_season.py`)**: arquivar o Top 10 em `season_history`, zerar `mogs.aura` e limpar `daily_farms`.

## Requisitos Não-Funcionais

- **RNF01 — Consistência transacional**: nenhuma aposta ou ataque concorrente pode gerar saldo corrompido (`FOR UPDATE`).
- **RNF02 — Portabilidade**: execução completa via `docker compose up` sem depender de fontes do host ou scripts de nuvem proprietária.
- **RNF03 — Privacidade**: nenhum token, URL de banco ou documento pessoal deve existir no repositório versionado.
- **RNF04 — Observabilidade mínima**: endpoint `/health` informando status HTTP e conectividade do pool de banco.

## Regras de Negócio

1. **Roubo Proporcional (`!mog`)**:
   - Se `alvo.aura - atacante.aura > 0`, há **33% de chance de Reversal** (atacante perde 1, alvo ganha 1).
   - Caso não ocorra Reversal:
     - Diferença `>= 10`: rouba `3` de Aura.
     - Diferença `>= 5`: rouba `2` de Aura.
     - Demais casos: rouba `1` de Aura.
2. **Massacres e Easter Eggs**:
   - 3+ mogs consecutivos em alvos específicos ou 4+ mogs consecutivos em qualquer alvo disparam áudio/imagem especial.
3. **Duelo com Aura Sink (`!duelo`)**:
   - Ambos os jogadores precisam possuir saldo `>= aposta` no início e no momento da aceitação.
   - O vencedor recebe `aposta - int(aposta * 0.05)` (5% de queima anti-inflação); o perdedor perde o valor integral da aposta.
4. **Rollem (Sorte e Azar)**:
   - Resultado `< max / 2`: `-1` de Aura.
   - Resultado `> max * 0.75`: `+1` de Aura, limitado a **2 ganhos por dia** por usuário (`daily_farms`).
