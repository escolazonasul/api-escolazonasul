"""Rotas CRUD, login e validacao de usuarios."""

from datetime import datetime, timedelta
import secrets
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.config import settings
from app.core.email import send_email
from app.core.security import (
    create_access_token,
    get_authenticated_user,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database.mongo import (
    get_collection,
    is_valid_object_id,
    serialize_mongo_document,
    to_object_id,
)
from app.models.schemas import (
    LoginResponse,
    MessageResponse,
    UsuarioAlterarSenha,
    UsuarioConfirmacaoCadastroAdministrativo,
    UsuarioCreate,
    UsuarioEsqueciSenha,
    UsuarioLogin,
    UsuarioPublic,
    UsuarioRedefinirSenha,
    UsuarioReenvioCodigo,
    UsuarioUpdate,
    UsuarioValidacaoCadastro,
)


router = APIRouter(prefix="/usuarios", tags=["Usu\u00e1rios"])
collection = get_collection("usuarios")

SENSITIVE_USER_FIELDS = {
    "senha",
    "senha_hash",
    "codigo_validacao_hash",
    "codigo_validacao_criado_em",
    "codigo_validacao_expira_em",
    "codigo_validacao_tentativas",
    "redefinicao_senha_hash",
    "redefinicao_senha_criado_em",
    "redefinicao_senha_expira_em",
    "redefinicao_senha_tentativas",
    "cadastro_admin_email",
    "cadastro_admin_codigo_hash",
    "cadastro_admin_codigo_criado_em",
    "cadastro_admin_codigo_expira_em",
    "cadastro_admin_codigo_tentativas",
}
VALIDATION_CODE_ATTEMPT_LIMIT = 5
PASSWORD_RESET_ATTEMPT_LIMIT = 5
ADMIN_REGISTRATION_CODE_ATTEMPT_LIMIT = 5
ADMIN_PROFILE = "Administrador"


def _normalize_email(email: Any) -> str:
    """Normaliza e-mails para comparacao e persistencia."""

    return str(email).strip().lower()


def _normalize_usuario_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Normaliza campos de usuario antes de persistir."""

    if "email" in payload and payload["email"] is not None:
        payload["email"] = _normalize_email(payload["email"])

    if "nome" in payload and payload["nome"] is not None:
        payload["nome"] = payload["nome"].strip()

    if "telefone" in payload and payload["telefone"] is not None:
        payload["telefone"] = payload["telefone"].strip()

    return payload


def _serialize_usuario(document: dict[str, Any] | None) -> dict[str, Any]:
    """Serializa usuario removendo campos internos de autenticacao."""

    serialized = serialize_mongo_document(document) or {}

    for field in SENSITIVE_USER_FIELDS:
        serialized.pop(field, None)

    serialized.setdefault("email_validado", False)
    serialized.setdefault("trocar_senha_primeiro_acesso", False)
    serialized.setdefault("cadastro_aprovado_por_admin", False)
    return serialized


def _serialize_usuarios(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Serializa uma lista de usuarios sem dados sensiveis."""

    return [_serialize_usuario(document) for document in documents if document]


def _get_usuario_or_404(usuario_id: str) -> dict[str, Any]:
    """Busca um usuario pelo ID ou retorna erro HTTP adequado."""

    if not is_valid_object_id(usuario_id):
        raise HTTPException(status_code=400, detail="ID de usuario invalido.")

    usuario = collection.find_one({"_id": to_object_id(usuario_id)})

    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado.")

    return usuario


def _require_admin(current_user: dict[str, Any]) -> None:
    """Garante que a acao seja executada por um administrador."""

    if current_user.get("perfil") != ADMIN_PROFILE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas administradores podem executar esta acao.",
        )


def _generate_validation_code() -> str:
    """Gera codigo numerico de 6 digitos para confirmar cadastro."""

    return f"{secrets.randbelow(1_000_000):06d}"


def _validation_code_fields(code: str, now: datetime) -> dict[str, Any]:
    """Monta os campos persistidos para validacao de cadastro."""

    return {
        "codigo_validacao_hash": hash_password(code),
        "codigo_validacao_criado_em": now,
        "codigo_validacao_expira_em": now
        + timedelta(minutes=settings.validation_code_expire_minutes),
        "codigo_validacao_tentativas": 0,
    }


