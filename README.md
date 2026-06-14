# API-EscolaZonaSul

API REST para um sistema de gestao escolar/comunitaria, criada com FastAPI e
MongoDB. O projeto atende cadastros de usuarios, autenticacao, avisos, eventos e
galeria.

## Tecnologias

- Python 3.10+
- FastAPI
- Pydantic
- PyMongo
- MongoDB Atlas ou MongoDB local
- Uvicorn

## Recursos principais

- Cadastro de usuarios com senha
- Hash seguro de senha antes de salvar no banco
- Validacao de cadastro por codigo de 6 digitos enviado por e-mail
- Login com e-mail e senha
- Recuperacao de senha por codigo temporario
- Token Bearer para proteger rotas
- Compatibilidade temporaria com o header antigo `X-User-Email`
- CRUD de usuarios, avisos, eventos e galeria
- Documentacao automatica via Swagger em `/docs`

## Estrutura do projeto

```text
.
├── app/
│   ├── core/
│   │   ├── config.py
│   │   ├── email.py
│   │   └── security.py
│   ├── database/
│   │   └── mongo.py
│   ├── models/
│   │   └── schemas.py
│   ├── routers/
│   │   ├── avisos.py
│   │   ├── eventos.py
│   │   ├── galeria.py
│   │   └── usuarios.py
│   └── main.py
├── scripts/
│   └── teste_banco.py
├── main.py
├── requirements.txt
└── .env.example
```

## Configuracao do ambiente

Na raiz do projeto, crie e ative o ambiente virtual:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Instale as dependencias:

```powershell
pip install -r requirements.txt
```

Crie o arquivo `.env` com base no exemplo:

```powershell
Copy-Item .env.example .env
```

Configure as variaveis:

```env
MONGO_URI=mongodb+srv://usuario:senha@cluster.mongodb.net/?retryWrites=true&w=majority
MONGO_DB_NAME=escola_data
APP_NAME=Sistema de Gestao para Creches Comunitarias
APP_VERSION=0.1.0

AUTH_SECRET_KEY=troque-por-uma-chave-grande-e-secreta
ACCESS_TOKEN_EXPIRE_MINUTES=60
VALIDATION_CODE_EXPIRE_MINUTES=15

EMAIL_PROVIDER=smtp
EMAIL_FROM=nao-responda@seudominio.com
EMAIL_FROM_NAME=Escola Zona Sul
BREVO_API_KEY=

SMTP_HOST=smtp.seudominio.com
SMTP_PORT=587
SMTP_USERNAME=usuario-smtp
SMTP_PASSWORD=senha-smtp
SMTP_USE_TLS=true
```

Os codigos temporarios tambem aparecem no console/log do backend com o prefixo
`[codigo-suporte]`. Isso permite suporte administrativo quando o SMTP falhar.

Em producao no Render, prefira envio via API HTTPS da Brevo:

```env
EMAIL_PROVIDER=brevo
BREVO_API_KEY=sua-chave-api-da-brevo
EMAIL_FROM=brothersbrawlsgames@gmail.com
EMAIL_FROM_NAME=escolazonasul
```

## Executando a API

Com o ambiente virtual ativo:

```powershell
uvicorn main:app --reload
```

URLs uteis:

- API: `http://127.0.0.1:8000`
- Swagger: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Health check: `http://127.0.0.1:8000/health`

## Fluxo de autenticacao

### 1. Criar o primeiro administrador

Use esta rota apenas quando a colecao `usuarios` estiver vazia:

```http
POST /usuarios/bootstrap-admin
```

Payload:

```json
{
  "nome": "Mateus TI",
  "email": "mateuzao88@gmail.com",
  "telefone": "(11) 99387-2244",
  "perfil": "Administrador",
  "senha": "******"
}
```

Depois do cadastro, a API gera um codigo de validacao.

### Auto cadastro de usuario comum

Use esta rota para permitir que uma pessoa crie a propria conta com perfil
`Usuário`, sem estar logada:

```http
POST /usuarios/cadastro
```

Payload:

```json
{
  "nome": "Joyce Hosogui",
  "email": "jhosogui@gmail.com",
  "telefone": "11993872244",
  "perfil": "Usuário",
  "senha": "senha123"
}
```

Essa rota nao permite criar `Administrador` nem `Professor`.

### 2. Validar cadastro

```http
POST /usuarios/validar-cadastro
```

Payload:

```json
{
  "email": "mateuzao88@gmail.com",
  "codigo": "123456"
}
```

### 3. Fazer login

```http
POST /usuarios/login
```

Payload:

```json
{
  "email": "mateuzao88@gmail.com",
  "senha": "**********"
}
```

Resposta:

```json
{
  "access_token": "token-gerado-pela-api",
  "token_type": "bearer",
  "usuario": {
    "id": "id-do-usuario",
    "nome": "Mateus TI",
    "email": "mateuzao88@gmail.com",
    "telefone": "(11) 99387-2244",
    "perfil": "Administrador",
    "email_validado": true,
    "criado_em": "2026-06-11T04:18:20.854000",
    "atualizado_em": "2026-06-11T04:18:20.854000"
  }
}
```

### 4. Esqueceu a senha

Solicite um codigo temporario:

