#!/bin/bash
# Deploy to Google Cloud Run
# Prerequisites: gcloud CLI installed and authenticated

PROJECT_ID="your-gcp-project-id"  # <-- cambiar
REGION="us-central1"
SERVICE_NAME="tablero-consultoria"
IMAGE="gcr.io/$PROJECT_ID/$SERVICE_NAME"

echo "=== Building Docker image ==="
gcloud builds submit --tag $IMAGE

echo "=== Deploying to Cloud Run ==="
gcloud run deploy $SERVICE_NAME \
  --image $IMAGE \
  --region $REGION \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --memory 512Mi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 2

echo "=== Done ==="
gcloud run services describe $SERVICE_NAME --region $REGION --format="value(status.url)"
