"""Dependencias de seguranca, senha, token e RBAC da API."""

from __future__ import annotations

from base64 import urlsafe_b64decode, urlsafe_b64encode
import hashlib
import hmac
import json
import secrets
import time
from typing import Annotated, Any

from fastapi import Header, HTTPException, Request, status
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.database.mongo import get_collection, serialize_mongo_document


WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
PASSWORD_ALGORITHM = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 260_000
READ_ONLY_PROFILE = "Usu\u00e1rio"


def _b64encode(value: bytes) -> str:
    return urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return urlsafe_b64decode(f"{value}{padding}")


def hash_password(password: str) -> str:
    """Gera hash seguro para armazenar senha no MongoDB."""

    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )

    return (
        f"{PASSWORD_ALGORITHM}${PASSWORD_ITERATIONS}$"
        f"{_b64encode(salt)}${_b64encode(password_hash)}"
    )


def verify_password(password: str, password_hash: str | None) -> bool:
    """Compara senha enviada com hash salvo."""

    if not password_hash:
        return False

    try:
        algorithm, iterations, salt, stored_hash = password_hash.split("$", 3)
        if algorithm != PASSWORD_ALGORITHM:
            return False

        derived_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            _b64decode(salt),
            int(iterations),
        )
    except (ValueError, TypeError):
        return False

    return hmac.compare_digest(_b64encode(derived_hash), stored_hash)


def _sign_token_payload(payload_segment: str) -> str:
    signature = hmac.new(
        settings.auth_secret_key.encode("utf-8"),
        payload_segment.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _b64encode(signature)


def create_access_token(email: str) -> str:
    """Cria token Bearer assinado para o usuario autenticado."""

    expires_at = int(time.time() + settings.access_token_expire_minutes * 60)
    payload = {
        "sub": email.strip().lower(),
        "exp": expires_at,
        "nonce": secrets.token_urlsafe(12),
    }
    payload_segment = _b64encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signature_segment = _sign_token_payload(payload_segment)

    return f"{payload_segment}.{signature_segment}"


def decode_access_token(token: str) -> str:
    """Valida token Bearer e retorna o e-mail do usuario."""

    try:
        payload_segment, signature_segment = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Token invalido.") from exc

    expected_signature = _sign_token_payload(payload_segment)
    if not hmac.compare_digest(signature_segment, expected_signature):
        raise ValueError("Token invalido.")

    try:
        payload = json.loads(_b64decode(payload_segment))
        expires_at = int(payload["exp"])
        email = str(payload["sub"]).strip().lower()
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("Token invalido.") from exc

    if expires_at < int(time.time()):
        raise ValueError("Token expirado.")

    if not email:
        raise ValueError("Token invalido.")

    return email


def _email_from_authorization(authorization: str | None) -> str | None:
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Header Authorization deve usar Bearer token.",
        )

    try:
        return decode_access_token(token.strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalido ou expirado.",
        ) from exc


def get_authenticated_user(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_user_email: Annotated[str | None, Header(alias="X-User-Email")] = None,
) -> dict[str, Any]:
    """
    Autentica por Bearer token ou X-User-Email sem aplicar regra de escrita.

    MVP local legado:
    - O cliente pode enviar `X-User-Email`.
    - A API busca o usuario na colecao `usuarios`.
    """

    email = _email_from_authorization(authorization)

    if not email and x_user_email:
        email = x_user_email.strip().lower()

    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Informe Authorization Bearer token ou X-User-Email.",
        )

    try:
        user = get_collection("usuarios").find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Nao foi possivel consultar o banco de dados.",
        ) from exc

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario nao encontrado para a autenticacao informada.",
        )

    return serialize_mongo_document(user)


def get_current_user(
    request: Request,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_user_email: Annotated[str | None, Header(alias="X-User-Email")] = None,
) -> dict[str, Any]:
    """
    Autentica o usuario e aplica RBAC basico para rotas protegidas.

    Perfil "Usuario" pode executar apenas GET nas rotas que usam esta dependencia.
    Perfis "Administrador" e "Professor" podem executar GET, POST, PUT e DELETE.
    """

    serialized_user = get_authenticated_user(
        authorization=authorization,
        x_user_email=x_user_email,
    )

    if not serialized_user.get("email_validado", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cadastro ainda nao validado.",
        )

    if request.method in WRITE_METHODS and serialized_user.get("perfil") == READ_ONLY_PROFILE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Perfil Usuario possui permissao apenas para leitura.",
        )

    return serialized_user
