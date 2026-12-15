#!/usr/bin/env bash
# Carga datos de ejemplo en la API: 3 candidatos, 15 votantes y 10 votos.
# Sirve para probar a mano y para tomar las capturas de /votes/statistics.
#
# Uso (con la API levantada):
#   ./scripts/seed.sh
#
# Variables opcionales:
#   BASE_URL         URL de la API (por defecto http://localhost:8000)
#   ADMIN_USERNAME   usuario con el que pedir el token (por defecto, el de .env)
#   ADMIN_PASSWORD   contraseña de ese usuario (por defecto, la de .env)
#
# Se puede ejecutar varias veces: lo que ya existe se reutiliza y no se duplica.

set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"

# Lee una variable de .env sin ejecutar el archivo.
leer_env() {
  [ -f .env ] || return 0
  grep -E "^$1=" .env | head -1 | cut -d= -f2- | tr -d '\r' || true
}

ADMIN_USERNAME="${ADMIN_USERNAME:-$(leer_env ADMIN_USERNAME)}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-$(leer_env ADMIN_PASSWORD)}"
if [ -z "$ADMIN_USERNAME" ] || [ -z "$ADMIN_PASSWORD" ]; then
  echo "Falta ADMIN_USERNAME/ADMIN_PASSWORD: defínelos en .env o como variables de entorno." >&2
  exit 1
fi

# Extrae el primer número que sigue a la clave "id" en un JSON compacto.
primer_id() {
  sed -n 's/.*"id":\([0-9][0-9]*\).*/\1/p' | head -1
}

# Muestra un JSON con sangría si hay un Python que funcione; si no, tal cual.
# (En Windows, `python3` puede ser un alias de la Microsoft Store que no ejecuta nada.)
formatear_json() {
  local py
  for py in python3 python; do
    if "$py" -c 'import json' > /dev/null 2>&1; then
      printf '%s' "$1" | "$py" -m json.tool
      return 0
    fi
  done
  printf '%s\n' "$1"
}

# --- Comprobaciones previas -----------------------------------------------------------------

if ! curl -fsS "$BASE_URL/health" > /dev/null 2>&1; then
  echo "No se puede conectar con $BASE_URL. ¿Está levantada la API? (docker compose up --build)" >&2
  exit 1
fi

echo "Pidiendo token para '$ADMIN_USERNAME'..."
respuesta=$(curl -sS -X POST "$BASE_URL/auth/token" \
  --data-urlencode "username=$ADMIN_USERNAME" \
  --data-urlencode "password=$ADMIN_PASSWORD")
TOKEN=$(printf '%s' "$respuesta" | sed -n 's/.*"access_token":"\([^"]*\)".*/\1/p')
if [ -z "$TOKEN" ]; then
  echo "No se obtuvo token: $respuesta" >&2
  echo "Revisa ADMIN_USERNAME y ADMIN_PASSWORD." >&2
  exit 1
fi

# Llama a la API con el token. Uso: api METODO RUTA [CUERPO_JSON]. Imprime "CUERPO\nCODIGO".
api() {
  local metodo="$1" ruta="$2" cuerpo="${3:-}"
  if [ -n "$cuerpo" ]; then
    curl -sS -w '\n%{http_code}' -X "$metodo" "$BASE_URL$ruta" \
      -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d "$cuerpo"
  else
    curl -sS -w '\n%{http_code}' -X "$metodo" "$BASE_URL$ruta" -H "Authorization: Bearer $TOKEN"
  fi
}

# --- Candidatos -----------------------------------------------------------------------------

# Crea el candidato (o reutiliza el existente) y deja su id en $ID_CANDIDATO.
crear_candidato() {
  local nombre="$1" partido="$2" email="$3" salida codigo cuerpo
  salida=$(api POST /candidates "{\"name\":\"$nombre\",\"party\":\"$partido\",\"email\":\"$email\"}")
  codigo="${salida##*$'\n'}"
  cuerpo="${salida%$'\n'*}"
  if [ "$codigo" = "201" ]; then
    ID_CANDIDATO=$(printf '%s' "$cuerpo" | primer_id)
    echo "  candidato creado: $nombre (id $ID_CANDIDATO)"
  elif [ "$codigo" = "409" ]; then
    local nombre_url="${nombre// /%20}"
    ID_CANDIDATO=$(api GET "/candidates?name=$nombre_url&size=100" | primer_id)
    echo "  candidato ya existía: $nombre (id $ID_CANDIDATO)"
  else
    echo "Error creando candidato $nombre (HTTP $codigo): $cuerpo" >&2
    exit 1
  fi
}

echo "Creando candidatos..."
crear_candidato "Ana Torres" "Verde" "ana.torres@candidatos.example.com"
ANA=$ID_CANDIDATO
crear_candidato "Luis Mora" "Azul" "luis.mora@candidatos.example.com"
LUIS=$ID_CANDIDATO
crear_candidato "Marta Rey" "Naranja" "marta.rey@candidatos.example.com"
MARTA=$ID_CANDIDATO

# --- Votantes y votos -----------------------------------------------------------------------

# Crea el votante (o reutiliza el existente) y deja su id en $ID_VOTANTE.
crear_votante() {
  local nombre="$1" email="$2" salida codigo cuerpo
  salida=$(api POST /voters "{\"name\":\"$nombre\",\"email\":\"$email\"}")
  codigo="${salida##*$'\n'}"
  cuerpo="${salida%$'\n'*}"
  if [ "$codigo" = "201" ]; then
    ID_VOTANTE=$(printf '%s' "$cuerpo" | primer_id)
  elif [ "$codigo" = "409" ]; then
    ID_VOTANTE=$(api GET "/voters?email=$email" | primer_id)
  else
    echo "Error creando votante $nombre (HTTP $codigo): $cuerpo" >&2
    exit 1
  fi
}

echo "Creando 15 votantes y emitiendo 10 votos (5 Ana, 3 Luis, 2 Marta)..."
votos_nuevos=0
for i in $(seq 1 15); do
  n=$(printf '%02d' "$i")
  crear_votante "Votante $n" "votante$n@example.com"

  # Los votantes 1 a 10 votan; del 11 al 15 quedan sin votar.
  if [ "$i" -le 5 ]; then candidato=$ANA
  elif [ "$i" -le 8 ]; then candidato=$LUIS
  elif [ "$i" -le 10 ]; then candidato=$MARTA
  else continue
  fi

  salida=$(api POST /votes "{\"voter_id\":$ID_VOTANTE,\"candidate_id\":$candidato}")
  codigo="${salida##*$'\n'}"
  case "$codigo" in
    201) votos_nuevos=$((votos_nuevos + 1)) ;;
    409) ;; # ya había votado en una ejecución anterior
    *) echo "Error emitiendo voto del votante $n (HTTP $codigo): ${salida%$'\n'*}" >&2; exit 1 ;;
  esac
done
echo "  votos nuevos: $votos_nuevos"

# --- Resultado ------------------------------------------------------------------------------

echo
echo "Estadísticas (GET /votes/statistics):"
estadisticas=$(api GET /votes/statistics)
formatear_json "${estadisticas%$'\n'*}"