def _password_reset_code_fields(code: str, now: datetime) -> dict[str, Any]:
    """Monta os campos persistidos para redefinicao de senha."""

    return {
        "redefinicao_senha_hash": hash_password(code),
        "redefinicao_senha_criado_em": now,
        "redefinicao_senha_expira_em": now
        + timedelta(minutes=settings.validation_code_expire_minutes),
        "redefinicao_senha_tentativas": 0,
    }


def _admin_registration_code_fields(code: str, now: datetime) -> dict[str, Any]:
    """Monta os campos persistidos para aprovacao administrativa."""

    return {
        "cadastro_admin_codigo_hash": hash_password(code),
        "cadastro_admin_codigo_criado_em": now,
        "cadastro_admin_codigo_expira_em": now
        + timedelta(minutes=settings.validation_code_expire_minutes),
        "cadastro_admin_codigo_tentativas": 0,
    }


def _build_usuario_document(payload: UsuarioCreate, now: datetime) -> tuple[dict[str, Any], str]:
    """Cria documento de usuario com senha hasheada e codigo de validacao."""

    document = _normalize_usuario_payload(payload.model_dump())
    password = document.pop("senha")
    validation_code = _generate_validation_code()

    document.update(
        {
            "senha_hash": hash_password(password),
            "email_validado": False,
            "criado_em": now,
            "atualizado_em": now,
        }
    )
    document.update(_validation_code_fields(validation_code, now))

    return document, validation_code


def _build_admin_usuario_document(
    payload: UsuarioCreate,
    now: datetime,
    admin_email: str,
) -> tuple[dict[str, Any], str]:
    """Cria usuario pendente de aprovacao por codigo enviado ao admin."""

    document = _normalize_usuario_payload(payload.model_dump())
    password = document.pop("senha")
    approval_code = _generate_validation_code()

    document.update(
        {
            "senha_hash": hash_password(password),
            "email_validado": False,
            "trocar_senha_primeiro_acesso": True,
            "cadastro_aprovado_por_admin": False,
            "cadastro_admin_email": _normalize_email(admin_email),
            "criado_em": now,
            "atualizado_em": now,
        }
    )
    document.update(_admin_registration_code_fields(approval_code, now))

    return document, approval_code


def _log_support_code(kind: str, email: str, code: str) -> None:
    """Registra codigo temporario para suporte administrativo."""

    print(
        "[codigo-suporte] "
        f"tipo={kind} email={email} codigo={code} "
        f"expira_em_minutos={settings.validation_code_expire_minutes}"
    )


def _send_validation_code(email: str, code: str) -> None:
    """Envia codigo de validacao por e-mail ou loga em desenvolvimento."""

    _log_support_code("validacao-cadastro", email, code)

    subject = "Codigo de validacao do cadastro"
    body = (
        "Ola!\n\n"
        "Use o codigo abaixo para validar seu cadastro:\n\n"
        f"{code}\n\n"
        f"Este codigo expira em {settings.validation_code_expire_minutes} minutos."
    )

    try:
        send_email(email, subject, body)
    except Exception as exc:  # noqa: BLE001 - e-mail nao deve desfazer cadastro salvo.
        print(f"[email-error] Falha ao enviar codigo para {email}: {exc}")


def _send_admin_registration_code(admin_email: str, user_email: str, code: str) -> None:
    """Envia ao administrador o codigo para aprovar um novo cadastro."""

    _log_support_code("aprovacao-cadastro-admin", admin_email, code)

    subject = "Codigo para aprovar cadastro de usuario"
    body = (
        "Ola!\n\n"
        f"Voce esta cadastrando o usuario {user_email}.\n\n"
        "Use o codigo abaixo para aprovar este cadastro:\n\n"
        f"{code}\n\n"
        f"Este codigo expira em {settings.validation_code_expire_minutes} minutos."
    )

    try:
        send_email(admin_email, subject, body)
    except Exception as exc:  # noqa: BLE001 - e-mail nao deve desfazer cadastro salvo.
        print(f"[email-error] Falha ao enviar aprovacao para {admin_email}: {exc}")


