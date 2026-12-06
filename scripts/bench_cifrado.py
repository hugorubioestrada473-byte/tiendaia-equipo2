"""Laboratorio 7: rendimiento e integridad de técnicas de cifrado.

Compara la velocidad (MB/s) de AES-256-GCM, Fernet y SHA-256 con datos de
1, 10 y 100 MB, y muestra cuánto crece el tamaño con Fernet. Al final altera
un bit del texto cifrado para comprobar que AES-GCM detecta la modificación.

Uso: python scripts/bench_cifrado.py
"""

import hashlib
import os
import time

from cryptography.exceptions import InvalidTag
from cryptography.fernet import Fernet  # AES-128-CBC + HMAC, en base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def medir(f, reps=5):
    """Ejecuta f() reps veces; devuelve (segundos promedio, último resultado)."""
    t = time.perf_counter()
    for _ in range(reps):
        r = f()
    return (time.perf_counter() - t) / reps, r


# ---------------------------------------------------------------- Rendimiento
print(
    f"{'MB':>4} | {'AES-GCM cif':>12} {'AES-GCM des':>12} | "
    f"{'Fernet':>8} {'tamaño':>7} | {'SHA-256':>8}"
)

for mb in (1, 10, 100):
    datos = os.urandom(mb * 1024 * 1024)
    aes = AESGCM(AESGCM.generate_key(bit_length=256))
    nonce = os.urandom(12)  # repetido aquí SOLO para medir

    # lambda: función sin nombre que medir() puede llamar varias veces
    t_c, cif = medir(lambda: aes.encrypt(nonce, datos, None))
    t_d, _ = medir(lambda: aes.decrypt(nonce, cif, None))

    fer = Fernet(Fernet.generate_key())
    t_f, tok = medir(lambda: fer.encrypt(datos))

    t_h, _ = medir(lambda: hashlib.sha256(datos).digest())  # hash: no se puede revertir

    # tamaño: cuánto crece el token Fernet respecto al original (base64 = +33 % aprox.)
    print(
        f"{mb:>4} | {mb / t_c:>8.0f} MB/s {mb / t_d:>7.0f} MB/s | "
        f"{mb / t_f:>4.0f} MB/s "
        f"{len(tok) / len(datos) - 1:>+6.0%} | {mb / t_h:>4.0f} MB/s"
    )

# ---------------------------------------------------------------- Integridad
# Alterar un solo bit del texto cifrado: la etiqueta de autenticación de GCM
# ya no coincide y decrypt() lanza InvalidTag en lugar de devolver datos falsos
aes = AESGCM(AESGCM.generate_key(bit_length=256))
nonce = os.urandom(12)
cif = bytearray(aes.encrypt(nonce, b"correo=ana@ejemplo.com", None))
cif[5] ^= 0x01  # XOR con 1: invierte el bit menos significativo

try:
    aes.decrypt(nonce, bytes(cif), None)
    print("ERROR: la alteración no se detectó")
except InvalidTag:
    print("Integridad: alteración de 1 bit detectada (InvalidTag)")