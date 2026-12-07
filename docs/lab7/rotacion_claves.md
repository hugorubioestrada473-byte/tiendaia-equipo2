# Laboratorio 7 — Rotación de Llaves Criptográficas

## 1. Rotación de \CLAVE_DATOS\ (Cifrado en Base de Datos)
- **Script:** \scripts/rotar_clave_datos.py\
- **Mecanismo:** Recifrado por lotes de 500 registros en la tabla \clientes\ (columna \datos_cifrados\ con AES-GCM 256 bits) usando una nueva llave de datos y actualización atómica por transacción.
- **Resultado:** 10,102 registros recifrados y verificados con lectura posterior sin errores (\InvalidTag\ ausente).

## 2. Rotación de \CLAVE_MAESTRA\ (Cifrado de Sobre en Respaldos S3)
- **Script:** \scripts/rotar_clave_maestra.py\
- **Mecanismo:** Descifrado únicamente de la llave de datos (\llave_cifrada\) en cada objeto \.json.enc\ bajo el prefijo \entas/\ del bucket \	iendaia-respaldos\ y recifrado con \CLAVE_MAESTRA_NUEVA\, conservando intacto el payload \datos\ y su huella \sha256_claro\.
- **Resultado:** 1 sobre rotado en 1.08 s (\entas/20261207-001939.json.enc\).
- **Verificación de restauración:** \python scripts/respaldo_cifrado.py restaurar ventas/20261207-001939.json.enc\ con \CLAVE_MAESTRA\ nueva -> \estauradas 2 ventas; integridad OK\.

## 3. Higiene de Secretos
- Las llaves (\CLAVE_DATOS\, \CLAVE_INDICE\, \CLAVE_MAESTRA\) se inyectan exclusivamente mediante variables de entorno o archivos locales ignorados por Git (\secretos/\, \.env\), sin almacenarse en el repositorio.
