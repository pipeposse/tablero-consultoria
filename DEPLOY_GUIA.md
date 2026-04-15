# 📊 Guía de Deploy — Tablero Consultoría en Google Cloud

## Opción A: Deploy automático (recomendado)

Si tenés `gcloud` CLI instalado:

```bash
# 1. Instalar gcloud (si no lo tenés)
# Windows: https://cloud.google.com/sdk/docs/install-sdk
# Mac: brew install google-cloud-sdk
# Linux: curl https://sdk.cloud.google.com | bash

# 2. Configurar gcloud
gcloud auth login
gcloud config set project tu-proyecto-gcp

# 3. Editar setup_gcp.sh con tus valores
# - PROJECT_ID (tu proyecto GCP)
# - DB_PASS (contraseña PostgreSQL segura)
# - GITHUB_USER (tu username de GitHub)
# - GITHUB_CLIENT_ID y GITHUB_CLIENT_SECRET (OAuth App)

# 4. Ejecutar setup
chmod +x setup_gcp.sh
./setup_gcp.sh
```

---

## Opción B: Deploy manual paso a paso (sin `gcloud` CLI)

### Paso 1: Crear proyecto GCP en consola web

1. Ir a [console.cloud.google.com](https://console.cloud.google.com)
2. Click en el selector de proyecto → "Nuevo proyecto"
3. Nombre: `tablero-consultoria-2026`
4. Click "Crear"

### Paso 2: Habilitar APIs necesarias

En la consola GCP, ir a **APIs & Services** → **Enable APIs and Services**

Buscar y habilitar:
- `Cloud SQL Admin API`
- `Cloud Run API`
- `Cloud Build API`
- `Artifact Registry API`

### Paso 3: Crear Cloud SQL PostgreSQL

1. En la consola GCP, ir a **Cloud SQL** → **Create Instance**
2. Seleccionar **PostgreSQL**
3. Configurar:
   - Instance ID: `tablero-db`
   - Password: *genera una contraseña segura*
   - Database version: PostgreSQL 15
   - Region: `us-central1`
   - Machine type: `db-f1-micro` (cheapest)
   - Storage: 10 GB, autoincrement habilitado
4. Click "Create"

### Paso 4: Crear base de datos y usuario

Una vez creada la instancia:

1. Click en el nombre de la instancia (`tablero-db`)
2. Ir a **Databases** → **Create Database**
   - Name: `seguimiento`
   - Click "Create"
3. Ir a **Users** → **Create User Account**
   - Username: `tablero_app`
   - Password: *usa la misma contraseña de antes*
   - Click "Create"

### Paso 5: Obtener connection string

En la instancia SQL, copiar el **Connection name** (formato: `proyecto:region:instancia`)

Ejemplo: `my-project:us-central1:tablero-db`

Construir URL:
```
postgresql://tablero_app:PASSWORD@/seguimiento?host=/cloudsql/CONEXION_NAME
```

### Paso 6: Crear GitHub OAuth App

1. Ir a [github.com/settings/developers](https://github.com/settings/developers) → **OAuth Apps** → **New OAuth App**
2. Completar:
   - **Application name**: `Tablero Consultoría`
   - **Homepage URL**: *pendiente, la tendrás después de deploy*
   - **Authorization callback URL**: *pendiente, igual*
3. Copiar **Client ID** y **Client Secret**

### Paso 7: Build y deploy a Cloud Run

#### Opción B.1: Via consola GCP

1. Ir a **Cloud Run** → **Create Service**
2. Click en **Deploy from source code**
3. Conectar repositorio GitHub (si subiste el código)
4. Branch: `main`
5. Build settings:
   - Runtime: Dockerfile
   - Service name: `tablero-consultoria`
   - Region: `us-central1`
   - Memory: 512 MB
   - CPU: 1
6. **Environment variables**:
   ```
   DATABASE_URL=postgresql://tablero_app:PASSWORD@/seguimiento?host=/cloudsql/CONEXION_NAME
   GITHUB_CLIENT_ID=<de OAuth App>
   GITHUB_CLIENT_SECRET=<de OAuth App>
   ALLOWED_GITHUB_USER=<tu username>
   APP_URL=<URL que genera Cloud Run>
   APP_SECRET_KEY=<string aleatorio>
   ```
7. **Cloud SQL connections**: Seleccionar instancia `tablero-db`
8. Click "Create"

#### Opción B.2: Via Docker + gcloud (desde terminal local)

```bash
# Instalar Docker
# - Windows: Docker Desktop
# - Mac: brew install docker
# - Linux: https://docs.docker.com/engine/install/

# En la carpeta tablero-seguimiento/:

# 1. Build image
docker build -t gcr.io/tu-proyecto/tablero-consultoria .

# 2. Push a Google Container Registry (requiere gcloud auth)
gcloud auth configure-docker
docker push gcr.io/tu-proyecto/tablero-consultoria

# 3. Deploy a Cloud Run (via consola o gcloud)
gcloud run deploy tablero-consultoria \
  --image gcr.io/tu-proyecto/tablero-consultoria \
  --platform managed \
  --region us-central1 \
  --add-cloudsql-instances CONEXION_NAME \
  --set-env-vars \
    DATABASE_URL="postgresql://...",\
    GITHUB_CLIENT_ID="...",\
    GITHUB_CLIENT_SECRET="...",\
    ALLOWED_GITHUB_USER="...",\
    APP_URL="...",\
    APP_SECRET_KEY="..."
```

### Paso 8: Finalizar OAuth

1. Una vez deployed, Cloud Run te da una URL (ej: `https://tablero-consultoria-xyz.run.app`)
2. Ir a GitHub OAuth App settings
3. Actualizar:
   - **Homepage URL**: `https://tablero-consultoria-xyz.run.app`
   - **Authorization callback URL**: `https://tablero-consultoria-xyz.run.app`
4. Guardar

### Paso 9: Actualizar env vars en Cloud Run

1. Ir a Cloud Run → tu servicio
2. Click "Edit & Deploy New Revision"
3. Actualizar:
   - `APP_URL=https://tu-url-real`
   - `GITHUB_CLIENT_ID=<nuevo>`
   - `GITHUB_CLIENT_SECRET=<nuevo>`
4. Deploy

---

## Opción C: Deploy local (sin cloud)

Para dev o testing local:

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Crear .env con fallback SQLite
# (sin DATABASE_URL, usa SQLite local)

# 3. Correr app
streamlit run app.py

# 4. Abre en navegador
# http://localhost:8501
```

En modo local, el auth se bypasea automáticamente (no necesita GitHub OAuth).

---

## Costo estimado

- **Cloud SQL PostgreSQL micro**: ~$7-10/mes
- **Cloud Run**: free tier hasta 2M requests/mes (más que suficiente)
- **Total**: ~$7-12/mes

---

## Troubleshooting

### La app no conecta a PostgreSQL
- Verificar `DATABASE_URL` está correcta
- Verificar que Cloud SQL instance está **habilitada para conexiones de Cloud Run**
- En Cloud SQL → Connections → Public IP: deshabilitado (usa Private IP)
- En Cloud SQL → Connections → Cloud Run: habilitado

### Error de OAuth
- Verificar `GITHUB_CLIENT_ID` y `GITHUB_CLIENT_SECRET`
- Verificar que `APP_URL` coincide con la URL real del servicio
- En GitHub OAuth App settings, callback URL debe ser exacta

### Error de base de datos
- Verificar usuario `tablero_app` existe en Cloud SQL
- Verificar contraseña es correcta
- Verificar que base `seguimiento` existe

---

## Para subir cambios en el futuro

```bash
# 1. Editar code localmente
# 2. Push a repo GitHub (si lo usas)
# 3. Cloud Run auto-redeploy si está conectado a GitHub

# O manual:
docker build -t gcr.io/tu-proyecto/tablero-consultoria .
docker push gcr.io/tu-proyecto/tablero-consultoria
gcloud run deploy tablero-consultoria --image gcr.io/tu-proyecto/tablero-consultoria
```
