"""Parte F: vuelve a cifrar todos los correos con una llave de datos nueva.
Corre DENTRO del contenedor clientes (ahí existen DATABASE_URL y la red de MySQL).
Uso: CLAVE_ANTERIOR=<b64> CLAVE_NUEVA=<b64> python /tmp/rotar_clave_datos.py
"""
import base64
import os
import time
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import create_engine, text

vieja = AESGCM(base64.b64decode(os.environ["CLAVE_ANTERIOR"]))
nueva = AESGCM(base64.b64decode(os.environ["CLAVE_NUEVA"]))
CONTEXTO = b"tiendaia"  # el mismo valor por omisión de cripto.py

engine = create_engine(os.environ["DATABASE_URL"])

inicio = time.perf_counter()
with engine.begin() as c:
    # una transacción: o se rotan todos o ninguno
    filas = c.execute(text("SELECT id, correo_cif FROM clientes")).all()
    for fila_id, token in filas:
        # TODO 1: base64 -> bytes; los primeros 12 bytes son el nonce
        crudo = base64.b64decode(token)
        nonce_anterior = crudo[:12]
        cifrado_y_tag = crudo[12:]

        # TODO 2: descifrar con "vieja" y volver a cifrar con "nueva" y un nonce NUEVO
        correo_claro = vieja.decrypt(nonce_anterior, cifrado_y_tag, CONTEXTO)
        nonce_nuevo = os.urandom(12)
        nuevo_token = base64.b64encode(
            nonce_nuevo + nueva.encrypt(nonce_nuevo, correo_claro, CONTEXTO)
        ).decode()

        # TODO 3: UPDATE clientes SET correo_cif = :c WHERE id = :id
        c.execute(
            text("UPDATE clientes SET correo_cif = :c WHERE id = :id"),
            {"c": nuevo_token, "id": fila_id},
        )

print(f"{len(filas)} clientes recifrados en {time.perf_counter() - inicio:.1f} s")
