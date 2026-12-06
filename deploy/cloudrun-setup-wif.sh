#!/usr/bin/env bash
set -euo pipefail

# Configuração idempotente única de Workload Identity Federation (WIF), APIs,
# Artifact Registry (com política nativa de limpeza) e Service Account para GitHub Actions.
# Uso:
#   ./deploy/cloudrun-setup-wif.sh [PROJECT_ID] [REGION] [SERVICE_NAME] [--apply-gh]

APPLY_GH=0
POSITIONAL=()
for arg in "$@"; do
  if [ "${arg}" = "--apply-gh" ]; then
    APPLY_GH=1
  else
    POSITIONAL+=("${arg}")
  fi
done

PROJECT_ID="${POSITIONAL[0]:-${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}}"
REGION="${POSITIONAL[1]:-southamerica-east1}"
SERVICE_NAME="${POSITIONAL[2]:-direitos-br}"
GITHUB_REPO="vstiago/direitos-br"
POOL_ID="github-pool"
PROVIDER_ID="github-provider"
SA_NAME="github-cloudrun-deployer"
AR_REPO="cloud-run-source-deploy"

if [ -z "${PROJECT_ID}" ] || [ "${PROJECT_ID}" = "(unset)" ]; then
  echo "Uso: ./deploy/cloudrun-setup-wif.sh <PROJECT_ID> [REGION] [SERVICE_NAME] [--apply-gh]" >&2
  exit 1
fi

echo "==> Configurando projeto GCP '${PROJECT_ID}' (região='${REGION}', serviço='${SERVICE_NAME}')..."
gcloud config set project "${PROJECT_ID}" >/dev/null

gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  serviceusage.googleapis.com \
  --project="${PROJECT_ID}"

PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" --format='value(projectNumber)')"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

if ! gcloud iam workload-identity-pools describe "${POOL_ID}" \
  --project="${PROJECT_ID}" \
  --location="global" >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "${POOL_ID}" \
    --project="${PROJECT_ID}" \
    --location="global" \
    --display-name="GitHub Actions Pool" \
    --description="OIDC pool para ${GITHUB_REPO}"
fi

WIF_CONDITION="assertion.repository == '${GITHUB_REPO}' && (assertion.ref == 'refs/heads/main' || assertion.ref.startsWith('refs/tags/v'))"
if ! gcloud iam workload-identity-pools providers describe "${PROVIDER_ID}" \
  --project="${PROJECT_ID}" \
  --location="global" \
  --workload-identity-pool="${POOL_ID}" >/dev/null 2>&1; then
  gcloud iam workload-identity-pools providers create-oidc "${PROVIDER_ID}" \
    --project="${PROJECT_ID}" \
    --location="global" \
    --workload-identity-pool="${POOL_ID}" \
    --display-name="GitHub Actions OIDC" \
    --description="OIDC provider para ${GITHUB_REPO}" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository,attribute.repository_owner=assertion.repository_owner" \
    --attribute-condition="${WIF_CONDITION}"
else
  gcloud iam workload-identity-pools providers update-oidc "${PROVIDER_ID}" \
    --project="${PROJECT_ID}" \
    --location="global" \
    --workload-identity-pool="${POOL_ID}" \
    --attribute-condition="${WIF_CONDITION}"
fi

if ! gcloud iam service-accounts describe "${SA_EMAIL}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud iam service-accounts create "${SA_NAME}" \
    --project="${PROJECT_ID}" \
    --display-name="GitHub Actions Cloud Run Deployer"
  sleep 3
fi

for role in \
  roles/run.developer \
  roles/iam.serviceAccountUser \
  roles/cloudbuild.builds.editor \
  roles/artifactregistry.repoAdmin \
  roles/storage.admin \
  roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="${role}" \
    --condition=None >/dev/null
done

WIF_MEMBER="principalSet://iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL_ID}/attribute.repository/${GITHUB_REPO}"
gcloud iam service-accounts add-iam-policy-binding "${SA_EMAIL}" \
  --project="${PROJECT_ID}" \
  --role="roles/iam.workloadIdentityUser" \
  --member="${WIF_MEMBER}" \
  --condition=None >/dev/null

if ! gcloud artifacts repositories describe "${AR_REPO}" \
  --project="${PROJECT_ID}" \
  --location="${REGION}" >/dev/null 2>&1; then
  gcloud artifacts repositories create "${AR_REPO}" \
    --project="${PROJECT_ID}" \
    --repository-format=docker \
    --location="${REGION}" \
    --description="Cloud Run source deploy images"
fi

POLICY_FILE="$(mktemp)"
cat > "${POLICY_FILE}" <<'JSON'
[
  {
    "name": "keep-recent-2",
    "action": {"type": "KEEP"},
    "mostRecentVersions": {"keepCount": 2}
  },
  {
    "name": "delete-old-versions",
    "action": {"type": "DELETE"},
    "condition": {"tagState": "ANY", "olderThan": "7d"}
  }
]
JSON
gcloud artifacts repositories set-cleanup-policies "${AR_REPO}" \
  --project="${PROJECT_ID}" \
  --location="${REGION}" \
  --no-dry-run \
  --policy="${POLICY_FILE}" >/dev/null
rm -f "${POLICY_FILE}"

WIF_PROVIDER="projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL_ID}/providers/${PROVIDER_ID}"

echo ""
echo "=== Workload Identity Federation pronto! ==="
echo "Configure estes Secrets/Variables no GitHub (${GITHUB_REPO}):"
echo ""
echo "gh secret set GCP_WORKLOAD_IDENTITY_PROVIDER --repo ${GITHUB_REPO} --body \"${WIF_PROVIDER}\""
echo "gh secret set GCP_SERVICE_ACCOUNT --repo ${GITHUB_REPO} --body \"${SA_EMAIL}\""
echo "gh variable set ENABLE_CLOUDRUN_AUTO_DEPLOY --repo ${GITHUB_REPO} --body \"true\""
echo "gh variable set GCP_CLOUDRUN_REGION --repo ${GITHUB_REPO} --body \"${REGION}\""
echo "gh variable set GCP_CLOUDRUN_SERVICE --repo ${GITHUB_REPO} --body \"${SERVICE_NAME}\""

if [ "${APPLY_GH}" -eq 1 ]; then
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    echo ""
    echo "==> Aplicando secrets e variables automaticamente via gh..."
    gh secret set GCP_WORKLOAD_IDENTITY_PROVIDER --repo "${GITHUB_REPO}" --body "${WIF_PROVIDER}"
    gh secret set GCP_SERVICE_ACCOUNT --repo "${GITHUB_REPO}" --body "${SA_EMAIL}"
    gh variable set ENABLE_CLOUDRUN_AUTO_DEPLOY --repo "${GITHUB_REPO}" --body "true"
    gh variable set GCP_CLOUDRUN_REGION --repo "${GITHUB_REPO}" --body "${REGION}"
    gh variable set GCP_CLOUDRUN_SERVICE --repo "${GITHUB_REPO}" --body "${SERVICE_NAME}"
    echo "Concluído!"
  else
    echo "ERRO: --apply-gh informado, mas 'gh' não está instalado/autenticado neste ambiente." >&2
    exit 1
  fi
fi
