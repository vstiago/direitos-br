#!/usr/bin/env bash
set -euo pipefail

# Implantação gratuita (escala a zero, até 2M req/mês grátis) no Google Cloud Run.
# Uso:
#   ./deploy/cloudrun-deploy.sh [SERVICE_NAME] [REGION]

SERVICE_NAME="${1:-direitos-br}"
REGION="${2:-southamerica-east1}"
ENABLE_SAUDE_CATALOG="${ENABLE_SAUDE_CATALOG:-0}"
SAUDE_DATA_TAG="${SAUDE_DATA_TAG:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [ "${ENABLE_SAUDE_CATALOG}" = "1" ] || [ "${ENABLE_SAUDE_CATALOG}" = "true" ]; then
  PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"
  if [ -z "${PROJECT_ID}" ] || [ "${PROJECT_ID}" = "(unset)" ]; then
    echo "ERRO: Projeto GCP não definido para build Cloud Build. Execute 'gcloud config set project <PROJECT_ID>'." >&2
    exit 1
  fi
  IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/cloud-run-source-deploy/${SERVICE_NAME}:saude-$(date -u +%Y%m%d%H%M%S)"
  echo "==> Construindo imagem com Catálogo Saúde opt-in (${IMAGE_URI})..."
  gcloud builds submit \
    --region "${REGION}" \
    --config "${SCRIPT_DIR}/cloudbuild.yaml" \
    --substitutions "_IMAGE=${IMAGE_URI},_INSTALL_SAUDE_DADOS=1,_SAUDE_DATA_TAG=${SAUDE_DATA_TAG}" \
    "${ROOT_DIR}"

  gcloud run deploy "${SERVICE_NAME}" \
    --image "${IMAGE_URI}" \
    --region "${REGION}" \
    --platform managed \
    --allow-unauthenticated \
    --port 8080 \
    --memory 512Mi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 2 \
    --concurrency 80 \
    --update-env-vars "DIREITOS_BR_WEB_DIR=/app/web,DIREITOS_BR_DATA_DIR=/app/data"
else
  gcloud run deploy "${SERVICE_NAME}" \
    --source . \
    --region "${REGION}" \
    --platform managed \
    --allow-unauthenticated \
    --port 8080 \
    --memory 256Mi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 2 \
    --concurrency 80 \
    --update-env-vars "DIREITOS_BR_WEB_DIR=/app/web"
fi

if [ "${SKIP_CLEANUP:-0}" != "1" ]; then
  "${SCRIPT_DIR}/cloudrun-cleanup.sh" \
    "${SERVICE_NAME}" \
    "${REGION}" \
    "${KEEP_REVISIONS:-3}" \
    "${KEEP_IMAGES:-2}"
fi
