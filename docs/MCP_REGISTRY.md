# Publicação no PyPI, Official MCP Registry, Smithery & Glama

Guia rápido para concluir a publicação única nos diretórios públicos após o envio de uma tag `v*` no GitHub.

---

## 1. PyPI via OIDC Trusted Publishing (Sem Segredos Longos)

O workflow [`.github/workflows/publish.yml`](../.github/workflows/publish.yml) cria automaticamente os pacotes (`sdist` + `wheel`) e a GitHub Release ao receber uma tag `v*`. Para habilitar também a publicação automática no PyPI:

1. No [PyPI](https://pypi.org/manage/account/publishing/), crie um **Pending Trusted Publisher** com:
   - **PyPI Project Name:** `direitos-br`
   - **Owner:** `vstiago`
   - **Repository name:** `direitos-br`
   - **Workflow name:** `publish.yml`
   - **Environment name:** `pypi`
2. No repositório GitHub (`Settings -> Environments`), o ambiente `pypi` e a variável `ENABLE_PYPI_PUBLISH = true` já estão pré-configurados; após cadastrar o *Pending Trusted Publisher* no PyPI, toda tag `v*` publicará automaticamente (ou dispare **Publish Package & GitHub Release -> workflow_dispatch** marcando `publish_pypi = true` para publicar uma versão existente).

> O marcador `<!-- mcp-name: io.github.vstiago/direitos-br -->` já está incorporado no `README.md` empacotado para verificação automática do Official MCP Registry.

---

## 2. Official MCP Registry (`registry.modelcontextprotocol.io`) — Automático via OIDC

A cada nova tag `v*` (quando `ENABLE_PYPI_PUBLISH = true` e `ENABLE_MCP_REGISTRY_PUBLISH != 'false'`, ou sob demanda via `workflow_dispatch` marcando `publish_mcp_registry = true`), o job `publish-mcp-registry` em [`.github/workflows/publish.yml`](../.github/workflows/publish.yml):

1. Aguarda a visibilidade do pacote recém-publicado no PyPI (incluindo o marcador `<!-- mcp-name: io.github.vstiago/direitos-br -->` no `README.md`).
2. Baixa `mcp-publisher` (`v1.8.23`) e verifica sua assinatura criptográfica Sigstore via `cosign verify-blob`.
3. Valida [`server.json`](../server.json) (que expõe tanto o pacote PyPI `stdio` via `uvx` quanto o endpoint remoto `streamable-http` no Google Cloud Run em `"remotes"`).
4. Autentica com `./mcp-publisher login github-oidc` (`id-token: write`, sem tokens persistentes) e executa `./mcp-publisher publish`.
5. Confirma a publicação na API oficial:

   ```bash
   curl -sS "https://registry.modelcontextprotocol.io/v0.1/servers/io.github.vstiago%2Fdireitos-br/versions/latest" | jq .
   ```

Para validação ou republicação manual local:

```bash
mcp-publisher validate server.json
mcp-publisher login github
mcp-publisher publish
```

---

## 3. Diretórios Adicionais (Glama, Smithery & `awesome-mcp-brasil`)

- **Glama (`glama.ai/mcp/servers`):** O repositório inclui [`glama.json`](../glama.json) na raiz (`"maintainers": ["vstiago"]`) para reivindicação de autoria e controle da listagem sincronizada a partir do Official MCP Registry (`uvx direitos-br serve` / `streamable-http` `/mcp`).
- **Smithery (`smithery.ai`):** Diretório compatível com [`server.json`](../server.json) e [`Dockerfile`](../Dockerfile), apontando para o pacote PyPI (`direitos-br`) e para o endpoint remoto `https://direitos-br-osrkci2akq-rj.a.run.app/mcp`.
- **`awesome-mcp-brasil`:** Submissão preparada via PR em [`ciro-maciel/awesome-mcp-brasil`](https://github.com/ciro-maciel/awesome-mcp-brasil).
