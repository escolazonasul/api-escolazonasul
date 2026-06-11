"""Rotas CRUD para galeria de atividades escolares."""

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
from app.models.schemas import GaleriaCreate, GaleriaPublic, GaleriaUpdate, MessageResponse


router = APIRouter(prefix="/galeria", tags=["Galeria"])
collection = get_collection("galeria")


@router.get("", response_model=list[GaleriaPublic])
def listar_galeria(
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Lista itens da galeria, priorizando os mais recentes."""

    itens = list(collection.find().sort("criado_em", -1))
    return serialize_mongo_documents(itens)


@router.get("/{item_id}", response_model=GaleriaPublic)
def buscar_item_galeria(
    item_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Busca um item da galeria pelo identificador."""

    if not is_valid_object_id(item_id):
        raise HTTPException(status_code=400, detail="ID de item da galeria inválido.")

    item = collection.find_one({"_id": to_object_id(item_id)})

    if not item:
        raise HTTPException(status_code=404, detail="Item da galeria não encontrado.")

    return serialize_mongo_document(item)


@router.post("", response_model=GaleriaPublic, status_code=status.HTTP_201_CREATED)
def criar_item_galeria(
    payload: GaleriaCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Cria um item na galeria de atividades."""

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
        raise HTTPException(status_code=503, detail="Erro ao salvar item da galeria.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    return serialize_mongo_document(created)


@router.put("/{item_id}", response_model=GaleriaPublic)
def atualizar_item_galeria(
    item_id: str,
    payload: GaleriaUpdate,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Atualiza parcialmente um item da galeria."""

    if not is_valid_object_id(item_id):
        raise HTTPException(status_code=400, detail="ID de item da galeria inválido.")

    update_data = payload.model_dump(exclude_unset=True, exclude_none=True)

    if not update_data:
        raise HTTPException(status_code=400, detail="Nenhum campo enviado para atualização.")

    update_data["atualizado_em"] = datetime.utcnow()

    try:
        updated = collection.find_one_and_update(
            {"_id": to_object_id(item_id)},
            {"$set": update_data},
            return_document=ReturnDocument.AFTER,
        )
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao atualizar item da galeria.") from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Item da galeria não encontrado.")

    return serialize_mongo_document(updated)


@router.delete("/{item_id}", response_model=MessageResponse)
def deletar_item_galeria(
    item_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Remove um item da galeria pelo identificador."""

    if not is_valid_object_id(item_id):
        raise HTTPException(status_code=400, detail="ID de item da galeria inválido.")

    try:
        result = collection.delete_one({"_id": to_object_id(item_id)})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao remover item da galeria.") from exc

    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item da galeria não encontrado.")

    return {"message": "Item da galeria removido com sucesso."}
