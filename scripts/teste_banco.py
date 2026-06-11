from app.database.mongo import testar_conexao_mongo


def executar_teste_conexao() -> None:
    print("Tentando conectar ao MongoDB Atlas...")
    testar_conexao_mongo()
    print("SUCESSO! A conexao com a nuvem foi estabelecida.")


def main() -> None:
    try:
        executar_teste_conexao()
    except Exception as erro:
        print("ERRO: Nao foi possivel conectar. Veja o motivo abaixo:")
        print(erro)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
