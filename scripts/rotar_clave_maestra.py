"""Parte F (Paso 3): rota CLAVE_MAESTRA en los sobres de respaldo de S3
sin re-cifrar todo el payload de ventas: solo re-cifra `llave_cifrada`.
Uso:
  CLAVE_MAESTRA_ANTERIOR=<b64> CLAVE_MAESTRA_NUEVA=<b64> python scripts/rotar_clave_maestra.py
"""
import base64
import json
import os
import time
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import boto3

maestra_ant = AESGCM(base64.b64decode(os.environ["CLAVE_MAESTRA_ANTERIOR"]))
maestra_nva = AESGCM(base64.b64decode(os.environ["CLAVE_MAESTRA_NUEVA"]))
BUCKET = os.getenv("S3_BUCKET_RESPALDOS", "tiendaia-respaldos")

s3 = boto3.client(
    "s3",
    endpoint_url=os.getenv("S3_ENDPOINT"),
    aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
    aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
    region_name=os.getenv("S3_REGION", "us-east-1"),
)

inicio = time.perf_counter()
resp = s3.list_objects_v2(Bucket=BUCKET, Prefix="ventas/")
objetos = [obj["Key"] for obj in resp.get("Contents", [])]

for clave in objetos:
    cuerpo = s3.get_object(Bucket=BUCKET, Key=clave)["Body"].read()
    sobre = json.loads(cuerpo)

    k = base64.b64decode(sobre["llave_cifrada"])
    llave_datos = maestra_ant.decrypt(k[:12], k[12:], None)

    nonce_nuevo = os.urandom(12)
    sobre["llave_cifrada"] = base64.b64encode(
        nonce_nuevo + maestra_nva.encrypt(nonce_nuevo, llave_datos, None)
    ).decode()

    s3.put_object(Bucket=BUCKET, Key=clave, Body=json.dumps(sobre).encode())

print(f"{len(objetos)} sobres rotados en {time.perf_counter() - inicio:.2f} s")
