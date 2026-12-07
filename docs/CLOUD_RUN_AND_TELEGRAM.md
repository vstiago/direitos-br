# Runbook: Google Cloud Run (`v0.9.0+`), WIF & Bot Telegram Zero-PII

Guia operacional para manter o servidor remoto do **direitos-br** sincronizado no Google Cloud Run com custo zero dentro da cota gratuita (`--min-instances=0`, escala automática limitada) e opcionalmente conectar um bot gratuito do Telegram (`@BotFather`).

---

## 1. Redeploy Seguro no Google Cloud Run

O script [deploy/cloudrun-deploy.sh](../deploy/cloudrun-deploy.sh) implanta direto do código-fonte com escala a zero, proteção de recursos, `--update-env-vars` (preservando `TELEGRAM_BOT_TOKEN` e `TELEGRAM_WEBHOOK_SECRET` entre redeploys) e limpeza automática de revisões/imagens antigas via [deploy/cloudrun-cleanup.sh](../deploy/cloudrun-cleanup.sh) (`KEEP_REVISIONS=3`, `KEEP_IMAGES=2`; defina `SKIP_CLEANUP=1` para pular):

```bash
./deploy/cloudrun-deploy.sh direitos-br southamerica-east1
```

Flags de proteção configuradas por padrão:
- `--min-instances 0`: escala a zero quando ocioso (R$ 0 em períodos sem tráfego).
- `--max-instances 2` e `--concurrency 80`: teto conservador (até 160 requisições simultâneas) reduzindo risco de faturamento inesperado em picos abusivos.
- `--memory 256Mi --cpu 1`: reduz consumo de vCPU-segundo/GiB-segundo na cota gratuita (até 2 milhões de requisições/mês no Free Tier do Cloud Run e 0,5 GB no Artifact Registry com limpeza automática).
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

# Conferir as 39 ferramentas MCP base (ou 41 com catálogo saude-dados) no endpoint Streamable HTTP (/mcp)
curl -sS -X POST "<CLOUD_RUN_URL>/mcp" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

---

## 2. Automação Periódica e Limpeza via Workload Identity Federation (GitHub Actions)

O workflow [`.github/workflows/cloudrun.yml`](../.github/workflows/cloudrun.yml) usa o ambiente GitHub `cloudrun` (restrito à branch `main` e tags `v*`) e faz o redeploy automático a cada nova tag `v*` e mensalmente no dia 6 (`07:00 UTC`), verificando `/health` e removendo revisões antigas (`KEEP_REVISIONS=3`) e imagens antigas no Artifact Registry (`KEEP_IMAGES=2`), sem armazenar chaves JSON de longa duração:

1. No Google Cloud Shell (ou com `gcloud` autenticado), execute o script idempotente [deploy/cloudrun-setup-wif.sh](../deploy/cloudrun-setup-wif.sh):

   ```bash
   ./deploy/cloudrun-setup-wif.sh <SEU_GCP_PROJECT_ID> southamerica-east1 direitos-br
   # Ou adicione --apply-gh se estiver rodando em máquina com `gh` autenticado
   ```

   Ele habilita as APIs, cria o *Workload Identity Pool & Provider* restrito ao repositório `vstiago/direitos-br` na branch `main` e tags `v*`, cria a *Service Account* com os papéis mínimos (`roles/run.developer`, `roles/iam.serviceAccountUser`, `roles/cloudbuild.builds.editor`, `roles/artifactregistry.repoAdmin`, `roles/storage.admin`, `roles/logging.logWriter`) e aplica política nativa de limpeza (`keep-recent-2` + remoção após 7 dias) no repositório `cloud-run-source-deploy`.
2. Cadastre os dois *Repository Secrets* impressos pelo script no GitHub e habilite o auto-deploy:
   - `Secrets`: `GCP_WORKLOAD_IDENTITY_PROVIDER` e `GCP_SERVICE_ACCOUNT`
   - `Variable`: `ENABLE_CLOUDRUN_AUTO_DEPLOY = true` (junto com `GCP_CLOUDRUN_REGION = southamerica-east1` e `GCP_CLOUDRUN_SERVICE = direitos-br`).
3. Você também pode disparar **Deploy & Maintain Google Cloud Run** manualmente em **Actions -> workflow_dispatch**.

### Catálogo Saúde Opt-in (`saude-dados`, 512Mi)

Por padrão, o Cloud Run permanece enxuto (`256Mi`, `--source .`, sem o banco SQLite de ANVISA/CNES). Quando quiser ativar `consultar_genericos_anvisa`, `buscar_unidades_sus_cnes` (`41` ferramentas MCP) e `/api/v1/saude/{anvisa,cnes}/*` na nuvem:

- **Via GitHub Actions:** defina a variável de repositório `CLOUDRUN_ENABLE_SAUDE_CATALOG = true` (e opcionalmente `CLOUDRUN_SAUDE_DATA_TAG = data-saude-YYYY-MM`) ou escolha `enable_saude_catalog = true` no `workflow_dispatch`. O workflow passa a compilar a imagem com [deploy/cloudbuild.yaml](../deploy/cloudbuild.yaml) (`INSTALL_SAUDE_DADOS=1`), fazer o deploy com `--memory=512Mi` (`--max-instances=2`), definir `DIREITOS_BR_DATA_DIR=/app/data` e verificar `saude_catalog_available == true` em `/health`.
- **Via CLI / Docker local:**
  ```bash
  # Com catálogo Saúde via script Cloud Run
  ENABLE_SAUDE_CATALOG=1 ./deploy/cloudrun-deploy.sh direitos-br southamerica-east1

  # Ou direto com Docker
  docker build --build-arg INSTALL_SAUDE_DADOS=1 -t direitos-br-saude .
  docker run --rm -p 8080:8080 direitos-br-saude
  ```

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

   *(A partir da versão com auto-sync, cada inicialização do servidor no Cloud Run sincroniza automaticamente o menu `/` via `setMyCommands` quando `TELEGRAM_BOT_TOKEN` está definido — para desativar, defina `TELEGRAM_SYNC_COMMANDS_ON_STARTUP=false`. Para atualizar apenas a lista de comandos `/` manualmente sem alterar o webhook nem o segredo, use `uv run direitos-br telegram set-commands`.)*

5. Teste enviando `/start`, `/privacidade`, `/salario` (ou `/irrf`) e `/rescisao` no chat privado com o bot (grupos são ignorados automaticamente por política Zero-PII).

### Alternativa 100% Local (Sem Webhook)

Se preferir rodar localmente sem expor URL pública:

```bash
export TELEGRAM_BOT_TOKEN="<SEU_TOKEN>"
uv run direitos-br telegram poll
```
