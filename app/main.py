"""Entrypoint da API REST do Sistema de Gestão para Creches Comunitárias."""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.database.mongo import ensure_indexes, get_database
from app.routers import avisos, eventos, galeria, usuarios


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa recursos da aplicação antes de aceitar requisições."""

    ensure_indexes()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="API RESTful para gestão de creches comunitárias.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(usuarios.router)
app.include_router(avisos.router)
app.include_router(eventos.router)
app.include_router(galeria.router)


@app.get("/", tags=["Status"])
def home() -> dict[str, str]:
    """Retorna informações básicas da API."""

    return {
        "status": "Online",
        "mensagem": "API do Sistema de Gestão para Creches Comunitárias",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Status"])
def health_check() -> dict[str, Any]:
    """Verifica se a API consegue se comunicar com o MongoDB."""

    try:
        get_database().command("ping")
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB indisponível.",
        ) from exc

    return {
        "status": "ok",
        "database": settings.mongo_db_name,
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    """Evita erro 404 para requisições automáticas de favicon."""

    return Response(status_code=204)
