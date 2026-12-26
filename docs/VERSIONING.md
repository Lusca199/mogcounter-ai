> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

# Protocolo de Versionamento Oficial — MogCounter AI (Estilo Valve / Dota 2)

O MogCounter AI adota o rigoroso sistema de versionamento **estilo Valve / Dota 2**, abandonando o SemVer tradicional (`x.y.z`) em favor de uma nomenclatura focada em **Eras, Gameplay Updates e Letter Patches**.

---

## 1. Anatomia do Identificador de Versão

O identificador de versão segue estritamente a regex:
`^\d+\.\d{2}[b-z]?$`

Exemplos válidos: `1.00`, `1.00b`, `1.01`, `1.12c`, `2.00`.
Exemplos inválidos (rejeitados): `1.0.0`, `1.0`, `1.00a`, `v1.00`.

---

## 2. Tabela Comparativa de Tipos de Release

| Tipo de Release | Formato | Frequência & Propósito |
| --- | --- | --- |
| **Era / Major Update** | `1.00`, `2.00` | Grandes marcos temporais (**Seasons**). Redefinem temporadas competitivas, reseta o ranking (`reset_season.py`), introduzem novas mecânicas profundas e reestruturam o Web Dashboard. |
| **Gameplay Update** | `1.01`, `1.02` | Atualizações significativas de conteúdo, novos comandos, melhorias de balanceamento de economia, novos itens na loja ou expansão de cogs. |
| **Letter Patch** | `1.00b`, `1.00c`, `1.01b` | Correções imediatas de bugs (*hotfixes*), ajustes de estabilidade e polimento visual sem alterar o escopo principal. **Nota estrita**: A letra `a` nunca é utilizada no patch base (o lançamento inicial de uma Era ou Update já representa o estado base; o primeiro ajuste corretivo é obrigatoriamente `b`, exatamente como no Dota 2). |

---

## 3. Relação entre Seasons e Patches

- **Seasons (Temporadas Competitivas)**: Gerenciadas pelo script de reset (`reset_season.py`), as Seasons definem o ciclo competitivo onde a aura dos jogadores é arquivada em `season_history` e um novo Hall da Fama é iniciado.
- **Patches**: Uma única Season abrange múltiplos *Gameplay Updates* (`1.01`, `1.02`) e *Letter Patches* (`1.00b`, `1.01b`). O identificador de temporada (`SEASON = 1`) evolui com a Era, enquanto a versão detalhada (`VERSION = "1.00"`) acompanha o patch ativo.

---

## 4. Fluxo Operacional de Release & Deploy 24/7

O ciclo de entrega contínua para produção em servidor dedicado segue o protocolo abaixo:

1. **Atualização de Versão**: Atualizar as variáveis `VERSION` e `SEASON` em `version.py`.
2. **Documentação**: Atualizar `CHANGELOG.md` detalhando todas as mudanças do patch e adicionar o changelog resumido ao comando `!att`.
3. **Validação de Testes**: Executar a suíte completa de testes unitários locais e em container Docker:
   ```bash
   PYTHONPATH=. python3 -m unittest discover -s tests -v
   ```
4. **Commit & Tag Git**: Realizar o commit com a tag oficial e sufixo de rastreabilidade:
   ```bash
   git commit -m "chore(release): bump version to 1.00b (#continuedwithAI)"
   git tag -a v1.00b -m "MogCounter AI 1.00b Release"
   git push origin main --tags
   ```
5. **GitHub Release**: Criar a release oficial no repositório:
   ```bash
   gh release create v1.00b --title "MogCounter AI 1.00b" --notes "Notas do patch..."
   ```
6. **Deploy Remoto 24/7 (Zero-Downtime / Rsync & Docker)**:
   Sincronizar os arquivos para o servidor de produção dedicado via `rsync`, preservando o arquivo de ambiente `.env`, e reconstruir os containers Docker:
   ```bash
   rsync -avz --exclude='.env' --exclude='.git' /home/viana/mogcounter-ai/ user@servidor:/path/to/mogcounter-ai/
   ssh user@servidor "cd /path/to/mogcounter-ai && docker compose up -d --build"
   ```
