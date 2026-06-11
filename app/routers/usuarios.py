"""Rotas CRUD para gerenciamento de usuários."""

from datetime import datetime
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.security import get_current_user
from app.database.mongo import (
    get_collection,
    is_valid_object_id,
    serialize_mongo_document,
    serialize_mongo_documents,
    to_object_id,
)
from app.models.schemas import MessageResponse, UsuarioCreate, UsuarioPublic, UsuarioUpdate


router = APIRouter(prefix="/usuarios", tags=["Usuários"])
collection = get_collection("usuarios")


def _normalize_usuario_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Normaliza campos de usuário antes de persistir."""

    if "email" in payload and payload["email"] is not None:
        payload["email"] = str(payload["email"]).strip().lower()

    if "nome" in payload and payload["nome"] is not None:
        payload["nome"] = payload["nome"].strip()

    if "telefone" in payload and payload["telefone"] is not None:
        payload["telefone"] = payload["telefone"].strip()

    return payload


def _get_usuario_or_404(usuario_id: str) -> dict[str, Any]:
    """Busca um usuário pelo ID ou retorna erro HTTP adequado."""

    if not is_valid_object_id(usuario_id):
        raise HTTPException(status_code=400, detail="ID de usuário inválido.")

    usuario = collection.find_one({"_id": to_object_id(usuario_id)})

    if not usuario:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    return usuario


@router.post(
    "/bootstrap-admin",
    response_model=UsuarioPublic,
    status_code=status.HTTP_201_CREATED,
)
def bootstrap_admin(payload: UsuarioCreate) -> dict[str, Any]:
    """
    Cria o primeiro administrador do MVP.

    Esta rota só funciona enquanto a coleção `usuarios` estiver vazia. Depois disso,
    novos cadastros devem ser feitos por usuário com perfil Administrador ou Professor.
    """

    if collection.count_documents({}) > 0:
        raise HTTPException(
            status_code=400,
            detail="Bootstrap indisponível: já existe usuário cadastrado.",
        )

    if payload.perfil != "Administrador":
        raise HTTPException(
            status_code=400,
            detail="O primeiro usuário precisa ter perfil Administrador.",
        )

    now = datetime.utcnow()
    document = _normalize_usuario_payload(payload.model_dump())
    document.update({"criado_em": now, "atualizado_em": now})

    try:
        result = collection.insert_one(document)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail já cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao salvar usuário.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    return serialize_mongo_document(created)


@router.get("", response_model=list[UsuarioPublic])
def listar_usuarios(
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Lista usuários cadastrados, ordenados por nome."""

    usuarios = list(collection.find().sort("nome", 1))
    return serialize_mongo_documents(usuarios)


@router.get("/{usuario_id}", response_model=UsuarioPublic)
def buscar_usuario(
    usuario_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Busca um usuário pelo identificador do MongoDB."""

    return serialize_mongo_document(_get_usuario_or_404(usuario_id))


@router.post("", response_model=UsuarioPublic, status_code=status.HTTP_201_CREATED)
def criar_usuario(
    payload: UsuarioCreate,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Cria um usuário com e-mail único."""

    now = datetime.utcnow()
    document = _normalize_usuario_payload(payload.model_dump())
    document.update({"criado_em": now, "atualizado_em": now})

    if collection.find_one({"email": document["email"]}):
        raise HTTPException(status_code=400, detail="E-mail já cadastrado.")

    try:
        result = collection.insert_one(document)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail já cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao salvar usuário.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    return serialize_mongo_document(created)


@router.put("/{usuario_id}", response_model=UsuarioPublic)
def atualizar_usuario(
    usuario_id: str,
    payload: UsuarioUpdate,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Atualiza parcialmente os dados de um usuário."""

    if not is_valid_object_id(usuario_id):
        raise HTTPException(status_code=400, detail="ID de usuário inválido.")

    update_data = _normalize_usuario_payload(
        payload.model_dump(exclude_unset=True, exclude_none=True)
    )

    if not update_data:
        raise HTTPException(status_code=400, detail="Nenhum campo enviado para atualização.")

    if "email" in update_data:
        existing = collection.find_one(
            {"email": update_data["email"], "_id": {"$ne": ObjectId(usuario_id)}}
        )
        if existing:
            raise HTTPException(status_code=400, detail="E-mail já cadastrado.")

    update_data["atualizado_em"] = datetime.utcnow()

    try:
        updated = collection.find_one_and_update(
            {"_id": to_object_id(usuario_id)},
            {"$set": update_data},
            return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail já cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao atualizar usuário.") from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    return serialize_mongo_document(updated)


@router.delete("/{usuario_id}", response_model=MessageResponse)
def deletar_usuario(
    usuario_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Remove um usuário pelo identificador."""

    if not is_valid_object_id(usuario_id):
        raise HTTPException(status_code=400, detail="ID de usuário inválido.")

    try:
        result = collection.delete_one({"_id": to_object_id(usuario_id)})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao remover usuário.") from exc

    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    return {"message": "Usuário removido com sucesso."}