```http
POST /usuarios/esqueci-senha
```

Payload:

```json
{
  "email": "mateuzao88@gmail.com"
}
```

Depois confirme o codigo e envie a nova senha:

```http
POST /usuarios/redefinir-senha
```

Payload:

```json
{
  "email": "mateuzao88@gmail.com",
  "codigo": "123456",
  "nova_senha": "novaSenha123"
}
```

### 5. Usar o token nas rotas protegidas

Envie o token recebido no login:

```http
Authorization: Bearer token-gerado-pela-api
```

Enquanto o frontend estiver em transicao, a API ainda aceita:

```http
X-User-Email: usuario@email.com
```

## Endpoints principais

### Status

| Metodo | Rota | Descricao |
| --- | --- | --- |
| GET | `/` | Informacoes basicas da API |
| GET | `/health` | Verifica comunicacao com MongoDB |

### Usuarios

| Metodo | Rota | Descricao |
| --- | --- | --- |
| POST | `/usuarios/bootstrap-admin` | Cria o primeiro administrador |
| POST | `/usuarios/cadastro` | Auto cadastro publico de usuario comum |
| POST | `/usuarios/login` | Autentica usuario |
| POST | `/usuarios/validar-cadastro` | Valida cadastro por codigo |
| POST | `/usuarios/reenviar-codigo-validacao` | Reenvia codigo de validacao |
| POST | `/usuarios/esqueci-senha` | Envia codigo para redefinir senha |
| POST | `/usuarios/redefinir-senha` | Altera senha usando codigo temporario |
| GET | `/usuarios` | Lista usuarios |
| GET | `/usuarios/{usuario_id}` | Busca usuario por ID |
| POST | `/usuarios` | Cria usuario |
| PUT | `/usuarios/{usuario_id}` | Atualiza usuario |
| DELETE | `/usuarios/{usuario_id}` | Remove usuario |

### Avisos

| Metodo | Rota | Descricao |
| --- | --- | --- |
| GET | `/avisos` | Lista avisos |
| GET | `/avisos/{aviso_id}` | Busca aviso por ID |
| POST | `/avisos` | Cria aviso |
| PUT | `/avisos/{aviso_id}` | Atualiza aviso |
| DELETE | `/avisos/{aviso_id}` | Remove aviso |

### Eventos

| Metodo | Rota | Descricao |
| --- | --- | --- |
| GET | `/eventos` | Lista eventos |
| GET | `/eventos/{evento_id}` | Busca evento por ID |
| POST | `/eventos` | Cria evento |
| PUT | `/eventos/{evento_id}` | Atualiza evento |
| DELETE | `/eventos/{evento_id}` | Remove evento |

### Galeria

| Metodo | Rota | Descricao |
| --- | --- | --- |
| GET | `/galeria` | Lista itens da galeria |
| GET | `/galeria/{item_id}` | Busca item por ID |
| POST | `/galeria` | Cria item da galeria |
| PUT | `/galeria/{item_id}` | Atualiza item da galeria |
| DELETE | `/galeria/{item_id}` | Remove item da galeria |

## Perfis de usuario

Perfis aceitos:

- `Administrador`
- `Professor`
- `Usuário`

Regras atuais:

- `Administrador` e `Professor` podem ler e escrever.
- `Usuário` pode apenas consultar dados com metodos `GET`.

Observacao: esse valor precisa ser enviado exatamente como `Usuário`. Caso o
frontend trabalhe sem acento internamente, converta antes de enviar para a API.

## Modelo de usuario

Payload de criacao:

```json
{
  "nome": "Mateus TI",
  "email": "mateuzao88@gmail.com",
  "telefone": "(11) 99387-2244",
  "perfil": "Administrador",
  "senha": "**********"
}
```

Documento salvo no MongoDB:

```json
{
  "nome": "Mateus TI",
  "email": "mateuzao88@gmail.com",
  "telefone": "(11) 99387-2244",
  "perfil": "Administrador",
  "senha_hash": "hash-da-senha",
  "email_validado": false,
  "codigo_validacao_hash": "hash-do-codigo",
  "codigo_validacao_expira_em": "data-de-expiracao",
  "criado_em": "data-de-criacao",
  "atualizado_em": "data-de-atualizacao"
}
```

A API nunca retorna `senha`, `senha_hash` ou campos internos do codigo de
validacao nas respostas publicas.

## Validacoes uteis

Verificar sintaxe dos arquivos principais:

```powershell
.\venv\Scripts\python.exe -m py_compile app\main.py app\core\config.py app\core\security.py app\core\email.py app\routers\usuarios.py app\models\schemas.py
```

Testar import da aplicacao:

```powershell
.\venv\Scripts\python.exe -c "from app.main import app; print(app.title); print(len(app.routes))"
```

Testar conexao com o banco:

```powershell
.\venv\Scripts\python.exe -m scripts.teste_banco
```

## Boas praticas aplicadas

- Nunca salve senha pura no banco.
- Use uma `AUTH_SECRET_KEY` forte em producao.
- Nao exponha `MONGO_URI` nem credenciais SMTP em repositorios publicos.
- Configure SMTP real antes de publicar o sistema para usuarios finais.
- Use HTTPS em producao para proteger token e senha em transito.
