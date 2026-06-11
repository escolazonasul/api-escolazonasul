"""Rotas CRUD para o quadro de avisos."""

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
from app.models.schemas import AvisoCreate, AvisoPublic, AvisoUpdate, MessageResponse


router = APIRouter(prefix="/avisos", tags=["Avisos"])
collection = get_collection("avisos")


@router.get("", response_model=list[AvisoPublic])
def listar_avisos(
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Lista avisos, priorizando os mais recentes."""

    avisos = list(collection.find().sort("criado_em", -1))
    return serialize_mongo_documents(avisos)


@router.get("/{aviso_id}", response_model=AvisoPublic)
def buscar_aviso(
    aviso_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Busca um aviso pelo identificador."""

    if not is_valid_object_id(aviso_id):
        raise HTTPException(status_code=400, detail="ID de aviso inválido.")

    aviso = collection.find_one({"_id": to_object_id(aviso_id)})

    if not aviso:
        raise HTTPException(status_code=404, detail="Aviso não encontrado.")

    return serialize_mongo_document(aviso)


@router.post("", response_model=AvisoPublic, status_code=status.HTTP_201_CREATED)
def criar_aviso(
    payload: AvisoCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Cria um aviso no quadro de comunicação da escola."""

    now = datetime.utcnow()
    document = payload.model_dump()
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
        raise HTTPException(status_code=503, detail="Erro ao salvar aviso.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    return serialize_mongo_document(created)


@router.put("/{aviso_id}", response_model=AvisoPublic)
def atualizar_aviso(
    aviso_id: str,
    payload: AvisoUpdate,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Atualiza parcialmente um aviso."""

    if not is_valid_object_id(aviso_id):
        raise HTTPException(status_code=400, detail="ID de aviso inválido.")

    update_data = payload.model_dump(exclude_unset=True, exclude_none=True)

    if not update_data:
        raise HTTPException(status_code=400, detail="Nenhum campo enviado para atualização.")

    update_data["atualizado_em"] = datetime.utcnow()

    try:
        updated = collection.find_one_and_update(
            {"_id": to_object_id(aviso_id)},
            {"$set": update_data},
            return_document=ReturnDocument.AFTER,
        )
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao atualizar aviso.") from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Aviso não encontrado.")

    return serialize_mongo_document(updated)


@router.delete("/{aviso_id}", response_model=MessageResponse)
def deletar_aviso(
    aviso_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Remove um aviso pelo identificador."""

    if not is_valid_object_id(aviso_id):
        raise HTTPException(status_code=400, detail="ID de aviso inválido.")

    try:
        result = collection.delete_one({"_id": to_object_id(aviso_id)})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao remover aviso.") from exc

    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Aviso não encontrado.")

    return {"message": "Aviso removido com sucesso."}
