from pymongo import MongoClient

from app.core.config import get_settings


def get_mongo_client(timeout_ms: int = 5000) -> MongoClient:
    mongo_uri = get_settings().mongo_uri

    if not mongo_uri:
        raise RuntimeError(
            "Configure MONGO_URI no arquivo .env ou nas variaveis de ambiente."
        )

    return MongoClient(mongo_uri, serverSelectionTimeoutMS=timeout_ms)


def testar_conexao_mongo() -> None:
    cliente = get_mongo_client()

    try:
        cliente.admin.command("ping")
    finally:
        cliente.close()
