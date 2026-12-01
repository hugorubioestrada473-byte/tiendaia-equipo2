"""Lab. 6, Parte F: prueba un permiso de RabbitMQ con el usuario del contenedor.
Uso (desde la raíz del repositorio):
  docker compose exec -T worker python - publicar tienda.eventos < scripts/prueba_rmq.py
"""
import os
import sys

import pika  # cliente de RabbitMQ (ya instalado en ventas, ia, worker, notificaciones)
from pika.exceptions import ChannelClosedByBroker  # el broker cerró el canal

accion, destino = sys.argv[1], sys.argv[2]  # "publicar" o "leer", y el nombre
conexion = pika.BlockingConnection(pika.URLParameters(os.environ["RABBITMQ_HOST"]))
canal = conexion.channel()
try:
    if accion == "publicar":
        canal.confirm_delivery()  # espera la respuesta del broker
        canal.basic_publish(exchange=destino, routing_key="prueba", body=b"falso")
    else:
        canal.basic_get(queue=destino)  # intenta leer un mensaje
    print("PERMITIDO")
except ChannelClosedByBroker as e:
    print("RECHAZADO:", e.reply_code, e.reply_text)
conexion.close()