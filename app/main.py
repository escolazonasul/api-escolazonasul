from contextlib import asynccontextmanager

from fastapi import FastAPI, Response

from app.routers import avisos
from scripts.teste_banco import executar_teste_conexao


@asynccontextmanager
async def lifespan(app: FastAPI):
    executar_teste_conexao()
    yield


app = FastAPI(title="API - Escola Zona Sul", lifespan=lifespan)
app.include_router(avisos.router)


@app.get("/")
def home():
    return {
        "status": "Online",
        "mensagem": "Bem-vindo a API do Sistema de Gestao para Creches!",
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)
