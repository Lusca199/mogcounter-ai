from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

import database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Reutiliza o pool compartilhado se já iniciado pelo bot, ou cria se rodar standalone
    await database.init_db()
    yield


app = FastAPI(title="MogCard Dashboard", lifespan=lifespan)
templates = Jinja2Templates(directory="web_dashboard/templates")


@app.get("/health", response_class=JSONResponse)
async def health():
    return {"status": "ok", "db_connected": database.pool is not None}


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "user_name": "Treinador Desconhecido",
            "aura": 0,
            "rank": "?",
            "card_color": "#3b82f6",
            "bg_url": "",
        },
    )


@app.get("/card/{user_id}", response_class=HTMLResponse)
async def get_card(request: Request, user_id: str, avatar: str = None):
    card = await database.get_user_card_data(user_id)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "user_name": card["user_name"],
            "aura": card["aura"],
            "rank": card["rank"],
            "card_color": card["card_color"],
            "bg_url": card["bg_url"],
            "user_id": user_id,
            "avatar_url": avatar,
        },
    )