def _send_password_reset_code(email: str, code: str) -> None:
    """Envia codigo para redefinicao de senha ou registra falha."""

    _log_support_code("redefinicao-senha", email, code)

    subject = "Codigo para redefinir sua senha"
    body = (
        "Ola!\n\n"
        "Use o codigo abaixo para redefinir sua senha:\n\n"
        f"{code}\n\n"
        f"Este codigo expira em {settings.validation_code_expire_minutes} minutos."
    )

    try:
        send_email(email, subject, body)
    except Exception as exc:  # noqa: BLE001 - e-mail nao deve impedir o fluxo.
        print(f"[email-error] Falha ao enviar redefinicao para {email}: {exc}")


@router.post(
    "/bootstrap-admin",
    response_model=UsuarioPublic,
    status_code=status.HTTP_201_CREATED,
)
def bootstrap_admin(payload: UsuarioCreate) -> dict[str, Any]:
    """
    Cria o primeiro administrador do MVP.

    Esta rota so funciona enquanto a colecao `usuarios` estiver vazia. Depois disso,
    novos cadastros devem ser feitos por usuario com perfil Administrador ou Professor.
    """

    if collection.count_documents({}) > 0:
        raise HTTPException(
            status_code=400,
            detail="Bootstrap indisponivel: ja existe usuario cadastrado.",
        )

    if payload.perfil != "Administrador":
        raise HTTPException(
            status_code=400,
            detail="O primeiro usuario precisa ter perfil Administrador.",
        )

    now = datetime.utcnow()
    document, validation_code = _build_usuario_document(payload, now)

    try:
        result = collection.insert_one(document)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao salvar usuario.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    _send_validation_code(document["email"], validation_code)
    return _serialize_usuario(created)


@router.post("/login", response_model=LoginResponse)
def login(payload: UsuarioLogin) -> dict[str, Any]:
    """Autentica usuario por e-mail e senha."""

    email = _normalize_email(payload.email)

    try:
        usuario = collection.find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao consultar usuario.",
        ) from exc

    if not usuario or not verify_password(payload.senha, usuario.get("senha_hash")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha invalidos.",
        )

    if not usuario.get("email_validado", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cadastro ainda nao validado. Informe o codigo enviado por e-mail.",
        )

    return {
        "access_token": create_access_token(usuario["email"]),
        "token_type": "bearer",
        "usuario": _serialize_usuario(usuario),
    }


@router.post("/esqueci-senha", response_model=MessageResponse)
def solicitar_redefinicao_senha(payload: UsuarioEsqueciSenha) -> dict[str, str]:
    """Gera codigo temporario para redefinicao de senha."""

    email = _normalize_email(payload.email)
    now = datetime.utcnow()
    generic_message = "Se o e-mail estiver cadastrado, um codigo de redefinicao foi enviado."

    try:
        usuario = collection.find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao consultar usuario.",
        ) from exc

    if not usuario:
        return {"message": generic_message}

    reset_code = _generate_validation_code()
    update_fields = _password_reset_code_fields(reset_code, now)
    update_fields["atualizado_em"] = now

    try:
        collection.update_one({"_id": usuario["_id"]}, {"$set": update_fields})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao gerar codigo de redefinicao.",
        ) from exc

    _send_password_reset_code(email, reset_code)
    return {"message": generic_message}


@router.post("/redefinir-senha", response_model=MessageResponse)
def redefinir_senha(payload: UsuarioRedefinirSenha) -> dict[str, str]:
    """Altera senha usando codigo temporario enviado por e-mail."""

    email = _normalize_email(payload.email)
    now = datetime.utcnow()

    try:
        usuario = collection.find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao consultar usuario.",
        ) from exc

    if not usuario:
        raise HTTPException(status_code=400, detail="Codigo invalido ou expirado.")

    expires_at = usuario.get("redefinicao_senha_expira_em")
    if not isinstance(expires_at, datetime) or expires_at < now:
        raise HTTPException(
            status_code=400,
            detail="Codigo expirado. Solicite um novo codigo.",
        )

    attempts = int(usuario.get("redefinicao_senha_tentativas", 0))
    if attempts >= PASSWORD_RESET_ATTEMPT_LIMIT:
        raise HTTPException(
            status_code=400,
            detail="Limite de tentativas atingido. Solicite um novo codigo.",
        )

    if not verify_password(payload.codigo, usuario.get("redefinicao_senha_hash")):
        collection.update_one(
            {"_id": usuario["_id"]},
            {
                "$inc": {"redefinicao_senha_tentativas": 1},
                "$set": {"atualizado_em": now},
            },
        )
        raise HTTPException(status_code=400, detail="Codigo invalido.")

    try:
        collection.update_one(
            {"_id": usuario["_id"]},
            {
                "$set": {
                    "senha_hash": hash_password(payload.nova_senha),
                    "email_validado": True,
                    "trocar_senha_primeiro_acesso": False,
                    "atualizado_em": now,
                },
                "$unset": {
                    "redefinicao_senha_hash": "",
                    "redefinicao_senha_criado_em": "",
                    "redefinicao_senha_expira_em": "",
                    "redefinicao_senha_tentativas": "",
                },
            },
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao redefinir senha.",
        ) from exc

    return {"message": "Senha alterada com sucesso."}


