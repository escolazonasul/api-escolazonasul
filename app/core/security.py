"""Dependências de segurança e RBAC da API."""

from typing import Annotated, Any

from fastapi import Header, HTTPException, Request, status
from pymongo.errors import PyMongoError

from app.database.mongo import get_collection, serialize_mongo_document


WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def get_current_user(
    request: Request,
    x_user_email: Annotated[str | None, Header(alias="X-User-Email")] = None,
) -> dict[str, Any]:
    """
    Simula autenticação por e-mail e aplica controle de acesso por perfil.

    MVP local:
    - O cliente envia `X-User-Email`.
    - A API busca o usuário na coleção `usuarios`.
    - Perfil "Usuário" pode executar apenas GET.
    - Perfis "Administrador" e "Professor" podem executar GET, POST, PUT e DELETE.
    """

    if not x_user_email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Header X-User-Email é obrigatório.",
        )

    email = x_user_email.strip().lower()

    try:
        user = get_collection("usuarios").find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível consultar o banco de dados.",
        ) from exc

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado para o e-mail informado.",
        )

    serialized_user = serialize_mongo_document(user)

    if request.method in WRITE_METHODS and serialized_user.get("perfil") == "Usuário":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Perfil Usuário possui permissão apenas para leitura.",
        )

    return serialized_user
