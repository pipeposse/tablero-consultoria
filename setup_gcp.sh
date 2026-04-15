#!/bin/bash
set -e

# ============================================================
# Setup completo: GCP Project + Cloud SQL + Cloud Run
# ============================================================
# CONFIGURAR ESTAS VARIABLES ANTES DE CORRER:
PROJECT_ID="tablero-consultoria-2026"  # nombre del proyecto GCP
REGION="us-central1"
SERVICE_NAME="tablero-consultoria"
DB_INSTANCE="tablero-db"
DB_NAME="seguimiento"
DB_USER="tablero_app"
DB_PASS="CAMBIAR_POR_PASSWORD_SEGURO"  # <-- cambiar!

# Tu usuario de GitHub (para OAuth single-user)
GITHUB_USER="CAMBIAR_POR_TU_GITHUB_USERNAME"

# GitHub OAuth App credentials (crear en https://github.com/settings/developers)
GITHUB_CLIENT_ID="CAMBIAR"
GITHUB_CLIENT_SECRET="CAMBIAR"

IMAGE="gcr.io/$PROJECT_ID/$SERVICE_NAME"

echo "============================================"
echo "  PASO 1: Crear proyecto GCP"
echo "============================================"
gcloud projects create $PROJECT_ID --name="Tablero Consultoría" 2>/dev/null || echo "Proyecto ya existe"
gcloud config set project $PROJECT_ID

# Habilitar APIs necesarias
echo "Habilitando APIs..."
gcloud services enable \
  cloudbuild.googleapis.com \
  run.googleapis.com \
  sqladmin.googleapis.com \
  containerregistry.googleapis.com

# Habilitar billing (necesario para Cloud SQL)
echo ""
echo "⚠️  IMPORTANTE: Asegurate de vincular una cuenta de facturación al proyecto."
echo "   Ir a: https://console.cloud.google.com/billing/linkedaccount?project=$PROJECT_ID"
echo "   Presioná Enter cuando esté listo..."
read -r

echo "============================================"
echo "  PASO 2: Crear instancia Cloud SQL"
echo "============================================"
gcloud sql instances create $DB_INSTANCE \
  --database-version=POSTGRES_15 \
  --tier=db-f1-micro \
  --region=$REGION \
  --storage-size=10GB \
  --storage-auto-increase \
  --availability-type=zonal \
  --no-assign-ip \
  --network=default \
  2>/dev/null || echo "Instancia ya existe"

# Crear base de datos y usuario
gcloud sql databases create $DB_NAME --instance=$DB_INSTANCE 2>/dev/null || echo "DB ya existe"
gcloud sql users create $DB_USER --instance=$DB_INSTANCE --password=$DB_PASS 2>/dev/null || echo "Usuario ya existe"

# Obtener connection name para Cloud Run
CONNECTION_NAME=$(gcloud sql instances describe $DB_INSTANCE --format="value(connectionName)")
echo "Connection name: $CONNECTION_NAME"

echo "============================================"
echo "  PASO 3: Build y deploy a Cloud Run"
echo "============================================"
# Build
gcloud builds submit --tag $IMAGE

# Construir DATABASE_URL para Cloud SQL via Unix socket
# En Cloud Run con Cloud SQL connector, el socket es: /cloudsql/CONNECTION_NAME
DATABASE_URL="postgresql://$DB_USER:$DB_PASS@/$DB_NAME?host=/cloudsql/$CONNECTION_NAME"

# Deploy
gcloud run deploy $SERVICE_NAME \
  --image $IMAGE \
  --region $REGION \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --memory 512Mi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 2 \
  --add-cloudsql-instances $CONNECTION_NAME \
  --set-env-vars "DATABASE_URL=$DATABASE_URL" \
  --set-env-vars "GITHUB_CLIENT_ID=$GITHUB_CLIENT_ID" \
  --set-env-vars "GITHUB_CLIENT_SECRET=$GITHUB_CLIENT_SECRET" \
  --set-env-vars "ALLOWED_GITHUB_USER=$GITHUB_USER" \
  --set-env-vars "APP_SECRET_KEY=$(openssl rand -hex 32)"

# Obtener URL del servicio
APP_URL=$(gcloud run services describe $SERVICE_NAME --region $REGION --format="value(status.url)")
echo ""
echo "============================================"
echo "  PASO 4: Configurar OAuth callback"
echo "============================================"
echo "Tu app está en: $APP_URL"
echo ""
echo "Ahora actualizá el APP_URL en Cloud Run:"
gcloud run services update $SERVICE_NAME \
  --region $REGION \
  --update-env-vars "APP_URL=$APP_URL"

echo ""
echo "============================================"
echo "  ✅ SETUP COMPLETO"
echo "============================================"
echo ""
echo "App URL:        $APP_URL"
echo "DB Instance:    $CONNECTION_NAME"
echo "GitHub user:    $GITHUB_USER"
echo ""
echo "PENDIENTE MANUAL:"
echo "  1. Ir a https://github.com/settings/developers"
echo "  2. Crear OAuth App (o editar existente)"
echo "  3. Homepage URL: $APP_URL"
echo "  4. Callback URL: $APP_URL"
echo "  5. Copiar Client ID y Client Secret"
echo "  6. Si cambiaste las credenciales, actualizar:"
echo "     gcloud run services update $SERVICE_NAME --region $REGION \\"
echo "       --update-env-vars 'GITHUB_CLIENT_ID=xxx,GITHUB_CLIENT_SECRET=yyy'"
echo ""
echo "Costo estimado: ~\$7-12/mes (Cloud SQL micro + Cloud Run free tier)"
