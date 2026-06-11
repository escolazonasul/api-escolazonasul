from fastapi import APIRouter


router = APIRouter(prefix="/avisos", tags=["Avisos"])


@router.get("")
def listar_avisos():
    return [
        {
            "id": 1,
            "titulo": "Falta de Energia",
            "descricao": (
                "Prezados pais, hoje nao havera aula devido a manutencao "
                "na rede eletrica."
            ),
            "data": "2026-06-10",
        },
        {
            "id": 2,
            "titulo": "Confirmacao Festa Junina",
            "descricao": (
                "Nao esqueca de enviar a confirmacao de presenca para o "
                "nosso evento do sabado!"
            ),
            "data": "2026-06-15",
        },
    ]
