# Sistema de Votaciones

API RESTful para gestionar **votantes, candidatos, votos y estadísticas**. Cada votante emite un único voto y una persona no puede ser votante y candidato a la vez. Los endpoints están protegidos con JWT y documentados con Swagger.

| Pieza | Tecnología |
|---|---|
| Lenguaje y framework | Python 3.12, FastAPI (validación con Pydantic v2) |
| Base de datos | PostgreSQL 16 |
| ORM y migraciones | SQLAlchemy 2.0 (síncrono) y Alembic |
| Autenticación | JWT (PyJWT) con contraseñas en bcrypt |
| Pruebas | pytest contra PostgreSQL real (no SQLite) |
| Entorno y calidad | Docker Compose (`api` + `db`) y ruff |

## Contenido

1. [Cómo correrlo](#cómo-correrlo)
2. [Cómo correr las pruebas](#cómo-correr-las-pruebas)
3. [Autenticación](#autenticación)
4. [Endpoints](#endpoints)
5. [Ejemplos con curl](#ejemplos-con-curl)
6. [Capturas de las estadísticas](#capturas-de-las-estadísticas)
7. [Decisiones de diseño](#decisiones-de-diseño)
8. [Estructura del proyecto](#estructura-del-proyecto)
9. [Variables de entorno](#variables-de-entorno)
10. [Limitaciones y mejoras futuras](#limitaciones-y-mejoras-futuras)

## Cómo correrlo

### Con Docker (recomendado)

Requisito: Docker con Docker Compose.

```bash
cp .env.example .env
# Edita .env y cambia JWT_SECRET_KEY por un valor propio. Para generarlo:
#   openssl rand -hex 32
docker compose up --build
```

Esto levanta PostgreSQL, aplica las migraciones (`alembic upgrade head`), crea el usuario administrador definido en `.env` y arranca la API.

- Swagger (documentación interactiva): <http://localhost:8000/docs>
- Comprobación de salud: `curl http://localhost:8000/health` devuelve `{"status":"ok"}`

El usuario inicial sale de `ADMIN_USERNAME` y `ADMIN_PASSWORD` del `.env` (por defecto `admin` / `admin1234`, valores de ejemplo: cámbialos fuera de tu máquina).

Para cargar **datos de ejemplo** (3 candidatos, 15 votantes y 10 votos), con la API levantada:

```bash
./scripts/seed.sh
```

El script pide el token del administrador, crea los datos y muestra las estadísticas. Se puede ejecutar varias veces sin duplicar nada. Necesita `bash` y `curl` (en Windows, Git Bash o WSL).

Para parar todo: `docker compose down`. Para borrar también los datos: `docker compose down -v`.

### Sin Docker

Requisitos: Python 3.12 y un PostgreSQL 16 local.

```bash
# 1) Base de datos (en psql)
#    CREATE USER votes WITH PASSWORD 'votes';
#    CREATE DATABASE votes OWNER votes;
#    CREATE DATABASE votes_test OWNER votes;

# 2) Entorno virtual y dependencias
python -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate
pip install ".[dev]"

# 3) Configuración: copia .env.example a .env y cambia el host "db" por "localhost"
#    en DATABASE_URL y TEST_DATABASE_URL, y cambia JWT_SECRET_KEY.
cp .env.example .env

# 4) Migraciones y servidor
alembic upgrade head
uvicorn app.main:app --reload
```

## Cómo correr las pruebas

Las pruebas usan una base PostgreSQL real (`votes_test`), que crea el contenedor de la base de datos la primera vez que se inicia. Con Docker:

```bash
docker compose run --rm --build api pytest -q
```

(`--build` reconstruye la imagen para que incluya tus últimos cambios de código.) Sin Docker: `pytest -q` con el entorno virtual activo.

Otras comprobaciones:

```bash
docker compose run --rm api ruff check .          # lint
docker compose run --rm api ruff format --check . # formato
docker compose run --rm api pip-audit             # vulnerabilidades conocidas en dependencias
```

Si la base `votes_test` no existe (por ejemplo, si el volumen de PostgreSQL se creó antes de que existiera el script de inicio), créala con:

```bash
docker compose exec db psql -U votes -c "CREATE DATABASE votes_test"
```

## Autenticación

Todos los endpoints de `/voters`, `/candidates` y `/votes` exigen `Authorization: Bearer <token>`. Son públicos solo `/auth/*`, `/health` y `/docs`. Sin token, con un token inválido o expirado, la API responde **401** con la cabecera `WWW-Authenticate: Bearer`.

```bash
# 1) Registrar un usuario (o usar el admin de .env)
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "operador", "password": "clave-segura-1"}'

# 2) Pedir el token (formulario, no JSON)
TOKEN=$(curl -s -X POST http://localhost:8000/auth/token \
  -d "username=admin&password=admin1234" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

#    Si no tienes Python, esta variante equivale a la anterior:
TOKEN=$(curl -s -X POST http://localhost:8000/auth/token \
  -d "username=admin&password=admin1234" | sed -n 's/.*"access_token":"\([^"]*\)".*/\1/p')

# 3) Usarlo
curl http://localhost:8000/votes/statistics -H "Authorization: Bearer $TOKEN"
```

En Swagger (<http://localhost:8000/docs>): botón **Authorize**, escribe usuario y contraseña (deja `client_id` y `client_secret` vacíos) y llama a cualquier endpoint protegido.

Reglas de las credenciales: `username` de 3 a 50 caracteres; `password` de 8 a 72 bytes. El token dura 60 minutos por defecto (`ACCESS_TOKEN_EXPIRE_MINUTES`).

## Endpoints

| Método | Ruta | Respuesta | Descripción |
|---|---|---|---|
| POST | `/auth/register` | 201 `UserRead` | Registra un usuario (público) |
| POST | `/auth/token` | 200 `{"access_token", "token_type"}` | Login con formulario (público) |
| GET | `/health` | 200 `{"status": "ok"}` | Estado de la API (público) |
| POST | `/voters` | 201 `VoterRead` | Registra un votante |
| GET | `/voters` | 200 `Page[VoterRead]` | Lista paginada con filtros |
| GET | `/voters/{id}` | 200 `VoterRead` | Obtiene un votante |
| DELETE | `/voters/{id}` | 204 | Elimina un votante (409 si ya votó) |
| POST | `/candidates` | 201 `CandidateRead` | Registra un candidato |
| GET | `/candidates` | 200 `Page[CandidateRead]` | Lista paginada con filtros |
| GET | `/candidates/{id}` | 200 `CandidateRead` | Obtiene un candidato |
| DELETE | `/candidates/{id}` | 204 | Elimina un candidato (409 si tiene votos) |
| POST | `/votes` | 201 `VoteRead` | Emite un voto |
| GET | `/votes` | 200 `list[VoteRead]` | Lista los votos |
| GET | `/votes/statistics` | 200 `Statistics` | Totales y resultado por candidato |

### Paginación y filtros

`GET /voters` y `GET /candidates` devuelven `{"items": [...], "total": 42, "page": 1, "size": 20, "pages": 3}`, ordenado por `id`. `total` respeta los filtros activos.

| Parámetro | Aplica a | Descripción |
|---|---|---|
| `page` | ambos | Página, desde 1 (por defecto 1) |
| `size` | ambos | Elementos por página, de 1 a 100 (por defecto 20) |
| `name` | ambos | El nombre contiene el texto, sin distinguir mayúsculas |
| `email` | `/voters` | Email exacto (se normaliza a minúsculas) |
| `has_voted` | `/voters` | `true` o `false` |
| `party` | `/candidates` | El partido contiene el texto, sin distinguir mayúsculas |

### Códigos de error

El formato es siempre `{"detail": "mensaje"}` (en 422, `detail` es la lista de errores de validación).

| Código | Cuándo |
|---|---|
| 401 | Sin token, token inválido o expirado; usuario o contraseña incorrectos en `/auth/token` |
| 404 | El votante, candidato o `candidate_id` no existe |
| 409 | Email repetido; un votante intenta registrarse como candidato o al revés; el votante ya votó; eliminar un votante que votó o un candidato con votos; `username` repetido |
| 422 | Cuerpo inválido (email mal formado, nombre vacío, tipos incorrectos, parámetros de paginación fuera de rango) |
| 500 | Error inesperado: mensaje genérico, sin detalles internos |

## Ejemplos con curl

Todos suponen que ya tienes `TOKEN` (ver [Autenticación](#autenticación)). Las respuestas son las reales de la API con los datos de `scripts/seed.sh`, salvo la de `POST /votes` (201), que tiene el formato real pero valores de ejemplo; tus `id` y fechas serán otros.

> **Nota para Windows:** en Git Bash, los caracteres con tilde dentro de `curl -d '...'` pueden llegar corruptos y la API responde 400. Usa nombres sin tildes en la consola, o guarda el JSON en un archivo (UTF-8) y envíalo con `-d @archivo.json`.

**Registrar un votante** (201):

```bash
curl -X POST http://localhost:8000/voters \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "Pedro Gomez", "email": "pedro@example.com"}'
```
```json
{"id": 17, "name": "Pedro Gomez", "email": "pedro@example.com", "has_voted": false}
```

**Listar votantes** con paginación y filtros (200):

```bash
curl "http://localhost:8000/voters?has_voted=false&size=2&page=1" -H "Authorization: Bearer $TOKEN"
```
```json
{"items": [{"id": 12, "name": "Votante 11", "email": "votante11@example.com", "has_voted": false},
           {"id": 13, "name": "Votante 12", "email": "votante12@example.com", "has_voted": false}],
 "total": 5, "page": 1, "size": 2, "pages": 3}
```

**Obtener y eliminar un votante** (200 y 204; 404 si no existe):

```bash
curl http://localhost:8000/voters/17 -H "Authorization: Bearer $TOKEN"
curl -X DELETE http://localhost:8000/voters/17 -H "Authorization: Bearer $TOKEN"        # 204, sin cuerpo
curl http://localhost:8000/voters/999 -H "Authorization: Bearer $TOKEN"                  # 404
```
```json
{"detail": "Voter 999 not found"}
```

**Registrar un candidato** (201). `party` y `email` son opcionales:

```bash
curl -X POST http://localhost:8000/candidates \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "Carla Diaz", "party": "Rojo"}'
```
```json
{"id": 5, "name": "Carla Diaz", "party": "Rojo", "email": null, "votes": 0}
```

**Listar candidatos** filtrando por partido (200):

```bash
curl "http://localhost:8000/candidates?party=verde" -H "Authorization: Bearer $TOKEN"
```
```json
{"items": [{"id": 1, "name": "Ana Torres", "party": "Verde",
            "email": "ana.torres@candidatos.example.com", "votes": 5}],
 "total": 1, "page": 1, "size": 20, "pages": 1}
```

**Un votante no puede ser candidato** (409):

```bash
curl -X POST http://localhost:8000/candidates \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "Pedro", "email": "pedro@example.com"}'   # ese email ya es de un votante
```
```json
{"detail": "Un votante no puede registrarse como candidato"}
```

**Emitir un voto** (201):

```bash
curl -X POST http://localhost:8000/votes \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"voter_id": 12, "candidate_id": 1}'
```
```json
{"id": 11, "voter_id": 12, "candidate_id": 1, "created_at": "2026-12-15T03:20:11.482913Z"}
```

**Caso de error: doble voto** (409). Los contadores no cambian:

```bash
curl -X POST http://localhost:8000/votes \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"voter_id": 2, "candidate_id": 2}'   # el votante 2 ya votó
```
```json
{"detail": "Voter 2 has already voted"}
```

**Otros errores de votos:** `candidate_id` inexistente responde `404 {"detail": "candidate_id inválido"}` y un `voter_id` inexistente responde `404 {"detail": "Voter 99 not found"}`.

**Eliminación protegida** (409). Borrar un votante que ya votó dejaría las estadísticas inconsistentes:

```bash
curl -X DELETE http://localhost:8000/voters/2 -H "Authorization: Bearer $TOKEN"
```
```json
{"detail": "Voter 2 has already voted and cannot be deleted"}
```

**Listar los votos** (200):

```bash
curl http://localhost:8000/votes -H "Authorization: Bearer $TOKEN"
```
```json
[{"id": 1, "voter_id": 2, "candidate_id": 1, "created_at": "2026-12-15T03:17:47.619028Z"}]
```

**Estadísticas** (200):

```bash
curl http://localhost:8000/votes/statistics -H "Authorization: Bearer $TOKEN"
```
```json
{
  "total_votes": 10,
  "total_voters": 15,
  "voters_who_voted": 10,
  "candidates": [
    {"candidate_id": 1, "name": "Ana Torres", "party": "Verde", "votes": 5, "percentage": 50.0},
    {"candidate_id": 2, "name": "Luis Mora", "party": "Azul", "votes": 3, "percentage": 30.0},
    {"candidate_id": 3, "name": "Marta Rey", "party": "Naranja", "votes": 2, "percentage": 20.0}
  ]
}
```

Los candidatos salen ordenados por votos (de mayor a menor) y luego por nombre. Un candidato sin votos aparece con `0` y `0.0`. Sin ningún voto, todos los porcentajes son `0.0`.

**Sin token** (401):

```bash
curl -i http://localhost:8000/votes/statistics
```
```
HTTP/1.1 401 Unauthorized
www-authenticate: Bearer

{"detail": "No autenticado"}
```

## Capturas de las estadísticas

![Estadísticas de la votación](docs/screenshots/statistics.png)

**Pendiente:** esta captura no se puede generar desde el agente de desarrollo y la tomará el autor. Para hacerla: `docker compose up --build`, `./scripts/seed.sh`, abrir <http://localhost:8000/docs>, **Authorize**, ejecutar `GET /votes/statistics` y guardar la imagen como `docs/screenshots/statistics.png`.

## Decisiones de diseño

- **Autenticación JWT.** Protege `/voters`, `/candidates` y `/votes` con una dependencia aplicada al registrar los routers, así que un endpoint nuevo en esos routers nace protegido. Las contraseñas se guardan con bcrypt (12 rondas, `BCRYPT_ROUNDS`). Si el usuario no existe, el login compara contra un hash falso para que el tiempo de respuesta no revele qué usuarios existen, y el mensaje de error es el mismo para usuario y contraseña incorrectos. El token se valida fijando el algoritmo (nunca el que declara el token) y exigiendo `exp` y `sub`. Los errores 422 no devuelven el valor enviado, para no repetir contraseñas en las respuestas.
- **`email` opcional en `Candidate`.** Es un campo añadido al modelo base. Existe para cumplir "un votante no puede ser candidato y viceversa" con un identificador fiable: la comparación se hace por email normalizado (sin espacios y en minúsculas). Es opcional porque no todo candidato tiene correo, y es único cuando existe. La regla está aislada en `app/services/identity.py`: si se quitara el campo, solo habría que cambiar ese archivo para comparar por nombre.
- **El voto es una sola transacción.** Se bloquea la fila del votante (`SELECT ... FOR UPDATE`), se comprueba que no haya votado y que el candidato exista, se inserta el voto, se marca `has_voted` y se suma 1 al candidato con un `UPDATE ... SET votes = votes + 1` atómico (no leer-sumar-escribir en Python). Si algo falla, todo se deshace. Peticiones simultáneas del mismo votante quedan serializadas por el bloqueo: solo una gana y las demás reciben 409. Una prueba lanza 5 a la vez.
- **`UNIQUE(voter_id)` en `votes`.** Es la garantía final contra el doble voto, incluso si la validación del código fallara.
- **409 al borrar con votos.** Eliminar un votante que votó o un candidato con votos dejaría las estadísticas inconsistentes, así que se rechaza. La clave foránea de `votes` sirve de respaldo si el voto llega justo durante el borrado.
- **Estadísticas calculadas desde `votes`.** `GET /votes/statistics` cuenta con `GROUP BY` y `LEFT JOIN` sobre la tabla `votes`, no desde los contadores desnormalizados (`has_voted`, `Candidate.votes`). Estos últimos se actualizan en la misma transacción que el voto y una prueba verifica que coinciden con la tabla.
- **Arquitectura por capas.** `routers` (solo HTTP) llaman a `services` (reglas de negocio y transacciones), que usan `repositories` (consultas SQLAlchemy, sin `commit`). Los servicios lanzan excepciones de dominio (`NotFoundError`, `ConflictError`, `UnauthorizedError`) y un único módulo las traduce a HTTP, así que ningún servicio conoce `HTTPException`.
- **Formato de error uniforme.** Todos los errores son `{"detail": ...}`. Un error inesperado devuelve un 500 genérico sin detalles internos.
- **Contenedor sin privilegios.** La API corre como usuario no root y la imagen actualiza `pip` por vulnerabilidades conocidas de la versión base.

## Estructura del proyecto

```
app/
  main.py            crea la app, registra routers, protege rutas y maneja el arranque
  core/              configuración, base de datos, excepciones y seguridad (bcrypt + JWT)
  models/            modelos SQLAlchemy: Voter, Candidate, Vote, User
  schemas/           esquemas Pydantic: *Create, *Read, Page[T], Statistics
  repositories/      acceso a datos, sin reglas de negocio
  services/          reglas de negocio y transacciones
  routers/           endpoints HTTP: auth, voters, candidates, votes
alembic/             migraciones
tests/               pruebas con pytest contra PostgreSQL real
scripts/seed.sh      datos de ejemplo
docs/screenshots/    capturas para este README
```

## Variables de entorno

| Variable | Descripción | Por defecto |
|---|---|---|
| `DATABASE_URL` | Conexión a PostgreSQL | (ver `.env.example`) |
| `TEST_DATABASE_URL` | Base usada por las pruebas | (ver `.env.example`) |
| `JWT_SECRET_KEY` | Clave para firmar tokens. **Obligatoria**: sin ella la API no arranca. Avisa en el log si es el valor de ejemplo o mide menos de 32 caracteres | sin valor |
| `JWT_ALGORITHM` | Algoritmo de firma | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Duración del token | `60` |
| `AUTH_ENABLED` | Si es `false`, los endpoints no exigen token. **Solo para depurar** | `true` |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Si existen y el usuario no, se crea al arrancar | sin valor |
| `BCRYPT_ROUNDS` | Costo del hash de contraseñas (las pruebas lo bajan a 4) | `12` |

`.env` está en `.gitignore`: nunca se sube. Solo `.env.example`, que contiene valores de ejemplo, forma parte del repositorio.

## Limitaciones y mejoras futuras

**Limitaciones conocidas, de más a menos importante:**

1. **El registro es abierto.** `POST /auth/register` es público, como pide el enunciado: cualquiera puede crear un usuario y obtener un token, así que el JWT protege menos de lo que parece. Es la limitación más importante. Para un uso real habría que restringir el registro a un administrador (roles) o quitar el endpoint y crear los usuarios por otra vía.
2. **`GET /votes` rompe el secreto del voto.** Devuelve `voter_id` y `candidate_id` de cada voto, así que cualquier usuario autenticado puede saber quién votó por quién. El contrato del endpoint viene del enunciado. Una versión real debería omitir `voter_id` o restringir el endpoint.
3. **Los emails de los votantes son visibles** para cualquier usuario autenticado en `GET /voters`.
4. **Un candidato sin email no se puede cruzar** con los votantes: se permite crearlo, pero la regla "votante ≠ candidato" no puede comprobarse para él. La comparación es por email normalizado, así que dos alias del mismo buzón (por ejemplo `ana+1@...`) cuentan como personas distintas.
5. **Sin roles ni refresh tokens.** Un token es válido hasta que expira y no se puede revocar antes.
6. **Sin límite de intentos** en `/auth/token`: se pueden probar contraseñas sin freno.
7. **HTTP sin cifrado.** La API sirve HTTP plano; en producción debe ir detrás de un proxy con HTTPS.
8. **Un secreto JWT débil solo avisa.** Se decidió así para que un clon levante con `docker compose up`; en producción debe ser un valor largo y aleatorio. Lo mismo vale para la contraseña del administrador de ejemplo.
9. **No se puede editar ni anular nada.** No hay `PUT`/`PATCH` de votantes y candidatos, ni forma de anular un voto. Los datos que ya participaron en una votación no se pueden borrar.
10. **Pruebas con `create_all`.** Las pruebas crean las tablas desde los modelos, no desde las migraciones, así que una diferencia entre ambos no la detectaría la suite.
11. **Imagen con dependencias de desarrollo.** La imagen incluye pytest y ruff para poder correr las pruebas dentro del contenedor, y las dependencias usan rangos compatibles (`~=`), sin archivo de bloqueo.

**Mejoras futuras:** roles (administrador y operador), límite de intentos de login, refresh tokens, anular votos de forma auditada, un archivo de bloqueo de dependencias, comparar migraciones con los modelos en CI y ejecutar `pip-audit` en integración continua.
