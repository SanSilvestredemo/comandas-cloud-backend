# Comandas Cloud Backend

Backend listo para desplegar en **Render Starter** con base de datos **Neon Postgres**.

## Qué incluye

- FastAPI
- SQLAlchemy
- Soporte para Postgres (Neon)
- Soporte local con SQLite para pruebas
- 24 mesas automáticas
- Menú del día
- Módulo mozo, caja y administrador por API

## 1) Prueba local

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Documentación local:
- http://127.0.0.1:8000/docs

## 2) Crear base de datos en Neon

1. Crea una cuenta en Neon.
2. Crea un proyecto nuevo.
3. Copia la cadena de conexión **SQLAlchemy** o conviértela a este formato:

```txt
postgresql+psycopg://USER:PASSWORD@HOST/DBNAME?sslmode=require
```

## 3) Subir a GitHub

Render despliega desde un repositorio Git. Sube esta carpeta a GitHub.

## 4) Desplegar en Render

1. En Render, crea un **New Web Service**.
2. Conecta tu repositorio.
3. Render leerá `render.yaml`.
4. En la variable `DATABASE_URL`, pega tu cadena de Neon.
5. Despliega.

## 5) Endpoints principales

### Salud
- `GET /api/health`

### Menú
- `GET /api/menu/today`
- `PUT /api/menu/today`

### Mozo
- `GET /api/mesas`
- `GET /api/mesas/{mesa_id}`
- `POST /api/mesas/{mesa_id}/touch/entrada`
- `POST /api/mesas/{mesa_id}/touch/segundo`
- `PUT /api/items/{item_id}/obs`
- `DELETE /api/items/{item_id}`
- `PUT /api/mesas/{mesa_id}/obs-general`
- `POST /api/mesas/{mesa_id}/enviar`
- `POST /api/mesas/{mesa_id}/limpiar`

### Caja
- `GET /api/caja/mesas`
- `GET /api/caja/mesas/{mesa_id}`
- `POST /api/caja/mesas/{mesa_id}/cobrar`

### Administrador
- `GET /api/admin/dashboard`

## 6) Ejemplo rápido

Agregar una sopa a mesa 1:

```bash
curl -X POST http://127.0.0.1:8000/api/mesas/1/touch/entrada \
  -H "Content-Type: application/json" \
  -d '{"name":"Sopa de sémola"}'
```

Agregar un segundo con observación:

```bash
curl -X POST http://127.0.0.1:8000/api/mesas/1/touch/segundo \
  -H "Content-Type: application/json" \
  -d '{"name":"Tallarín rojo","obs":"Presa de pierna"}'
```

## Lo siguiente

1. Desplegar este backend.
2. Probar la API online.
3. Conectar el frontend móvil a esta URL.
4. Agregar impresión a cocina y caja.
