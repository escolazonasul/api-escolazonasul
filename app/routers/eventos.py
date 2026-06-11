"""Rotas CRUD para agenda de eventos escolares."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from app.core.security import get_current_user
from app.database.mongo import (
    get_collection,
    is_valid_object_id,
    serialize_mongo_document,
    serialize_mongo_documents,
    to_object_id,
)
from app.models.schemas import EventoCreate, EventoPublic, EventoUpdate, MessageResponse


router = APIRouter(prefix="/eventos", tags=["Eventos"])
collection = get_collection("eventos")


def _normalize_evento_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Converte a data do evento para string ISO antes de salvar no MongoDB."""

    if "data_evento" in payload and payload["data_evento"] is not None:
        payload["data_evento"] = payload["data_evento"].isoformat()

    return payload


@router.get("", response_model=list[EventoPublic])
def listar_eventos(
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Lista eventos em ordem cronológica."""

    eventos = list(collection.find().sort("data_evento", 1))
    return serialize_mongo_documents(eventos)


@router.get("/{evento_id}", response_model=EventoPublic)
def buscar_evento(
    evento_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Busca um evento pelo identificador."""

    if not is_valid_object_id(evento_id):
        raise HTTPException(status_code=400, detail="ID de evento inválido.")

    evento = collection.find_one({"_id": to_object_id(evento_id)})

    if not evento:
        raise HTTPException(status_code=404, detail="Evento não encontrado.")

    return serialize_mongo_document(evento)


@router.post("", response_model=EventoPublic, status_code=status.HTTP_201_CREATED)
def criar_evento(
    payload: EventoCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Cria um novo evento na agenda escolar."""

    now = datetime.utcnow()
    document = _normalize_evento_payload(payload.model_dump())
    document.update(
        {
            "criado_por": current_user["email"],
            "criado_em": now,
            "atualizado_em": now,
        }
    )

    try:
        result = collection.insert_one(document)
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao salvar evento.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    return serialize_mongo_document(created)


@router.put("/{evento_id}", response_model=EventoPublic)
def atualizar_evento(
    evento_id: str,
    payload: EventoUpdate,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Atualiza parcialmente um evento."""

    if not is_valid_object_id(evento_id):
        raise HTTPException(status_code=400, detail="ID de evento inválido.")

    update_data = _normalize_evento_payload(
        payload.model_dump(exclude_unset=True, exclude_none=True)
    )

    if not update_data:
        raise HTTPException(status_code=400, detail="Nenhum campo enviado para atualização.")

    update_data["atualizado_em"] = datetime.utcnow()

    try:
        updated = collection.find_one_and_update(
            {"_id": to_object_id(evento_id)},
            {"$set": update_data},
            return_document=ReturnDocument.AFTER,
        )
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao atualizar evento.") from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Evento não encontrado.")

    return serialize_mongo_document(updated)


@router.delete("/{evento_id}", response_model=MessageResponse)
def deletar_evento(
    evento_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Remove um evento pelo identificador."""

    if not is_valid_object_id(evento_id):
        raise HTTPException(status_code=400, detail="ID de evento inválido.")

    try:
        result = collection.delete_one({"_id": to_object_id(evento_id)})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao remover evento.") from exc

    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Evento não encontrado.")

    return {"message": "Evento removido com sucesso."}
