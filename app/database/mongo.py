"""Cliente MongoDB, coleções e helpers de serialização."""

from datetime import date, datetime
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.core.config import settings


_client: MongoClient | None = None


def get_mongo_client(timeout_ms: int = 5000) -> MongoClient:
    """Retorna um cliente MongoDB reutilizável para a aplicação."""

    global _client

    if not settings.mongo_uri:
        raise RuntimeError(
            "Configure MONGO_URI no arquivo .env ou nas variaveis de ambiente."
        )

    if _client is None:
        _client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=timeout_ms)

    return _client


def get_database() -> Database:
    """Retorna o banco de dados principal da aplicação."""

    return get_mongo_client()[settings.mongo_db_name]


def get_collection(collection_name: str) -> Collection:
    """Retorna uma coleção do MongoDB pelo nome."""

    return get_database()[collection_name]


def ensure_indexes() -> None:
    """Cria índices necessários para integridade e performance."""

    get_collection("usuarios").create_index(
        [("email", ASCENDING)],
        unique=True,
        name="usuarios_email_unique",
    )
    get_collection("avisos").create_index([("criado_em", ASCENDING)])
    get_collection("eventos").create_index([("data_evento", ASCENDING)])
    get_collection("galeria").create_index([("criado_em", ASCENDING)])


def testar_conexao_mongo() -> None:
    """Executa um ping no MongoDB para validar a conexão."""

    get_mongo_client().admin.command("ping")


def is_valid_object_id(value: str) -> bool:
    """Verifica se uma string pode ser convertida para ObjectId."""

    return ObjectId.is_valid(value)


def to_object_id(value: str) -> ObjectId:
    """Converte uma string válida em ObjectId."""

    return ObjectId(value)


def serialize_mongo_value(value: Any) -> Any:
    """Converte valores do MongoDB para tipos serializáveis pelo FastAPI."""

    if isinstance(value, ObjectId):
        return str(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, list):
        return [serialize_mongo_value(item) for item in value]

    if isinstance(value, dict):
        return serialize_mongo_document(value)

    return value


def serialize_mongo_document(document: dict[str, Any] | None) -> dict[str, Any] | None:
    """Mapeia `_id` para `id` e converte ObjectId para string."""

    if document is None:
        return None

    serialized: dict[str, Any] = {}

    for key, value in document.items():
        public_key = "id" if key == "_id" else key
        serialized[public_key] = serialize_mongo_value(value)

    return serialized


def serialize_mongo_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Serializa uma lista de documentos do MongoDB."""

    return [serialize_mongo_document(document) for document in documents if document]
