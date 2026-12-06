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

## 2. Official MCP Registry (`registry.modelcontextprotocol.io`)

Depois que a versão correspondente de `direitos-br` estiver pública no PyPI:

1. Instale a CLI oficial [`mcp-publisher`](https://github.com/modelcontextprotocol/registry/releases) e autentique com sua conta GitHub (`vstiago`):

   ```bash
   mcp-publisher validate server.json
   mcp-publisher login github
   mcp-publisher publish
   ```

2. Verifique a listagem publicada em:

   ```bash
   curl -sS "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.vstiago/direitos-br" | jq .
   ```

---

## 3. Diretórios Adicionais (Smithery & Glama)

- **Smithery (`smithery.ai`):** Conecte o repositório `vstiago/direitos-br`; o projeto já inclui `Dockerfile`, `server.json` e `direitos-br-mcp` (`stdio`) + `/mcp` (Streamable HTTP).
- **Glama (`glama.ai/mcp/servers`):** Submeta `https://github.com/vstiago/direitos-br` apontando para o entrypoint `uvx direitos-br serve` e as 39 ferramentas base somente leitura Zero-PII (ou 41 com `direitos-br[saude-dados]`).
