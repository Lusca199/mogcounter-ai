> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

# Requisitos e Regras de Negócio — MogCounter AI 1.00 (Season 1)

## 1. Requisitos Funcionais

- **RF01 — PvP de Aura (`!mog`)**: Roubo proporcional de aura com suporte a chance de Reversal e Crítico (10% base / 35% com amuleto).
- **RF02 — Bounties de Aura (`!bounty`, `!bounties`)**: Sistema de recompensas pela cabeça de usuários com valor mínimo de 5.
- **RF03 — Duelo 1v1 (`!duelo`)**: Desafio direto (Aceitar/Rejeitar, 50/50) com queima de 5% (*Aura Sink*).
- **RF04 — Cassino (`!cassino`)**: Aposta 50/50 (ou 60/40 com *Moeda Viciada*), com chance de jackpot de 2.5x.
- **RF05 — Sistema Diário (`!daily`)**: Recompensa diária progressiva por sequência (*streak* de dia 1 = 3 até o teto de dia 6+ = 8).
- **RF06 — Transferência de Aura (`!doar`)**: Doação entre usuários com taxa de 5% para valores `>= 20` (mínimo 1 de taxa).
- **RF07 — Loja e Mochila (`!loja`, `!comprar`, `!mochila`)**: Aquisição e uso de itens táticos (`shield` durando 2h, `crit_charm`, `lucky_coin`).
- **RF08 — Perfil e Card 2D/3D (`!perfil`, `!ranking`, `!historico`)**: Renderização síncrona de MogCard em PNG via Pillow (com paridade total de preferências), persistência automática de `avatar_url` e acesso ao Web Dashboard.
- **RF09 — Personalização Avançada de MogCard (`!customizar`)**: Configuração independente de cor HEX (ou herança automática do Tier), fundo via URL `https://` ou upload direto por anexo convertido em WebP `360×500` persistido no banco (`GET /api/card/{id}/bg`), 4 acabamentos físicos (`matte`, `anodized`, `grid`, `halftone`), 3 níveis de opacidade (`subtle` 16%, `medium` 28%, `bold` 42%), callsign monoespaçado (até 28 caracteres), inclinação 3D via mouse/touch e Bancada de Simulação Live no navegador.

---

## 2. Requisitos Não-Funcionais

- **RNF01 — Concorrência e Transações**: Isolamento completo com transações `SELECT ... FOR UPDATE` e prevenção de deadlocks.
- **RNF02 — Portabilidade e Docker**: Execução imediata via Docker Compose com PostgreSQL na porta `5433`.
- **RNF03 — Cobertura de Testes**: Suíte de testes unitários nativa (`unittest`) rodando em CI e Docker (`python3 -m unittest discover -s tests -v`).
- **RNF04 — Versionamento Estilo Dota 2**: Adoção estrita da especificação `docs/VERSIONING.md` (`MAJOR.MINOR[letra]`, ex: `1.00`, `1.00b`).
- **RNF05 — Segurança e Anti-Vibecode**: Validação rigorosa de inputs, URLs e cores no Web Dashboard.

---

## 3. Regras de Negócio Exatas

1. **Tiers de Aura**:
   - `Sovereign`: `>= 100` (Divindade da Aura)
   - `Apex`: `50..99` (Rasga-Céus)
   - `Ascendant`: `15..49` (Caçador de Aura)
   - `Contender`: `1..14` (Competidor)
   - `Neutral`: `0` (Espectador)
   - `Subzero`: `-1..-19` (Abismo Beta)
   - `Obliterated`: `<= -20` (Esfarelado)
2. **Mog & Crítico**:
   - Chance de Crítico: 10% base (ou 35% com *Amuleto Crítico*). Duplica o ganho de aura no roubo.
   - Escudo de Aura: Bloqueia o próximo `!mog` contra o usuário (dura 2h ou 1 defesa).
3. **Cassino & Jackpot**:
   - 50% de chance de vitória (ou 60% com *Moeda Viciada*).
   - Chance de Jackpot (2.5x): 5%.
4. **Recompensa Diária (`!daily`)**:
   - Dia 1: 3 | Dia 2: 4 | Dia 3: 5 | Dia 4: 6 | Dia 5: 7 | Dia 6+: 8 (teto).
5. **Duelos e Taxas**:
   - Duelo: Queima de 5% (*Aura Sink*) sobre o valor apostado.
   - Doação: Taxa de 5% (mín. 1) para transferências `>= 20` auras.