@router.post("/validar-cadastro", response_model=UsuarioPublic)
def validar_cadastro(payload: UsuarioValidacaoCadastro) -> dict[str, Any]:
    """Confirma o cadastro usando o codigo enviado por e-mail."""

    email = _normalize_email(payload.email)
    now = datetime.utcnow()

    try:
        usuario = collection.find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao consultar usuario.",
        ) from exc

    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado.")

    if usuario.get("email_validado", False):
        return _serialize_usuario(usuario)

    expires_at = usuario.get("codigo_validacao_expira_em")
    if not isinstance(expires_at, datetime) or expires_at < now:
        raise HTTPException(
            status_code=400,
            detail="Codigo expirado. Solicite um novo codigo.",
        )

    attempts = int(usuario.get("codigo_validacao_tentativas", 0))
    if attempts >= VALIDATION_CODE_ATTEMPT_LIMIT:
        raise HTTPException(
            status_code=400,
            detail="Limite de tentativas atingido. Solicite um novo codigo.",
        )

    if not verify_password(payload.codigo, usuario.get("codigo_validacao_hash")):
        collection.update_one(
            {"_id": usuario["_id"]},
            {
                "$inc": {"codigo_validacao_tentativas": 1},
                "$set": {"atualizado_em": now},
            },
        )
        raise HTTPException(status_code=400, detail="Codigo invalido.")

    try:
        updated = collection.find_one_and_update(
            {"_id": usuario["_id"]},
            {
                "$set": {
                    "email_validado": True,
                    "atualizado_em": now,
                },
                "$unset": {
                    "codigo_validacao_hash": "",
                    "codigo_validacao_criado_em": "",
                    "codigo_validacao_expira_em": "",
                    "codigo_validacao_tentativas": "",
                },
            },
            return_document=ReturnDocument.AFTER,
        )
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao validar cadastro.") from exc

    return _serialize_usuario(updated)


@router.post("/reenviar-codigo-validacao", response_model=MessageResponse)
def reenviar_codigo_validacao(payload: UsuarioReenvioCodigo) -> dict[str, str]:
    """Gera e envia um novo codigo de validacao."""

    email = _normalize_email(payload.email)
    now = datetime.utcnow()

    try:
        usuario = collection.find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao consultar usuario.",
        ) from exc

    generic_message = "Se o e-mail estiver cadastrado, um novo codigo foi enviado."
    if not usuario:
        return {"message": generic_message}

    if usuario.get("email_validado", False):
        return {"message": "Cadastro ja validado."}

    if usuario.get("cadastro_admin_codigo_hash"):
        return {"message": generic_message}

    validation_code = _generate_validation_code()
    update_fields = _validation_code_fields(validation_code, now)
    update_fields["atualizado_em"] = now

    try:
        collection.update_one({"_id": usuario["_id"]}, {"$set": update_fields})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao gerar novo codigo.") from exc

    _send_validation_code(email, validation_code)
    return {"message": generic_message}


@router.post("/cadastro", response_model=UsuarioPublic, status_code=status.HTTP_201_CREATED)
def cadastrar_usuario_publico(payload: UsuarioCreate) -> dict[str, Any]:
    """Permite auto cadastro publico apenas para perfil Usuario."""

    if payload.perfil != "Usu\u00e1rio":
        raise HTTPException(
            status_code=400,
            detail="Auto cadastro permite apenas perfil Usuario.",
        )

    now = datetime.utcnow()
    document, validation_code = _build_usuario_document(payload, now)

    if collection.find_one({"email": document["email"]}):
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.")

    try:
        result = collection.insert_one(document)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao salvar usuario.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    _send_validation_code(document["email"], validation_code)
    return _serialize_usuario(created)


