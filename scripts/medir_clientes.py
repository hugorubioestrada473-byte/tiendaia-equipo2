"""Prueba 2 del Lab. 7: tiempo de N peticiones POST /api/clientes por el gateway.
Uso: python scripts/medir_clientes.py ETIQUETA [N]
Requiere las variables TOKEN (JWT de admin o vendedor) y REQUESTS_CA_BUNDLE=root.crt.
Opcionales: GATEWAY_URL (por omisión https://localhost) y PAUSA_S (pausa en segundos).
"""
import os
import statistics
import sys
import time
import uuid
import requests  # cliente HTTP

GW = os.getenv("GATEWAY_URL", "https://localhost")
ETIQUETA = sys.argv[1]  # p. ej. lab6 (sin cifrado) o lab7 (con cifrado)
N = int(sys.argv[2]) if len(sys.argv) > 2 else 100
# Pausa entre peticiones, FUERA de la medición: el perímetro Nginx (Lab. 5) acepta
# 10 peticiones por segundo; más rápido, Nginx las retrasaría o respondería 429.
PAUSA = float(os.getenv("PAUSA_S", "0.15"))

sesion = requests.Session()  # reutiliza la conexión TLS entre peticiones
sesion.headers.update({"Authorization": f"Bearer {os.environ['TOKEN']}"})

tiempos = []
for i in range(N):
    # correo distinto en cada petición: uno repetido respondería 409
    correo = f"{ETIQUETA}-{uuid.uuid4().hex[:10]}@ejemplo.com"
    t = time.perf_counter()
    r = sesion.post(
        f"{GW}/api/clientes",
        timeout=10,
        json={"nombre": f"Medición {i}", "correo": correo},
    )
    tiempos.append((time.perf_counter() - t) * 1000)  # milisegundos
    if r.status_code != 201:
        sys.exit(f"Error {r.status_code}: {r.text}")
    time.sleep(PAUSA)  # respeta el límite del perímetro

tiempos.sort()
p95 = tiempos[int(0.95 * N) - 1]  # el 95 % de las peticiones tardó esto o menos
print(f"{ETIQUETA}: N={N} media={statistics.mean(tiempos):.1f} ms p95={p95:.1f} ms")