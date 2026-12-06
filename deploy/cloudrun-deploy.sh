#!/usr/bin/env bash
set -euo pipefail

# Implantação gratuita (escala a zero, até 2M req/mês grátis) no Google Cloud Run.
# Uso:
#   ./deploy/cloudrun-deploy.sh [SERVICE_NAME] [REGION]

SERVICE_NAME="${1:-direitos-br}"
REGION="${2:-southamerica-east1}"

gcloud run deploy "${SERVICE_NAME}" \
  --source . \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --memory 256Mi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 10 \
  --concurrency 80 \
  --update-env-vars "DIREITOS_BR_WEB_DIR=/app/web"

if [ "${SKIP_CLEANUP:-0}" != "1" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  "${SCRIPT_DIR}/cloudrun-cleanup.sh" \
    "${SERVICE_NAME}" \
    "${REGION}" \
    "${KEEP_REVISIONS:-3}" \
    "${KEEP_IMAGES:-2}"
fi