@router.post(
    "/cadastro-administrativo",
    response_model=UsuarioPublic,
    status_code=status.HTTP_201_CREATED,
)
def cadastrar_usuario_administrativo(
    payload: UsuarioCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Cria usuario pendente de aprovacao por codigo enviado ao administrador."""

    _require_admin(current_user)

    admin_email = _normalize_email(current_user["email"])
    now = datetime.utcnow()
    document, approval_code = _build_admin_usuario_document(payload, now, admin_email)

    if collection.find_one({"email": document["email"]}):
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.")

    try:
        result = collection.insert_one(document)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao salvar usuario.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    _send_admin_registration_code(admin_email, document["email"], approval_code)
    return _serialize_usuario(created)


@router.post(
    "/cadastro-administrativo/confirmar",
    response_model=UsuarioPublic,
)
def confirmar_cadastro_administrativo(
    payload: UsuarioConfirmacaoCadastroAdministrativo,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Aprova cadastro administrativo usando codigo enviado ao admin."""

    _require_admin(current_user)

    admin_email = _normalize_email(current_user["email"])
    email = _normalize_email(payload.email)
    now = datetime.utcnow()

    try:
        usuario = collection.find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao consultar usuario.",
        ) from exc

    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado.")

    if usuario.get("email_validado", False):
        return _serialize_usuario(usuario)

    if not usuario.get("cadastro_admin_codigo_hash"):
        raise HTTPException(
            status_code=400,
            detail="Cadastro nao possui aprovacao administrativa pendente.",
        )

    approval_email = usuario.get("cadastro_admin_email")
    if approval_email and _normalize_email(approval_email) != admin_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Codigo enviado para outro administrador.",
        )

    expires_at = usuario.get("cadastro_admin_codigo_expira_em")
    if not isinstance(expires_at, datetime) or expires_at < now:
        raise HTTPException(
            status_code=400,
            detail="Codigo expirado. Solicite um novo codigo.",
        )

    attempts = int(usuario.get("cadastro_admin_codigo_tentativas", 0))
    if attempts >= ADMIN_REGISTRATION_CODE_ATTEMPT_LIMIT:
        raise HTTPException(
            status_code=400,
            detail="Limite de tentativas atingido. Solicite um novo codigo.",
        )

    if not verify_password(payload.codigo, usuario.get("cadastro_admin_codigo_hash")):
        collection.update_one(
            {"_id": usuario["_id"]},
            {
                "$inc": {"cadastro_admin_codigo_tentativas": 1},
                "$set": {"atualizado_em": now},
            },
        )
        raise HTTPException(status_code=400, detail="Codigo invalido.")

    try:
        updated = collection.find_one_and_update(
            {"_id": usuario["_id"]},
            {
                "$set": {
                    "email_validado": True,
                    "cadastro_aprovado_por_admin": True,
                    "cadastro_aprovado_por": admin_email,
                    "cadastro_aprovado_em": now,
                    "atualizado_em": now,
                },
                "$unset": {
                    "cadastro_admin_email": "",
                    "cadastro_admin_codigo_hash": "",
                    "cadastro_admin_codigo_criado_em": "",
                    "cadastro_admin_codigo_expira_em": "",
                    "cadastro_admin_codigo_tentativas": "",
                },
            },
            return_document=ReturnDocument.AFTER,
        )
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao aprovar cadastro.") from exc

    return _serialize_usuario(updated)


