"""Microservicio Clientes de TiendaIA (FastAPI + MySQL).

Lab. 2: CRUD | Lab. 6: API Key entre servicios | Lab. 7: correo cifrado (AES-GCM)
Solo acepta peticiones con una API Key válida (normalmente las del API Gateway).
El correo de cada cliente se guarda cifrado y, aparte, un índice ciego para buscar.
"""
import os

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import (Column, Integer, MetaData, String, Table, create_engine,
                        delete, insert, select, update)
from sqlalchemy.exc import IntegrityError

from cripto import DatoAlterado, cifrar, descifrar, indice   # Lab. 7
from seguridad import requiere_servicio  # Lab. 6

# ---------------------------------------------------------------- Base de datos
# pool_pre_ping=True: antes de usar una conexión del pool se comprueba que siga viva.
engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
meta = MetaData()
clientes = Table(
    "clientes", meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("nombre", String(100), nullable=False),
    # Lab. 7: el correo NUNCA se guarda en claro; aquí va base64(nonce+cifrado).
    Column("correo_cif", String(255), nullable=False),
    # Lab. 7: índice ciego (HMAC). unique=True: la base rechaza correos repetidos
    # aunque no pueda leerlos, porque el mismo correo produce el mismo índice.
    Column("correo_idx", String(64), nullable=False, unique=True),
)
meta.create_all(engine)  # crea la tabla si todavía no existe
# dependencies=[...] aplica requiere_servicio a TODOS los endpoints.
app = FastAPI(title="TiendaIA - Clientes",
              dependencies=[Depends(requiere_servicio)])  # Lab. 6


# ---------------------------------------------------------------- Modelos y conversión
class ClienteIn(BaseModel):
    """Datos de entrada de un cliente. Si no cumplen las reglas, FastAPI responde 422."""
    nombre: str = Field(min_length=1, max_length=100)
    # Expresión regular sencilla: algo@algo.algo, sin espacios.
    correo: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)


def a_fila(cli: ClienteIn) -> dict:
    """Convierte el modelo de entrada en columnas (correo cifrado + índice ciego)."""
    return {"nombre": cli.nombre, "correo_cif": cifrar(cli.correo),
            "correo_idx": indice(cli.correo)}


def a_json(fila) -> dict:
    """Convierte una fila de la tabla en JSON, descifrando el correo.

    Si el dato cifrado fue alterado en la base, responde 500: es un problema grave
    de integridad del servidor, no un error de quien hace la petición.
    """
    try:
        correo = descifrar(fila.correo_cif)
    except DatoAlterado:
        raise HTTPException(500, f"Integridad comprometida en el cliente {fila.id}")
    return {"id": fila.id, "nombre": fila.nombre, "correo": correo}


# ---------------------------------------------------------------- Endpoints
@app.get("/health")
def salud():
    """Health check (no exige API Key, ver seguridad.py). Siempre 200."""
    return {"servicio": "clientes", "status": "ok"}


@app.get("/clientes")
def listar():
    """Devuelve la lista de todos los clientes con su correo ya descifrado (200)."""
    with engine.connect() as c:
        return [a_json(f) for f in c.execute(select(clientes))]


# Esta ruta se declara ANTES de /clientes/{cliente_id}; si no, FastAPI intentaría
# interpretar "buscar" como un id y respondería 422.
@app.get("/clientes/buscar")
def buscar(correo: str):
    """Búsqueda exacta por correo sin descifrar la tabla completa.

    Recibe ?correo=... y busca por su índice ciego. Responde 200 o 404.
    """
    with engine.connect() as c:
        f = c.execute(select(clientes)
                      .where(clientes.c.correo_idx == indice(correo))).first()
    if f is None:
        raise HTTPException(404, "Cliente no encontrado")
    return a_json(f)


@app.get("/clientes/{cliente_id}")
def obtener(cliente_id: int):
    """Devuelve un cliente por id (200) o 404 si no existe."""
    with engine.connect() as c:
        f = c.execute(select(clientes).where(clientes.c.id == cliente_id)).first()
    if f is None:
        raise HTTPException(404, "Cliente no encontrado")
    return a_json(f)


@app.post("/clientes", status_code=201)
def crear(cli: ClienteIn):
    """Registra un cliente nuevo. Responde 201 (creado) o 409 si el correo ya existe."""
    try:
        # engine.begin() abre una transacción que hace commit al salir del bloque.
        with engine.begin() as c:
            r = c.execute(insert(clientes).values(**a_fila(cli)))
    except IntegrityError:  # se violó unique=True del índice ciego
        raise HTTPException(409, "El correo ya está registrado")
    # Se responde con el correo en claro que envió el cliente, no con el cifrado.
    return {"id": r.inserted_primary_key[0], **cli.model_dump()}


@app.put("/clientes/{cliente_id}")
def actualizar(cliente_id: int, cli: ClienteIn):
    """Reemplaza los datos de un cliente (se vuelve a cifrar el correo). 200 o 404."""
    with engine.begin() as c:
        r = c.execute(update(clientes).where(clientes.c.id == cliente_id)
                      .values(**a_fila(cli)))
    if r.rowcount == 0:  # ninguna fila afectada: el id no existe
        raise HTTPException(404, "Cliente no encontrado")
    return {"id": cliente_id, **cli.model_dump()}


@app.delete("/clientes/{cliente_id}", status_code=204)
def eliminar(cliente_id: int):
    """Elimina un cliente. 204 = éxito sin contenido en la respuesta; 404 si no existe."""
    with engine.begin() as c:
        r = c.execute(delete(clientes).where(clientes.c.id == cliente_id))
    if r.rowcount == 0:
        raise HTTPException(404, "Cliente no encontrado")