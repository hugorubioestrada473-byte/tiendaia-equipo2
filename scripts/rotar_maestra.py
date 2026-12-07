"""Rotación de CLAVE_MAESTRA en sobres de tiendaia-respaldos sin recifrar datos."""

import base64
import json
import os
import time
from pathlib import Path

import boto3
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

env_path = Path(".env")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)

BUCKET = os.getenv("S3_BUCKET_RESPALDOS", "tiendaia-respaldos")
s3 = boto3.client(
    "s3",
    endpoint_url=os.getenv("S3_ENDPOINT"),
    aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
    aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
    region_name=os.getenv("S3_REGION", "us-east-1"),
)


def _aesgcm_desde_env(nombre_var: str) -> AESGCM:
    raw = os.environ[nombre_var].strip()
    clave_bytes = base64.b64decode(raw)
    if len(clave_bytes) != 32:
        raise ValueError(f"{nombre_var} debe medir 32 bytes decodificados (tiene {len(clave_bytes)})")
    return AESGCM(clave_bytes)


def _listar_claves_objetos(bucket: str) -> list[str]:
    claves: list[str] = []
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            claves.append(item["Key"])
    return claves


def main() -> None:
    maestra_anterior = _aesgcm_desde_env("CLAVE_MAESTRA_ANTERIOR")
    maestra_nueva = _aesgcm_desde_env("CLAVE_MAESTRA")

    t0 = time.perf_counter()
    claves = _listar_claves_objetos(BUCKET)

    bytes_totales_respaldos = 0
    bytes_recifrados_llaves = 0
    rotados = 0

    for clave in claves:
        raw_obj = s3.get_object(Bucket=BUCKET, Key=clave)["Body"].read()
        bytes_totales_respaldos += len(raw_obj)

        sobre = json.loads(raw_obj)
        k_ant = base64.b64decode(sobre["llave_cifrada"])
        llave_datos = maestra_anterior.decrypt(k_ant[:12], k_ant[12:], None)

        nonce_nuevo = os.urandom(12)
        cifrado_nuevo = nonce_nuevo + maestra_nueva.encrypt(nonce_nuevo, llave_datos, None)
        sobre["llave_cifrada"] = base64.b64encode(cifrado_nuevo).decode()

        bytes_recifrados_llaves += len(llave_datos)

        s3.put_object(Bucket=BUCKET, Key=clave, Body=json.dumps(sobre).encode())
        rotados += 1

    dt = time.perf_counter() - t0
    pct = (bytes_recifrados_llaves / bytes_totales_respaldos * 100) if bytes_totales_respaldos else 0.0
    print(f"Objetos rotados: {rotados} en {dt:.3f} s")
    print(f"Bytes de llaves recifrados: {bytes_recifrados_llaves} B")
    print(f"Tamaño total de respaldos (objetos): {bytes_totales_respaldos} B ({pct:.4f}%)")


if __name__ == "__main__":
    main()