@router.post(
    "/cadastro-administrativo/reenviar-codigo",
    response_model=MessageResponse,
)
def reenviar_codigo_cadastro_administrativo(
    payload: UsuarioReenvioCodigo,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Reenvia ao admin o codigo de aprovacao de cadastro pendente."""

    _require_admin(current_user)

    admin_email = _normalize_email(current_user["email"])
    email = _normalize_email(payload.email)
    now = datetime.utcnow()

    try:
        usuario = collection.find_one({"email": email})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Erro ao consultar usuario.",
        ) from exc

    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado.")

    if usuario.get("email_validado", False):
        return {"message": "Cadastro ja aprovado."}

    if not usuario.get("cadastro_admin_codigo_hash"):
        raise HTTPException(
            status_code=400,
            detail="Cadastro nao possui aprovacao administrativa pendente.",
        )

    approval_code = _generate_validation_code()
    update_fields = _admin_registration_code_fields(approval_code, now)
    update_fields["cadastro_admin_email"] = admin_email
    update_fields["atualizado_em"] = now

    try:
        collection.update_one({"_id": usuario["_id"]}, {"$set": update_fields})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao gerar novo codigo.") from exc

    _send_admin_registration_code(admin_email, email, approval_code)
    return {"message": "Codigo de aprovacao enviado ao administrador."}


@router.post("/minha-senha", response_model=MessageResponse)
def alterar_minha_senha(
    payload: UsuarioAlterarSenha,
    current_user: dict[str, Any] = Depends(get_authenticated_user),
) -> dict[str, str]:
    """Altera a propria senha usando a senha atual."""

    if not current_user.get("email_validado", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cadastro ainda nao validado.",
        )

    if not verify_password(payload.senha_atual, current_user.get("senha_hash")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Senha atual invalida.",
        )

    now = datetime.utcnow()
    email = _normalize_email(current_user["email"])

    try:
        result = collection.update_one(
            {"email": email},
            {
                "$set": {
                    "senha_hash": hash_password(payload.nova_senha),
                    "trocar_senha_primeiro_acesso": False,
                    "atualizado_em": now,
                }
            },
        )
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao alterar senha.") from exc

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado.")

    return {"message": "Senha alterada com sucesso."}


@router.get("", response_model=list[UsuarioPublic])
def listar_usuarios(
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Lista usuarios cadastrados, ordenados por nome."""

    usuarios = list(collection.find().sort("nome", 1))
    return _serialize_usuarios(usuarios)


@router.get("/{usuario_id}", response_model=UsuarioPublic)
def buscar_usuario(
    usuario_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Busca um usuario pelo identificador do MongoDB."""

    return _serialize_usuario(_get_usuario_or_404(usuario_id))


@router.post("", response_model=UsuarioPublic, status_code=status.HTTP_201_CREATED)
def criar_usuario(
    payload: UsuarioCreate,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Cria um usuario com e-mail unico e envia codigo de validacao."""

    _require_admin(_current_user)

    now = datetime.utcnow()
    document, validation_code = _build_usuario_document(payload, now)

    if collection.find_one({"email": document["email"]}):
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.")

    try:
        result = collection.insert_one(document)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao salvar usuario.") from exc

    created = collection.find_one({"_id": result.inserted_id})
    _send_validation_code(document["email"], validation_code)
    return _serialize_usuario(created)


@router.put("/{usuario_id}", response_model=UsuarioPublic)
def atualizar_usuario(
    usuario_id: str,
    payload: UsuarioUpdate,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Atualiza parcialmente os dados de um usuario."""

    _require_admin(_current_user)

    if not is_valid_object_id(usuario_id):
        raise HTTPException(status_code=400, detail="ID de usuario invalido.")

    update_data = _normalize_usuario_payload(
        payload.model_dump(exclude_unset=True, exclude_none=True)
    )

    if not update_data:
        raise HTTPException(status_code=400, detail="Nenhum campo enviado para atualizacao.")

    if "email" in update_data:
        existing = collection.find_one(
            {"email": update_data["email"], "_id": {"$ne": ObjectId(usuario_id)}}
        )
        if existing:
            raise HTTPException(status_code=400, detail="E-mail ja cadastrado.")

    password = update_data.pop("senha", None)
    if password:
        update_data["senha_hash"] = hash_password(password)
        update_data["trocar_senha_primeiro_acesso"] = True

    update_data["atualizado_em"] = datetime.utcnow()

    try:
        updated = collection.find_one_and_update(
            {"_id": to_object_id(usuario_id)},
            {"$set": update_data},
            return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=400, detail="E-mail ja cadastrado.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao atualizar usuario.") from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado.")

    return _serialize_usuario(updated)


@router.delete("/{usuario_id}", response_model=MessageResponse)
def deletar_usuario(
    usuario_id: str,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Remove um usuario pelo identificador."""

    _require_admin(_current_user)

    if not is_valid_object_id(usuario_id):
        raise HTTPException(status_code=400, detail="ID de usuario invalido.")

    try:
        result = collection.delete_one({"_id": to_object_id(usuario_id)})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Erro ao remover usuario.") from exc

    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado.")

    return {"message": "Usuario removido com sucesso."}
