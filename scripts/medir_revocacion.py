import json
import os
import time
import urllib.error
import urllib.request

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8000")
AUTH_URL = os.environ.get("AUTH_URL", "http://auth:8000")
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "sixseven67")
VENDEDOR_USER = os.environ.get("VENDEDOR_USER", "vendedor_test")
VENDEDOR_PASS = os.environ.get("VENDEDOR_PASS", "Vendedor123!")
SERVICIO_OBJETIVO = os.environ.get("SERVICIO_OBJETIVO", "ventas")
MAX_SEGUNDOS = float(os.environ.get("MAX_SEGUNDOS", "60"))
PAYLOAD = os.environ.get("VENTA_PAYLOAD", '{"cliente_id":1,"producto_id":1,"cantidad":1}').encode("utf-8")


def req_json(method, url, token="", api_key="", payload=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if api_key:
        headers["x-api-key"] = api_key
    data = json.dumps(payload).encode("utf-8") if isinstance(payload, (dict, list)) else payload
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8", "ignore")
            try:
                parsed = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                parsed = raw
            return resp.status, parsed
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", "ignore")
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = raw
        return err.code, parsed


def auth_base():
    for base in [AUTH_URL, f"{GATEWAY_URL}/api", GATEWAY_URL]:
        code, _ = req_json("GET", f"{base}/health")
        if code == 200:
            return base
    return AUTH_URL


def login(base, username, password):
    code, body = req_json("POST", f"{base}/auth/login", payload={"usuario": username, "contrasena": password})
    if code != 200 or not isinstance(body, dict):
        raise RuntimeError(f"Error en login de {username} ({base}/auth/login): HTTP {code} -> {body}")
    token = body.get("access_token") or body.get("token") or body.get("jwt")
    if not token:
        raise RuntimeError(f"No se encontro token en respuesta de login: {body}")
    return token


def asegurar_vendedor(base, ta):
    try:
        return login(base, VENDEDOR_USER, VENDEDOR_PASS)
    except RuntimeError:
        code, body = req_json(
            "POST",
            f"{base}/auth/usuarios",
            token=ta,
            payload={"usuario": VENDEDOR_USER, "contrasena": VENDEDOR_PASS, "roles": ["vendedor"]},
        )
        if code not in (200, 201, 409):
            raise RuntimeError(f"No se pudo crear usuario vendedor: HTTP {code} -> {body}")
        return login(base, VENDEDOR_USER, VENDEDOR_PASS)


def crear_servicio(base, ta, servicio):
    code, body = req_json("POST", f"{base}/auth/servicios", token=ta, payload={"servicio": servicio})
    if code not in (200, 201):
        raise RuntimeError(f"No se pudo crear clave para {servicio}: HTTP {code} -> {body}")
    return body


def revocar_servicio(base, ta, servicio):
    return req_json("DELETE", f"{base}/auth/servicios/{servicio}", token=ta)


def correr_intento(num, base):
    print(f"\n--- Intento {num} ---")
    ta = login(base, ADMIN_USER, ADMIN_PASS)
    tv = asegurar_vendedor(base, ta)
    svc_info = crear_servicio(base, ta, SERVICIO_OBJETIVO)
    api_key_svc = svc_info.get("api_key", "") if isinstance(svc_info, dict) else ""

    pre_code, pre_body = req_json("POST", f"{GATEWAY_URL}/api/ventas", token=tv, payload=PAYLOAD)
    print(f"Pre-revocacion -> HTTP {pre_code} {str(pre_body)[:80]}")

    inicio = time.time()
    rev_code, _ = revocar_servicio(base, ta, SERVICIO_OBJETIVO)
    print(f"Revocacion enviada (t=0.0s) -> DELETE /auth/servicios/{SERVICIO_OBJETIVO} HTTP {rev_code}")

    while True:
        time.sleep(5)
        code, body = req_json("POST", f"{GATEWAY_URL}/api/ventas", token=tv, payload=PAYLOAD)
        elapsed = time.time() - inicio
        val_code, _ = req_json("GET", f"{base}/auth/validar-clave", api_key=api_key_svc) if api_key_svc else (0, None)
        print(f"t={elapsed:.1f}s -> ventas HTTP {code} | validar-clave HTTP {val_code}")
        if code != 201:
            print(f"Primer fallo en intento {num}: {elapsed:.2f} s (HTTP {code})")
            return elapsed
        if elapsed >= MAX_SEGUNDOS:
            print(f"Sin fallo en ventas tras {elapsed:.2f} s (sigue HTTP 201; validar-clave HTTP {val_code})")
            return elapsed


def main():
    base = auth_base()
    print(f"Usando auth en: {base} | gateway en: {GATEWAY_URL}")
    tiempos = []
    for i in range(1, 4):
        tiempos.append(correr_intento(i, base))
    print("\nResumen (3 intentos):", [round(t, 2) for t in tiempos])
    print(f"Promedio: {sum(tiempos) / len(tiempos):.2f} s")


if __name__ == "__main__":
    main()
