"""Schemas Pydantic para validação de entrada e resposta da API."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


PerfilUsuario = Literal["Administrador", "Professor", "Usuário"]
PrioridadeAviso = Literal["info", "alerta", "urgente"]


class MessageResponse(BaseModel):
    """Resposta simples para operações de escrita."""

    message: str


class UsuarioBase(BaseModel):
    """Campos principais da coleção `usuarios`."""

    nome: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    telefone: str = Field(default="", max_length=30)
    perfil: PerfilUsuario


class UsuarioCreate(UsuarioBase):
    """Payload para criação de usuário."""

    senha: str = Field(..., min_length=6, max_length=128)


class UsuarioUpdate(BaseModel):
    """Payload para atualização parcial de usuário."""

    nome: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    telefone: str | None = Field(default=None, max_length=30)
    perfil: PerfilUsuario | None = None
    senha: str | None = Field(default=None, min_length=6, max_length=128)


class UsuarioPublic(UsuarioBase):
    """Representação pública de um usuário persistido."""

    id: str
    email_validado: bool = False
    trocar_senha_primeiro_acesso: bool = False
    cadastro_aprovado_por_admin: bool = False
    cadastro_aprovado_por: str | None = None
    cadastro_aprovado_em: datetime | None = None
    criado_em: datetime | None = None
    atualizado_em: datetime | None = None


class UsuarioLogin(BaseModel):
    """Payload para login por e-mail e senha."""

    email: EmailStr
    senha: str = Field(..., min_length=6, max_length=128)


class UsuarioValidacaoCadastro(BaseModel):
    """Payload para confirmar cadastro com codigo enviado por e-mail."""

    email: EmailStr
    codigo: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class UsuarioReenvioCodigo(BaseModel):
    """Payload para reenviar codigo de validacao."""

    email: EmailStr


class UsuarioEsqueciSenha(BaseModel):
    """Payload para solicitar codigo de redefinicao de senha."""

    email: EmailStr


class UsuarioRedefinirSenha(BaseModel):
    """Payload para alterar senha usando codigo de redefinicao."""

    email: EmailStr
    codigo: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    nova_senha: str = Field(..., min_length=6, max_length=128)


class UsuarioAlterarSenha(BaseModel):
    """Payload para alterar a propria senha usando a senha atual."""

    senha_atual: str = Field(..., min_length=6, max_length=128)
    nova_senha: str = Field(..., min_length=6, max_length=128)


class UsuarioConfirmacaoCadastroAdministrativo(BaseModel):
    """Payload para aprovar cadastro criado por administrador."""

    email: EmailStr
    codigo: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class LoginResponse(BaseModel):
    """Resposta emitida apos login bem-sucedido."""

    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioPublic


class AvisoBase(BaseModel):
    """Campos principais da coleção `avisos`."""

    titulo: str = Field(..., min_length=3, max_length=160)
    mensagem: str = Field(..., min_length=3, max_length=1200)
    prioridade: PrioridadeAviso = "info"
    escola: str | None = Field(default=None, max_length=160)
    ativo: bool = True


class AvisoCreate(AvisoBase):
    """Payload para criação de aviso."""


class AvisoUpdate(BaseModel):
    """Payload para atualização parcial de aviso."""

    titulo: str | None = Field(default=None, min_length=3, max_length=160)
    mensagem: str | None = Field(default=None, min_length=3, max_length=1200)
    prioridade: PrioridadeAviso | None = None
    escola: str | None = Field(default=None, max_length=160)
    ativo: bool | None = None


class AvisoPublic(AvisoBase):
    """Representação pública de um aviso persistido."""

    id: str
    criado_por: str | None = None
    criado_em: datetime | None = None
    atualizado_em: datetime | None = None


class EventoBase(BaseModel):
    """Campos principais da coleção `eventos`."""

    titulo: str = Field(..., min_length=3, max_length=160)
    descricao: str = Field(..., min_length=3, max_length=1200)
    data_evento: date
    local: str = Field(..., min_length=2, max_length=160)
    escola: str | None = Field(default=None, max_length=160)


class EventoCreate(EventoBase):
    """Payload para criação de evento."""


class EventoUpdate(BaseModel):
    """Payload para atualização parcial de evento."""

    titulo: str | None = Field(default=None, min_length=3, max_length=160)
    descricao: str | None = Field(default=None, min_length=3, max_length=1200)
    data_evento: date | None = None
    local: str | None = Field(default=None, min_length=2, max_length=160)
    escola: str | None = Field(default=None, max_length=160)


class EventoPublic(EventoBase):
    """Representação pública de um evento persistido."""

    id: str
    criado_por: str | None = None
    criado_em: datetime | None = None
    atualizado_em: datetime | None = None


class GaleriaBase(BaseModel):
    """Campos principais da coleção `galeria`."""

    titulo: str = Field(..., min_length=3, max_length=160)
    descricao: str = Field(..., min_length=3, max_length=1200)
    imagem_url: str = Field(..., min_length=8, max_length=1000)
    escola: str | None = Field(default=None, max_length=160)


class GaleriaCreate(GaleriaBase):
    """Payload para criação de item da galeria."""


class GaleriaUpdate(BaseModel):
    """Payload para atualização parcial de item da galeria."""

    titulo: str | None = Field(default=None, min_length=3, max_length=160)
    descricao: str | None = Field(default=None, min_length=3, max_length=1200)
    imagem_url: str | None = Field(default=None, min_length=8, max_length=1000)
    escola: str | None = Field(default=None, max_length=160)


class GaleriaPublic(GaleriaBase):
    """Representação pública de um item da galeria persistido."""

    id: str
    criado_por: str | None = None
    criado_em: datetime | None = None
    atualizado_em: datetime | None = None
