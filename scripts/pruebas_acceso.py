import os
"""Matriz de pruebas de acceso de TiendaIA (Laboratorio 6).
Uso (desde la raíz del repositorio, con el sistema levantado):
    python scripts/pruebas_acceso.py http://localhost:8081
Lee ADMIN_PASSWORD y JWT_SECRET del archivo .env.
"""
import base64
import json
import subprocess
import sys
import time

import jwt       # PyJWT: para fabricar un token expirado
import requests  # cliente HTTP

GW = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8081"
ENV = dict(l.strip().split("=", 1) for l in open(".env")
           if "=" in l and not l.startswith("#"))

CLAVES = {"admin": ENV["ADMIN_PASSWORD"],  # contraseñas de cada usuario
          "vendedor": "vende-2026-seguro", "analista": "anali-2026-seguro"}
resultados = []  # (prueba, esperado, obtenido)


def login(usuario):
    """Devuelve el JWT del usuario (falla si la contraseña es incorrecta)."""
    r = requests.post(f"{GW}/api/auth/login", timeout=10,
                      json={"usuario": usuario, "contrasena": CLAVES[usuario]})
    r.raise_for_status()
    return r.json()["access_token"]


def alterar(token):
    """Cambia los roles a ["admin"] en la carga útil SIN volver a firmar."""
    cab, carga, firma = token.split(".")
    datos = json.loads(base64.urlsafe_b64decode(carga + "=" * (-len(carga) % 4)))
    datos["roles"] = ["admin"]
    nueva = base64.urlsafe_b64encode(json.dumps(datos).encode()).decode()
    return f"{cab}.{nueva.rstrip('=')}.{firma}"


def probar(nombre, esperado, metodo, ruta, token=None, cuerpo=None):
    """Hace la petición por el gateway y anota el código obtenido."""
    cab = {"Authorization": f"Bearer {token}"} if token else {}
    r = requests.request(metodo, f"{GW}{ruta}", json=cuerpo, headers=cab, timeout=30)
    resultados.append((nombre, esperado, r.status_code))


def directo(nombre, esperado, clave=""):
    """Llama a Clientes DENTRO de la red de Docker, sin pasar por el gateway."""
    codigo = ("import requests; print(requests.get('http://clientes:8000/clientes',"
              f" headers={{'x-api-key': '{clave}'}}).status_code)")
    salida = subprocess.run(["docker", "compose", "exec", "-T", "ventas",
                             "python", "-c", codigo],
                            capture_output=True, text=True)
    resultados.append((nombre, esperado, int(salida.stdout.strip() or 0)))


# --- NUEVO (Parte F, Paso 4): pruebas de permisos de RabbitMQ ---
def rmq(nombre, esperado, servicio, accion, destino):
    """Prueba un permiso de RabbitMQ DENTRO del contenedor 'servicio'."""
    codigo_rmq = open("scripts/prueba_rmq.py", encoding="utf-8").read()
    if servicio == "worker":
        url = f"amqp://worker:{os.environ.get('RMQ_CLAVE_WORKER', '')}@rabbitmq:5672/%2F"
        cmd = [
            "docker", "run", "--rm", "-i", "--network", "tiendaia-equipo2_gestion",
            "-e", f"RABBITMQ_HOST={url}", "python:3.12-slim",
            "sh", "-c", f"pip install -q --root-user-action=ignore pika && python - {accion} {destino}"
        ]
        salida = subprocess.run(cmd, input=codigo_rmq, capture_output=True, encoding="utf-8")
    else:
        salida = subprocess.run(
            ["docker", "compose", "exec", "-T", servicio, "python", "-", accion, destino],
            input=codigo_rmq, capture_output=True, encoding="utf-8"
        )
    texto = salida.stdout.strip()
    if texto.startswith("RECHAZADO:"):
        obtenido = int(texto.split()[1])
    else:
        obtenido = 200 if texto == "PERMITIDO" else 0
    resultados.append((nombre, esperado, obtenido))

T = {u: login(u) for u in CLAVES}  # un token por rol
expirado = jwt.encode({"sub": "admin", "roles": ["admin"],
                       "exp": int(time.time()) - 60}, ENV["JWT_SECRET"], "HS256")

probar("login con contraseña incorrecta", 401, "POST", "/api/auth/login",
       cuerpo={"usuario": "admin", "contrasena": "incorrecta"})
probar("GET clientes sin token", 401, "GET", "/api/clientes")
probar("GET clientes con token alterado", 401, "GET", "/api/clientes",
       alterar(T["vendedor"]))
probar("GET clientes con token expirado", 401, "GET", "/api/clientes", expirado)
probar("GET productos sin token", 200, "GET", "/api/productos")
probar("vendedor: POST productos", 403, "POST", "/api/productos", T["vendedor"],
       {"nombre": "Prueba", "precio": 1.0})
probar("analista: GET ventas", 200, "GET", "/api/ventas", T["analista"])
directo("Clientes directo sin clave", 401)
directo("Clientes directo con clave falsa", 403, "tia_falsa")
# --- NUEVO (Parte F, Paso 4): tres rechazos y un control ---
rmq("worker no puede publicar en tienda.eventos", 403, "worker",
    "publicar", "tienda.eventos")
rmq("ventas no puede leer inferencias", 403, "ventas", "leer", "inferencias")
rmq("ia no puede leer notificaciones", 403, "ia", "leer", "notificaciones")
rmq("worker sí lee inferencias (control)", 200, "worker", "leer", "inferencias")
# TODO: agreguen aquí el resto de la matriz (vendedor POST clientes y ventas,
# analista POST ventas, train, DELETE, clave revocada y almacenamiento).

print(f"{'Prueba':45} {'Esperado':>8} {'Obtenido':>8}")
for nombre, esperado, obtenido in resultados:
    marca = "OK" if esperado == obtenido else "FALLA"
    print(f"{nombre:45} {esperado:>8} {obtenido:>8} {marca}")