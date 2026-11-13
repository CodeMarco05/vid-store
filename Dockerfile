# vidstore container: the web UI by default (`vidstore serve`), any CLI command on request.
#   docker build -t vidstore .
#   docker run --rm -p 127.0.0.1:3000:3000 vidstore              # web UI on http://localhost:3000
#   docker run --rm -v "$PWD:/data" -w /data vidstore encode in.zip out.mp4
# Spec: docs/specs/10-container.md

# --- build stage: resolve exactly what uv.lock says into a virtual environment -------------
FROM python:3.13-slim AS build

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

RUN pip install "uv==0.11.14"

WORKDIR /src
# dependencies first: this layer stays cached as long as uv.lock does not change
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

# --- runtime stage: only the virtual environment, no build tools, no sources --------------
FROM python:3.13-slim

LABEL org.opencontainers.image.title="vidstore" \
      org.opencontainers.image.description="Store any file as an mp4 video of pixel grids and restore it." \
      org.opencontainers.image.licenses="see project; bundles Courier Prime (SIL OFL 1.1)"

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin vidstore
COPY --from=build /app/.venv /app/.venv

ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

USER vidstore
WORKDIR /home/vidstore
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/api/presets', timeout=4)"]

ENTRYPOINT ["vidstore"]
# inside the container the server must listen on all interfaces; publish the port on
# 127.0.0.1 only (see compose.yaml) to keep it local
CMD ["serve", "--host", "0.0.0.0", "--port", "3000"]
