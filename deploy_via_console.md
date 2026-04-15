# Deploy vía Google Cloud Console (sin CLI)

**Si no tenés `gcloud` CLI instalado, seguí esta guía paso a paso en la consola web.**

---

## 1. Crear proyecto GCP

1. Ir a [console.cloud.google.com](https://console.cloud.google.com)
2. Arriba a la derecha, click en el selector de proyecto (donde dice "Select a project")
3. Click en "New Project"
4. Nombre: `tablero-consultoria-2026`
5. Click "Create"
6. Esperar que se cree (puede tardar 1-2 min)

---

## 2. Habilitar APIs

En la barra de búsqueda de la consola, buscar y habilitar:

- **Cloud SQL Admin API**
  - Buscar: `Cloud SQL`
  - Click en "Cloud SQL Admin API"
  - Click "Enable"

- **Cloud Run API**
  - Buscar: `Cloud Run`
  - Click en "Cloud Run API"
  - Click "Enable"

- **Cloud Build API**
  - Buscar: `Cloud Build`
  - Click en "Cloud Build API"
  - Click "Enable"

- **Artifact Registry API**
  - Buscar: `Artifact Registry`
  - Click en "Artifact Registry API"
  - Click "Enable"

---

## 3. Crear Cloud SQL PostgreSQL

1. En la consola, ir a **SQL** (barra lateral izquierda)
2. Click "Create Instance"
3. Seleccionar **PostgreSQL**
4. Configurar:
   - **Instance ID**: `tablero-db`
   - **Password for the postgres user**: *Generar contraseña segura* (copiar y guardar)
   - **Database version**: PostgreSQL 15
   - **Region**: `us-central1` (o la más cercana a ti)
   - **Zonal availability**: Single zone (más barato)
   - **Machine type**: `Burstable (db-f1-micro)` (0.6 GB RAM)
   - **Storage type**: SSD, 10 GB, autoincrement
5. Click "Create Instance" (esperar 3-5 min)

### 3a. Crear base de datos

Una vez creada la instancia:

1. Click en `tablero-db`
2. Ir a la tab **Databases**
3. Click "Create database"
4. Nombre: `seguimiento`
5. Click "Create"

### 3b. Crear usuario de aplicación

1. En la instancia `tablero-db`, ir a tab **Users**
2. Click "Create user account"
3. **User name**: `tablero_app`
4. **Password**: *usa la misma que en paso 4* (o genera otra)
5. Click "Create"

### 3c. Copiar Connection Name

1. En la instancia `tablero-db`, en la tabla principal, copiar el **Connection Name**
   - Formato: `tu-proyecto:us-central1:tablero-db`
   - **Guardar este valor** para después

---

## 4. Crear GitHub OAuth App

1. Ir a [github.com/settings/developers](https://github.com/settings/developers)
2. Click en "OAuth Apps" (barra lateral)
3. Click "New OAuth App"
4. Completar:
   - **Application name**: `Tablero Consultoría`
   - **Homepage URL**: `http://localhost:8080` (por ahora, actualizarás después)
   - **Application description**: (opcional)
   - **Authorization callback URL**: `http://localhost:8080` (por ahora)
5. Click "Register application"
6. **Copiar**:
   - **Client ID**
   - **Client Secret** (click "Generate a new client secret")
   - **Guardar ambos valores**

---

## 5. Build image Docker (opción: desde Cloud Shell)

Si preferís no instalar Docker localmente, podés usar Cloud Shell:

1. En la consola GCP, arriba a la derecha, click en el ícono de terminal (>_)
2. Se abre **Cloud Shell**
3. Clonar o subir tu código:
   ```bash
   # Si está en GitHub
   git clone https://github.com/tuusuario/tablero-seguimiento.git
   cd tablero-seguimiento
   
   # O subir archivos
   # (arrastra archivos a Cloud Shell)
   ```
4. Build image:
   ```bash
   gcloud builds submit --tag gcr.io/$(gcloud config get-value project)/tablero-consultoria
   ```
   (Reemplazar `$(gcloud config get-value project)` con tu PROJECT_ID)
5. Esperar a que termine el build (puede tardar 2-3 min)

---

## 6. Deploy a Cloud Run

### Opción A: Desde Cloud Console

1. En la consola, ir a **Cloud Run** (barra lateral)
2. Click "Create Service"
3. Seleccionar imagen (o conectar GitHub)
   - Si usaste Cloud Shell build: `gcr.io/tu-proyecto/tablero-consultoria`
   - Si conectas GitHub: seguir asistente
4. **Service name**: `tablero-consultoria`
5. **Region**: `us-central1`
6. **Authenticated**: deshabilitado (allow unauthenticated)
7. Click en "Advanced settings" / "Runtime settings":
   - **Memory**: 512 MB
   - **CPU**: 1
   - **Timeout**: 300 seconds
8. En **Variables and secrets**, agregar:
   ```
   DATABASE_URL = postgresql://tablero_app:PASSWORD@/seguimiento?host=/cloudsql/CONNECTION_NAME
   GITHUB_CLIENT_ID = (de OAuth App)
   GITHUB_CLIENT_SECRET = (de OAuth App)
   ALLOWED_GITHUB_USER = tu_username_github
   APP_URL = (verás después de deploy)
   APP_SECRET_KEY = (generar string aleatorio, ej: openssl rand -hex 32)
   ```
9. En **Cloud SQL connections**, seleccionar `tablero-db`
10. Click "Create"
11. **Esperar** a que el deployment termine (~3 min)
12. Arriba, se mostrará la **Service URL** (ej: `https://tablero-consultoria-xyz.run.app`)
13. **Copiar esa URL**

### Opción B: Desde Cloud Shell

```bash
gcloud run deploy tablero-consultoria \
  --image gcr.io/tu-proyecto/tablero-consultoria \
  --platform managed \
  --region us-central1 \
  --memory 512Mi \
  --cpu 1 \
  --allow-unauthenticated \
  --add-cloudsql-instances tu-proyecto:us-central1:tablero-db \
  --set-env-vars \
DATABASE_URL="postgresql://tablero_app:PASSWORD@/seguimiento?host=/cloudsql/tu-proyecto:us-central1:tablero-db",\
GITHUB_CLIENT_ID="xxx",\
GITHUB_CLIENT_SECRET="yyy",\
ALLOWED_GITHUB_USER="tu_github_user",\
APP_URL="https://tablero-consultoria-xyz.run.app",\
APP_SECRET_KEY="zzz"
```

---

## 7. Actualizar GitHub OAuth App

1. Ir a [github.com/settings/developers → OAuth Apps](https://github.com/settings/developers)
2. Click en tu OAuth App `Tablero Consultoría`
3. Actualizar:
   - **Homepage URL**: `https://tablero-consultoria-xyz.run.app` (tu URL real)
   - **Authorization callback URL**: `https://tablero-consultoria-xyz.run.app` (tu URL real)
4. Click "Update application"

---

## 8. Actualizar env vars en Cloud Run

1. En la consola GCP, ir a **Cloud Run**
2. Click en el servicio `tablero-consultoria`
3. Click "Edit & Deploy New Revision"
4. Bajar a **Environment variables**
5. Actualizar `APP_URL` con tu URL real (de paso 6)
6. Click "Deploy"

---

## ✅ ¡Listo!

Abre tu URL en el navegador y deberías ver la pantalla de login con GitHub.

```
https://tablero-consultoria-xyz.run.app
```

---

## Para cambios futuros

Cada vez que cambies código:

```bash
# 1. (local) Hacer cambios
# 2. Push a GitHub (si lo usas)
#    Cloud Run auto-redeploy

# O manual desde Cloud Shell:
git pull
gcloud builds submit --tag gcr.io/tu-proyecto/tablero-consultoria
gcloud run deploy tablero-consultoria --image gcr.io/tu-proyecto/tablero-consultoria --region us-central1
```

---

## Costo

- **Cloud SQL micro**: ~$7-10/mes
- **Cloud Run**: free tier (hasta 2M requests/mes)
- **Total**: ~$7-12/mes

Si no querés pagar, podés dejar Cloud SQL hibernado (pausa automática después de inactividad).
