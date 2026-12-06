"""Lab. 7: respaldo cifrado de las ventas en almacenamiento de objetos (cifrado de sobre).

1) Genera una llave de datos aleatoria y cifra el respaldo con AES-256-GCM.
2) Cifra la llave de datos con la llave maestra (CLAVE_MAESTRA, base64, 32 bytes).
3) Sube al bucket: datos cifrados + llave de datos cifrada (nunca la llave en claro).

Uso:
    TOKEN=<JWT de analista o admin> python scripts/respaldo_cifrado.py respaldar
    python scripts/respaldo_cifrado.py restaurar <clave-objeto>
"""

import base64
import hashlib
import json
import os
import sys
from datetime import datetime

import boto3  # SDK de AWS: habla el API S3 (sirve también para SeaweedFS)
import requests  # cliente HTTP para leer las ventas por el gateway
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# ---------------------------------------------------------------- Configuración
# La llave maestra (KEK) llega por variable de entorno, nunca escrita en el código
MAESTRA = AESGCM(base64.b64decode(os.environ["CLAVE_MAESTRA"]))
BUCKET = os.getenv("S3_BUCKET_RESPALDOS", "tiendaia-respaldos")

# endpoint_url permite usar un servidor S3 propio; si falta, se usa Amazon S3
s3 = boto3.client(
    "s3",
    endpoint_url=os.getenv("S3_ENDPOINT"),
    aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
    aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
    region_name=os.getenv("S3_REGION", "us-east-1"),
)


def respaldar():
    """Lee las ventas por el gateway, las cifra y sube el sobre al bucket."""
    gw = os.getenv("GATEWAY_URL", "https://localhost")  # se lee por el gateway (HTTPS)

    # timeout=30 s: la lista de ventas puede ser grande, pero no se espera para siempre
    resp = requests.get(
        f"{gw}/api/ventas",
        timeout=30,
        headers={"Authorization": f"Bearer {os.environ['TOKEN']}"},
    )
    resp.raise_for_status()  # token vencido o sin permiso: detenerse, no respaldar

    ventas = resp.json()
    claro = json.dumps(ventas).encode()  # texto en claro, como bytes
    llave_datos = AESGCM.generate_key(bit_length=256)  # llave nueva en cada respaldo

    # Nonce: 12 bytes aleatorios; nunca se repite con la misma llave en AES-GCM
    n1, n2 = os.urandom(12), os.urandom(12)

    # El nonce se guarda pegado al inicio del texto cifrado (no es secreto)
    sobre = {
        "llave_cifrada": base64.b64encode(
            n1 + MAESTRA.encrypt(n1, llave_datos, None)
        ).decode(),
        "datos": base64.b64encode(
            n2 + AESGCM(llave_datos).encrypt(n2, claro, None)
        ).decode(),
        # Huella del contenido original para verificar la integridad al restaurar
        "sha256_claro": hashlib.sha256(claro).hexdigest(),
    }

    clave = f"ventas/{datetime.now():%Y%m%d-%H%M%S}.json.enc"  # nombre del objeto
    s3.put_object(Bucket=BUCKET, Key=clave, Body=json.dumps(sobre).encode())
    print(f"respaldo {clave}: {len(ventas)} ventas, {len(claro)} bytes en claro")


def restaurar(clave):
    """Descarga un sobre del bucket, lo descifra y verifica su integridad."""
    sobre = json.loads(s3.get_object(Bucket=BUCKET, Key=clave)["Body"].read())

    # Primero se descifra la llave de datos con la maestra: [:12] es el nonce
    k = base64.b64decode(sobre["llave_cifrada"])
    llave_datos = MAESTRA.decrypt(k[:12], k[12:], None)

    # Luego, con la llave de datos, se descifran las ventas
    d = base64.b64decode(sobre["datos"])
    claro = AESGCM(llave_datos).decrypt(d[:12], d[12:], None)

    ok = hashlib.sha256(claro).hexdigest() == sobre["sha256_claro"]
    print(
        f"restauradas {len(json.loads(claro))} ventas; "
        f"integridad {'OK' if ok else 'FALLÓ'}"
    )


if __name__ == "__main__":
    respaldar() if sys.argv[1] == "respaldar" else restaurar(sys.argv[2])