#!/usr/bin/env bash
set -euo pipefail

# Remove revisões antigas do Cloud Run e imagens Docker antigas no Artifact Registry,
# preservando revisões ativas em tráfego, as N revisões mais recentes e as M imagens mais recentes.
# Uso:
#   ./deploy/cloudrun-cleanup.sh [SERVICE_NAME] [REGION] [KEEP_REVISIONS] [KEEP_IMAGES] [--dry-run]

DRY_RUN=0
POSITIONAL=()
for arg in "$@"; do
  if [ "${arg}" = "--dry-run" ]; then
    DRY_RUN=1
  else
    POSITIONAL+=("${arg}")
  fi
done

SERVICE_NAME="${POSITIONAL[0]:-direitos-br}"
REGION="${POSITIONAL[1]:-southamerica-east1}"
KEEP_REVISIONS="${POSITIONAL[2]:-3}"
KEEP_IMAGES="${POSITIONAL[3]:-2}"

if [ "${KEEP_REVISIONS}" -lt 1 ] || [ "${KEEP_IMAGES}" -lt 1 ]; then
  echo "ERRO: KEEP_REVISIONS e KEEP_IMAGES devem ser >= 1." >&2
  exit 1
fi

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"
if [ -z "${PROJECT_ID}" ] || [ "${PROJECT_ID}" = "(unset)" ]; then
  echo "ERRO: Projeto GCP não definido. Execute 'gcloud config set project <PROJECT_ID>'." >&2
  exit 1
fi

SERVICE_JSON=""
if ! SERVICE_JSON="$(gcloud run services describe "${SERVICE_NAME}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --format=json 2>/dev/null)"; then
  echo "Aviso: serviço Cloud Run '${SERVICE_NAME}' em '${REGION}' ainda não existe; nada para limpar."
  exit 0
fi

REVISIONS_JSON="$(gcloud run revisions list \
  --project="${PROJECT_ID}" \
  --service="${SERVICE_NAME}" \
  --region="${REGION}" \
  --format=json)"

IMAGE_REPO_PATH="${REGION}-docker.pkg.dev/${PROJECT_ID}/cloud-run-source-deploy/${SERVICE_NAME}"
IMAGES_JSON="[]"
if ! IMAGES_JSON="$(gcloud artifacts docker images list "${IMAGE_REPO_PATH}" \
  --project="${PROJECT_ID}" \
  --include-tags \
  --format=json 2>/dev/null)"; then
  echo "Aviso: repositório Artifact Registry '${IMAGE_REPO_PATH}' não encontrado; pulando limpeza de imagens."
  IMAGES_JSON="[]"
fi

export SERVICE_JSON REVISIONS_JSON IMAGES_JSON KEEP_REVISIONS KEEP_IMAGES

PLAN_JSON="$(python3 - <<'PY'
import json
import os
import re

service = json.loads(os.environ["SERVICE_JSON"])
revisions = json.loads(os.environ["REVISIONS_JSON"])
images = json.loads(os.environ["IMAGES_JSON"])
keep_revs = int(os.environ["KEEP_REVISIONS"])
keep_imgs = int(os.environ["KEEP_IMAGES"])

status = service.get("status", {})
active_revs = set()
latest_ready = status.get("latestReadyRevisionName")
if latest_ready:
    active_revs.add(latest_ready)
for tr in status.get("traffic", []):
    rev_name = tr.get("revisionName")
    if rev_name:
        active_revs.add(rev_name)

revisions_sorted = sorted(
    revisions,
    key=lambda r: (
        r.get("metadata", {}).get("creationTimestamp", ""),
        r.get("metadata", {}).get("name", ""),
    ),
    reverse=True,
)
kept_revs = {r.get("metadata", {}).get("name", "") for r in revisions_sorted[:keep_revs]} | active_revs

prune_revs = []
kept_digests = set()
digest_re = re.compile(r"@(sha256:[0-9a-f]{64})")
for r in revisions_sorted:
    name = r.get("metadata", {}).get("name", "")
    if not name:
        continue
    if name in kept_revs:
        for container in r.get("spec", {}).get("containers", []):
            match = digest_re.search(str(container.get("image", "")))
            if match:
                kept_digests.add(match.group(1))
    else:
        prune_revs.append(name)

def _digest_from_img(item: dict) -> str:
    ver = str(item.get("version") or "")
    if ver.startswith("sha256:"):
        return ver
    pkg = str(item.get("package") or "")
    m = digest_re.search(pkg)
    return m.group(1) if m else ver

images_sorted = sorted(
    images,
    key=lambda i: (i.get("updateTime") or i.get("createTime") or "", _digest_from_img(i)),
    reverse=True,
)
kept_img_digests = {_digest_from_img(i) for i in images_sorted[:keep_imgs]} | kept_digests
prune_images = []
seen_prune = set()
for item in images_sorted:
    digest = _digest_from_img(item)
    if not digest or digest in kept_img_digests or digest in seen_prune:
        continue
    seen_prune.add(digest)
    prune_images.append(digest)

print(json.dumps({
    "kept_revisions": sorted(r for r in kept_revs if r),
    "prune_revisions": prune_revs,
    "kept_digests": sorted(d for d in kept_img_digests if d),
    "prune_images": prune_images,
}))
PY
)"

echo "Cloud Run cleanup plan (${SERVICE_NAME} @ ${REGION}): ${PLAN_JSON}"

PRUNE_REVS="$(python3 -c 'import json, sys; print("\n".join(json.loads(sys.argv[1])["prune_revisions"]))' "${PLAN_JSON}")"
PRUNE_IMGS="$(python3 -c 'import json, sys; print("\n".join(json.loads(sys.argv[1])["prune_images"]))' "${PLAN_JSON}")"

if [ "${DRY_RUN}" -eq 1 ]; then
  echo "[dry-run] Nenhuma revisão ou imagem foi removida."
  exit 0
fi

for rev in ${PRUNE_REVS}; do
  echo "Removendo revisão antiga do Cloud Run: ${rev}"
  gcloud run revisions delete "${rev}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --quiet
done

for digest in ${PRUNE_IMGS}; do
  echo "Removendo imagem antiga no Artifact Registry: ${IMAGE_REPO_PATH}@${digest}"
  gcloud artifacts docker images delete "${IMAGE_REPO_PATH}@${digest}" \
    --project="${PROJECT_ID}" \
    --delete-tags \
    --quiet
done
