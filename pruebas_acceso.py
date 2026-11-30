import json
import os
import subprocess
import urllib.error
import urllib.request

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8000")
AUTH_URL = os.environ.get("AUTH_URL", "http://localhost:8001")
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "sixseven67")
VENDEDOR_USER = os.environ.get("VENDEDOR_USER", "vendedor_test")
VENDEDOR_PASS = os.environ.get("VENDEDOR_PASS", "Vendedor123!")


def req_http(method, url, token="", payload=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=5) as resp:
            raw = resp.read().decode("utf-8", "ignore")
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", "ignore")
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = raw
        return err.code, parsed


def resolver_auth_base():
    for base in (AUTH_URL, f"{GATEWAY_URL}/api/auth", GATEWAY_URL):
        if base.endswith("/auth"):
            root = base[:-5]
        else:
            root = base
        code, _ = req_http("GET", f"{root}/health")
        if code == 200:
            return root
    return AUTH_URL


def login(root, usuario, contrasena):
    code, body = req_http(
        "POST",
        f"{root}/auth/login",
        payload={"usuario": usuario, "contrasena": contrasena},
    )
    assert code == 200 and isinstance(body, dict) and body.get("access_token"), (
        f"Login fallo para {usuario}: HTTP {code} -> {body}"
    )
    return body["access_token"]


def asegurar_vendedor(root, token_admin):
    try:
        return login(root, VENDEDOR_USER, VENDEDOR_PASS)
    except AssertionError:
        code, body = req_http(
            "POST",
            f"{root}/auth/usuarios",
            token=token_admin,
            payload={
                "usuario": VENDEDOR_USER,
                "contrasena": VENDEDOR_PASS,
                "roles": ["vendedor"],
            },
        )
        assert code in (200, 201, 409), f"No se pudo crear vendedor: HTTP {code} -> {body}"
        return login(root, VENDEDOR_USER, VENDEDOR_PASS)


def test_revocar_como_vendedor_403(root, token_vendedor):
    code, body = req_http("DELETE", f"{root}/auth/servicios/ventas", token=token_vendedor)
    assert code == 403, f"Esperado 403 al revocar como vendedor, obtuve {code}: {body}"
    print("[OK] Revocar como vendedor -> 403")


def test_revocar_como_admin_204(root, token_admin):
    # Asegura clave activa para 'ventas' antes de revocar
    req_http("POST", f"{root}/auth/servicios", token=token_admin, payload={"servicio": "ventas"})
    code, body = req_http("DELETE", f"{root}/auth/servicios/ventas", token=token_admin)
    assert code == 204, f"Esperado 204 al revocar como admin, obtuve {code}: {body}"
    print("[OK] Revocar como admin -> 204")
    # Restaura clave para no dejar el servicio sin credencial
    code_r, body_r = req_http(
        "POST", f"{root}/auth/servicios", token=token_admin, payload={"servicio": "ventas"}
    )
    assert code_r in (200, 201), f"No se pudo restaurar clave de ventas: HTTP {code_r} -> {body_r}"


def test_revocar_servicio_inexistente_404(root, token_admin):
    code, body = req_http(
        "DELETE", f"{root}/auth/servicios/servicio_inexistente_999", token=token_admin
    )
    assert code == 404, f"Esperado 404 en servicio inexistente, obtuve {code}: {body}"
    print("[OK] Revocar servicio inexistente -> 404")


def test_auditoria_delete_json(token_admin):
    # Lanza DELETE /api/clientes/3 dentro del contenedor gateway
    script_py = (
        "import os, urllib.request, urllib.error\n"
        "req = urllib.request.Request('http://localhost:8000/api/clientes/3', "
        "headers={'Authorization': f\"Bearer {os.environ['TOKEN']}\"}, method='DELETE')\n"
        "try:\n"
        "    urllib.request.urlopen(req, timeout=5)\n"
        "except urllib.error.HTTPError:\n"
        "    pass\n"
    )
    env = os.environ.copy()
    env["TOKEN"] = token_admin
    subprocess.run(
        ["docker", "compose", "exec", "-T", "-e", f"TOKEN={token_admin}", "gateway", "python", "-"],
        input=script_py.encode("utf-8"),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    logs = subprocess.check_output(
        ["docker", "compose", "logs", "gateway", "--no-log-prefix"],
        stderr=subprocess.DEVNULL,
    ).decode("utf-8", "ignore")

    eventos = []
    for linea in logs.splitlines():
        linea = linea.strip()
        if not linea.startswith("{"):
            continue
        try:
            obj = json.loads(linea)
        except json.JSONDecodeError:
            continue
        if obj.get("metodo") == "DELETE":
            eventos.append(obj)

    assert eventos, "No se encontro ninguna linea JSON de auditoria con metodo DELETE en gateway"
    ultimo = eventos[-1]
    for campo in ("fecha", "usuario", "metodo", "ruta", "codigo"):
        assert campo in ultimo, f"Falta el campo '{campo}' en el log JSON: {ultimo}"
    print("[OK] Auditoria DELETE JSON:", json.dumps(ultimo, ensure_ascii=False))


def main():
    root = resolver_auth_base()
    token_admin = login(root, ADMIN_USER, ADMIN_PASS)
    token_vendedor = asegurar_vendedor(root, token_admin)

    test_revocar_como_vendedor_403(root, token_vendedor)
    test_revocar_como_admin_204(root, token_admin)
    test_revocar_servicio_inexistente_404(root, token_admin)
    test_auditoria_delete_json(token_admin)
    print("\nTodos los casos de pruebas_acceso.py pasaron correctamente.")


if __name__ == "__main__":
    main()
