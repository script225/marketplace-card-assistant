# One image, two Cloud Run services:
#   web app     docker run -p 8080:8080 IMAGE                       (python -m cloud.app)
#   MCP tools   docker run -p 8081:8080 IMAGE python -m cloud.mcp_server
# Cloud Run sets PORT; both entry points read it. See docs/deployment.md.
FROM python:3.14-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8080

RUN useradd --create-home --uid 10001 app
WORKDIR /app

# Dependencies first, so a code change doesn't reinstall them.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY --chown=app:app . .
USER app

# Build the red-flag index and download Chroma's embedding model now, so the first
# request doesn't wait for it (and the build fails if retrieval is broken).
RUN python -c "from src.agents.merchant import RedFlagIndex; from src.config import load_config; \
from src.pipeline import load_data; cfg = load_config(); \
ix = RedFlagIndex(load_data(cfg).red_flags, cfg); \
assert ix.retrieve('shipping only, pay with friends and family', []), 'Chroma retrieval failed'"

EXPOSE 8080
CMD ["python", "-m", "cloud.app"]
