> `#feitocomIA/continuedwithAI` · `#continuedwithAI`

# Guia de Teste Local — MogCounter AI 1.00 (Season 1)

## 1. Executando via Docker Compose (Recomendado)

O Docker Compose sobe o bot, o FastAPI e o PostgreSQL 16 configurados corretamente em um único comando:

```bash
cp .env.example .env
# Preencha DISCORD_TOKEN e demais variáveis no .env
docker compose up --build
```

- **Web Dashboard**: `http://localhost:8080`
- **Endpoint de Saúde**: `http://localhost:8080/health`
- **PostgreSQL**: Porta hospedeira **`5433`** (mapeada para `5432` internamente).

---

## 2. Deploy Remoto 24/7 (Rsync + Docker)

Para sincronizar o código atualizado com um servidor de produção dedicado e reconstruir os containers sem apagar o arquivo `.env`:

```bash
rsync -avz --exclude='.env' --exclude='.git' /home/viana/mogcounter-ai/ user@servidor:/path/to/mogcounter-ai/
ssh user@servidor "cd /path/to/mogcounter-ai && docker compose up -d --build"
```

---

## 3. Executando os Testes Unitários

Para rodar a suíte completa de testes unitários (tires, cálculos, card 2D Pillow, versão e API endpoints):

```bash
docker compose exec bot python3 -m unittest discover -s tests -v
```

Ou localmente no host:

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```
