# Cloud deployment

The hosted demo runs the same four agents as the notebooks, as two Cloud Run services built from one image:

| Service | Command | Who can call it |
|---|---|---|
| `card-assistant` (web app) | `python -m cloud.app` (the image's default) | anyone, through the browser |
| `card-tools` (MCP server) | `python -m cloud.mcp_server` | only the web app's service account |

The web app gives each visitor their own chat (a cookie, `sid`) and holds the chats in memory, so it runs as a single instance. The agents call the pricing and scam tools on `card-tools` over MCP (streamable HTTP at `/mcp`), and each call carries a Google identity token. Buyer memory goes to Firestore.

Nothing below is deployed yet.

## Environment variables

| Variable | Service | What it does |
|---|---|---|
| `PORT` | both | Port to listen on. Cloud Run sets it; locally the web app defaults to 8080. |
| `MCP_URL` | web app | The MCP server, for example `https://card-tools-xxxx.run.app/mcp`. Unset: the agents call `src/tools` directly. |
| `FIRESTORE` | web app | `1`: buyer memory in Firestore (collection `buyer_profiles`). Unset: SQLite in `/tmp`, lost when the instance stops. |
| `DEMO_OFFLINE` | web app | `1`: the rule-based stand-ins, no LLM calls and no keys needed. |
| `GROQ_API_KEY` | web app | Turns on the microphone (Whisper) and spoken replies. From Secret Manager. |
| `VERTEX_API_KEY` or the key of the model in `config.yaml` | web app | The agents' LLM. From Secret Manager. |
| `DEMO_MAX_TURNS` | web app | Messages per visitor, New chat included (default 20). |
| `DEMO_MAX_VISITORS` | web app | Open chats at once (default 40); after that the page says the demo is full. |
| `MCP_HOST` | MCP server | Address to bind (default `0.0.0.0`). |

The demo never scrapes Marketplace live (`merchant.live` is off) and saves no chat summaries.

## Run both services locally

```bash
PORT=8081 uv run python -m cloud.mcp_server
# in a second terminal
MCP_URL=http://localhost:8081/mcp DEMO_OFFLINE=1 uv run python -m cloud.app
# open http://localhost:8080, health check at /healthz
```

Leave out `DEMO_OFFLINE=1` to use the LLM keys in `.env`. `tests/test_cloud_mcp.py` checks that the scores over MCP match the direct calls.

With Docker:

```bash
docker build -t card-assistant .
docker run --rm -p 8081:8080 card-assistant python -m cloud.mcp_server
docker run --rm -p 8080:8080 -e DEMO_OFFLINE=1 -e MCP_URL=http://host.docker.internal:8081/mcp card-assistant
```

## Google Cloud (to do)

Replace `PROJECT` and `REGION`.

1. **APIs:** `gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com firestore.googleapis.com secretmanager.googleapis.com`
2. **Image:** an Artifact Registry repository, then `gcloud builds submit --tag REGION-docker.pkg.dev/PROJECT/card/assistant`.
3. **Service accounts:** `card-web` (the web app: Firestore user, secret accessor) and `card-tools` (the MCP server: no roles).
4. **Firestore:** a Native-mode database, and a TTL policy on the `expires_at` field of `buyer_profiles` and its `queries` subcollection, so profiles go 30 days after their last use.
5. **Secrets:** the LLM key and `GROQ_API_KEY` in Secret Manager, mounted as environment variables.
6. **MCP server:** deploy with `--no-allow-unauthenticated`, `--service-account card-tools`, `--command python --args=-m,cloud.mcp_server`; give `card-web` the Run Invoker role on it.
7. **Web app:** deploy with `--allow-unauthenticated`, `--service-account card-web`, `--max-instances 1`, `--set-env-vars MCP_URL=...,FIRESTORE=1`, the secrets, and `--session-affinity`.
8. **Spending:** a budget alert on the project, and spend limits on the LLM and Groq accounts.
9. **CI:** a GitHub Actions workflow that builds and deploys on a push to `main`, signed in with Workload Identity Federation (no service-account key in GitHub).
