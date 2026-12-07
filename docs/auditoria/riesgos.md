# Registro de riesgos - TiendaIA

| ID | Riesgo (amenaza, vulnerabilidad, activo) | P | I | Nivel | Tratamiento y control | Residual | Hallazgos |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| R-01 | Un vendedor registra ventas falsas que envenenan el modelo (vendedores crean ventas sin revision previa) | 3 | 4 | 12 | Mitigar: solo admin entrena; revisar ventas atipicas antes de entrenar en /ia/train | 2 x 4 = 8 (R-01') | - |
| R-02 | Se pierde clave_datos y se vuelve irrecuperable el acceso a correo_cif de clientes (llave sin respaldo externo redundante) | 2 | 5 | 10 | Mitigar y transferir: copia cifrada en gestor de contrasenas del equipo; KMS en produccion | 1 x 5 = 5 (R-02') | H-04, H-06 |
| R-03 | Alguien accede al puerto 8333 de SeaweedFS en 127.0.0.1 sin pasar por el perimetro ni HTTPS (puerto local expuesto) | 2 | 4 | 8 | Mitigar: cerrar ports y red publica de seaweedfs tras mantenimiento y verificar con nmap | 1 x 4 = 4 (R-03') | H-01 |
| R-04 | Un sitio ajeno abusa de CORS permisivo o ausencia de CSP y Permissions-Policy en el navegador (cabeceras faltantes o * en CORS) | 3 | 3 | 9 | Mitigar: restringir CORS_ORIGINS=https://localhost y agregar CSP y Permissions-Policy en Caddy | 2 x 2 = 4 (R-04') | H-02, H-03 |
| R-05 | No se puede restaurar a tiempo tras un fallo en volumenes (mysql_data, mongo_data, auth_data, modelos, redis_data) por falta de respaldo o error en S3 | 3 | 4 | 12 | Mitigar: respaldos periodicos, restauracion probada y verificacion de acceso S3 | 2 x 3 = 6 (R-05') | H-04, H-05 |
| R-06 | Se ejecuta una imagen con vulnerabilidad CRITICAL o etiqueta no fijada (imagenes base sin fijar o desactualizadas) | 3 | 4 | 12 | Mitigar: fijar etiquetas, reconstruir con --pull y volver a escanear con trivy image | 2 x 3 = 6 (R-06') | H-06 |
| R-07 | Se envian datos manipulados o sesgados al servicio de IA afectando predicciones (validacion limitada de entradas / deriva de datos) | 2 | 3 | 6 | Mitigar: validar entradas en /ia y revisar desempeno del modelo antes de promocionar cambios | 1 x 3 = 3 (R-07') | - |
| R-08 | Quedan volumenes anonimos o residuos temporales de laboratorio en el entorno local (limpieza pendiente tras pruebas) | 2 | 1 | 2 | Aceptar: impacto bajo en entorno local y riesgo operativo de borrar volumenes activos durante pruebas | 1 x 1 = 1 (R-08') | H-04 |

## Matriz 5 x 5 (Probabilidad P en filas 1..5 x Impacto I en columnas 1..5)

- **P5:** (1:5) (2:10) (3:15) (4:20) (5:25)
- **P4:** (1:4) (2:8) (3:12) (4:16) (5:20)
- **P3:** (1:3) (2:6) (3:9 -> R-04) (4:12 -> R-01, R-05, R-06) (5:15)
- **P2:** (1:2 -> R-08) (2:4 -> R-06') (3:6 -> R-07, R-05') (4:8 -> R-03, R-01') (5:10 -> R-02)
- **P1:** (1:1 -> R-08') (2:2) (3:3 -> R-07') (4:4 -> R-03', R-04') (5:5 -> R-02')

## Riesgo aceptado

- **R-08:** Se acepta porque su impacto en el entorno local es bajo y el costo/riesgo de eliminar por error un volumen en uso durante pruebas es mayor que el beneficio inmediato.
