"""Cifrado de datos personales a nivel de aplicación (Laboratorio 7, AES-256-GCM).

Lo usa el microservicio Clientes para guardar el correo cifrado en MySQL: aunque
alguien robe la base o un respaldo, solo verá texto ilegible. Necesita dos llaves:
CLAVE_DATOS  : 32 bytes en base64 para cifrar
CLAVE_INDICE : 32 bytes en base64 para el índice ciego (HMAC) que permite buscar
               sin descifrar
"""
import base64
import hashlib
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# ---------------------------------------------------------------- Llaves
def _clave(nombre: str) -> bytes:
    """Lee la llave <nombre> y la devuelve como bytes.

    Primero busca <nombre>_FILE (ruta a un archivo, como los Docker secrets en
    /run/secrets/...); si no existe, usa la variable de entorno <nombre>.
    """
    ruta = os.getenv(f"{nombre}_FILE")  # Docker secrets: /run/secrets/...
    valor = open(ruta).read().strip() if ruta else os.environ[nombre]
    return base64.b64decode(valor)


# Las llaves se cargan una sola vez al importar el módulo. Se usan llaves
# distintas para cifrar y para el índice: comprometer una no compromete la otra.
_aes = AESGCM(_clave("CLAVE_DATOS"))
_k_indice = _clave("CLAVE_INDICE")


class DatoAlterado(Exception):
    """Se lanza cuando un dato cifrado no pasa la verificación de integridad."""
    pass


# ---------------------------------------------------------------- Cifrado
def cifrar(texto: str, contexto: bytes = b"tiendaia") -> str:
    """Cifra un texto con AES-256-GCM y devuelve base64(nonce + cifrado + etiqueta).

    GCM cifra Y autentica: agrega una etiqueta de 16 bytes que delata cualquier
    modificación. "contexto" son datos asociados: no se cifran, pero deben ser
    iguales al descifrar.
    """
    # El nonce de 12 bytes debe ser único en cada cifrado: por eso el mismo
    # correo cifrado dos veces produce resultados distintos.
    nonce = os.urandom(12)
    return base64.b64encode(nonce + _aes.encrypt(nonce, texto.encode(),
                                                 contexto)).decode()


def descifrar(token: str, contexto: bytes = b"tiendaia") -> str:
    """Descifra lo producido por cifrar() y devuelve el texto original.

    Lanza DatoAlterado si el dato fue modificado, el contexto no coincide o la
    llave es incorrecta.
    """
    crudo = base64.b64decode(token)
    try:
        # Los primeros 12 bytes son el nonce; el resto, cifrado + etiqueta.
        return _aes.decrypt(crudo[:12], crudo[12:], contexto).decode()
    except InvalidTag:
        raise DatoAlterado("El dato cifrado fue modificado o la clave es incorrecta")


# ---------------------------------------------------------------- Índice ciego
def indice(texto: str) -> str:
    """Índice ciego: mismo texto -> mismo valor, pero no revela el texto.

    Se guarda un HMAC-SHA256 del correo normalizado: es determinista, así que
    sirve para buscar, y sin CLAVE_INDICE nadie puede calcularlo.
    """
    # strip() y lower(): " Ana@Mail.com" y "ana@mail.com" dan el mismo índice.
    return hmac.new(_k_indice, texto.strip().lower().encode(),
                    hashlib.sha256).hexdigest()