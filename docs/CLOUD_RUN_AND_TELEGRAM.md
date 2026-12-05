# Runbook: Google Cloud Run (`v0.9.0+`), WIF & Bot Telegram Zero-PII

Guia operacional para manter o servidor remoto do **direitos-br** sincronizado no Google Cloud Run com custo zero dentro da cota gratuita (`--min-instances=0`, escala automática limitada) e opcionalmente conectar um bot gratuito do Telegram (`@BotFather`).

---

## 1. Redeploy Seguro no Google Cloud Run

O script [deploy/cloudrun-deploy.sh](../deploy/cloudrun-deploy.sh) implanta direto do código-fonte com escala a zero, proteção de recursos e `--update-env-vars` (preservando `TELEGRAM_BOT_TOKEN` e `TELEGRAM_WEBHOOK_SECRET` entre redeploys):

```bash
./deploy/cloudrun-deploy.sh direitos-br southamerica-east1
```

Flags de proteção configuradas por padrão:
- `--min-instances 0`: escala a zero quando ocioso (R$ 0 em períodos sem tráfego).
- `--max-instances 10` e `--concurrency 80`: impede picos inesperados.
- `--memory 256Mi --cpu 1`: reduz consumo de vCPU-segundo/GiB-segundo na cota gratuita (até 2 milhões de requisições/mês no Free Tier do Cloud Run).
- Configure também um **Orçamento e Alerta de Faturamento (Budgets & Alerts)** de R$ 1,00 no Console de Faturamento do Google Cloud para receber notificação antecipada caso haja tráfego atípico.

### Verificação Pós-Deploy

Substitua `<CLOUD_RUN_URL>` pela URL ativa do serviço (ex.: `https://direitos-br-<hash>.southamerica-east1.run.app`):

```bash
curl -sS "<CLOUD_RUN_URL>/health"
curl -sS "<CLOUD_RUN_URL>/openapi.json" | jq '.openapi, .info.version, (.paths | keys)'
curl -sSI "<CLOUD_RUN_URL>/docs"
curl -sSI "<CLOUD_RUN_URL>/llms.txt"

curl -sS -X POST "<CLOUD_RUN_URL>/api/v1/salario-liquido?data_referencia=2026-10-15" \
  -H "Content-Type: application/json" \
  -d '{"salario_bruto":"5000.00"}'

# Conferir as 20 ferramentas MCP no endpoint Streamable HTTP (/mcp)
curl -sS -X POST "<CLOUD_RUN_URL>/mcp" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

---

## 2. Automação Opcional via Workload Identity Federation (GitHub Actions)

O workflow manual [`.github/workflows/cloudrun.yml`](../.github/workflows/cloudrun.yml) permite redeploy em 1 clique pela aba **Actions** sem armazenar chaves JSON de longa duração:

1. No Google Cloud IAM, crie um *Workload Identity Pool & Provider* restrito ao repositório `vstiago/direitos-br`.
2. Conceda à *Service Account* apenas os papéis mínimos necessários (`roles/run.developer`, `roles/iam.serviceAccountUser`, `roles/cloudbuild.builds.editor` / `roles/artifactregistry.writer` para `--source .`).
3. Cadastre dois *Repository Secrets* no GitHub:
   - `GCP_WORKLOAD_IDENTITY_PROVIDER`
   - `GCP_SERVICE_ACCOUNT`
4. Dispare **Deploy to Google Cloud Run (Manual)** em **Actions -> workflow_dispatch**.

---

## 3. Ativação do Bot Telegram Zero-PII (Webhook no Cloud Run)

O módulo `ChatEngine` usa apenas memória volátil (HMAC-SHA256 efêmero + TTL de 15 min + bloqueio automático de CPF/NIS/e-mail/nome).

1. No Telegram, fale com `@BotFather`, execute `/newbot` e copie o `TELEGRAM_BOT_TOKEN`.
2. Gere um segredo aleatório para o cabeçalho `X-Telegram-Bot-Api-Secret-Token`:

   ```bash
   TELEGRAM_WEBHOOK_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
   ```

3. Atualize as variáveis de ambiente do serviço no Cloud Run:

   ```bash
   gcloud run services update direitos-br \
     --region southamerica-east1 \
     --update-env-vars "TELEGRAM_BOT_TOKEN=<SEU_TOKEN>,TELEGRAM_WEBHOOK_SECRET=${TELEGRAM_WEBHOOK_SECRET}"
   ```

   *(Recomendado em produção usar Secret Manager com `--set-secrets` para evitar expor tokens na linha de comando.)*

4. Registre o webhook no Telegram usando a CLI do projeto:

   ```bash
   TELEGRAM_BOT_TOKEN="<SEU_TOKEN>" \
   TELEGRAM_WEBHOOK_SECRET="${TELEGRAM_WEBHOOK_SECRET}" \
   uv run direitos-br telegram set-webhook --url "<CLOUD_RUN_URL>/webhooks/telegram"
   ```

5. Teste enviando `/start`, `/privacidade`, `/salario` (ou `/irrf`) e `/rescisao` no chat privado com o bot (grupos são ignorados automaticamente por política Zero-PII).

### Alternativa 100% Local (Sem Webhook)

Se preferir rodar localmente sem expor URL pública:

```bash
export TELEGRAM_BOT_TOKEN="<SEU_TOKEN>"
uv run direitos-br telegram poll
```
