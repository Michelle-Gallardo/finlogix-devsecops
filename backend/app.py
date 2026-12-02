"""LogixPay-API - Backend de FinLogix Austral SpA.

Ninguna credencial vive en este archivo: todas llegan como variables de
entorno que el servidor lee desde AWS Secrets Manager al arrancar.
"""
import datetime
import hmac
import os
from functools import wraps

import jwt
from flask import Flask, jsonify, request

app = Flask(__name__)

JWT_SECRET = os.environ.get("JWT_SECRET", "")
APP_USER = os.environ.get("APP_USER", "operador")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")
NODE_NAME = os.environ.get("NODE_NAME", "desconocido")

# Datos de ejemplo (simulan liquidaciones de transportistas)
LIQUIDACIONES = [
    {"id": "LQ-1001", "transportista": "Transportes Biobío Ltda.", "guia": "GD-55821", "monto_clp": 1250000, "estado": "PAGADA"},
    {"id": "LQ-1002", "transportista": "Fletes Araucanía SpA", "guia": "GD-55822", "monto_clp": 890000, "estado": "PENDIENTE"},
    {"id": "LQ-1003", "transportista": "Carga Sur Express", "guia": "GD-55830", "monto_clp": 2140000, "estado": "AUTORIZADA"},
]


def requiere_token(func):
    @wraps(func)
    def envoltura(*args, **kwargs):
        cabecera = request.headers.get("Authorization", "")
        if not cabecera.startswith("Bearer "):
            return jsonify(error="Token requerido"), 401
        try:
            jwt.decode(cabecera.split(" ", 1)[1], JWT_SECRET, algorithms=["HS256"])
        except jwt.PyJWTError:
            return jsonify(error="Token inválido o expirado"), 401
        return func(*args, **kwargs)
    return envoltura


@app.get("/health")
def health():
    return jsonify(status="ok", servicio="LogixPay-API", nodo=NODE_NAME)


@app.post("/api/v1/auth/login")
def login():
    if not JWT_SECRET or not APP_PASSWORD:
        return jsonify(error="Servicio sin secretos configurados"), 503
    datos = request.get_json(silent=True) or {}
    usuario_ok = hmac.compare_digest(str(datos.get("username", "")), APP_USER)
    clave_ok = hmac.compare_digest(str(datos.get("password", "")), APP_PASSWORD)
    if not (usuario_ok and clave_ok):
        return jsonify(error="Credenciales inválidas"), 401
    ahora = datetime.datetime.now(datetime.timezone.utc)
    token = jwt.encode(
        {"sub": APP_USER, "iat": ahora, "exp": ahora + datetime.timedelta(minutes=30)},
        JWT_SECRET,
        algorithm="HS256",
    )
    return jsonify(token=token, expira_en_min=30, nodo=NODE_NAME)


@app.get("/api/v1/liquidaciones")
@requiere_token
def liquidaciones():
    return jsonify(nodo=NODE_NAME, total=len(LIQUIDACIONES), liquidaciones=LIQUIDACIONES)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
