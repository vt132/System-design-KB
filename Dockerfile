# syntax=docker/dockerfile:1
# Read-only KB server image (docs/05 §5.5, docs/10 M4-5).
# Local deployment: `docker compose up --build`  →  http://127.0.0.1:8080/healthz

ARG PYTHON_IMAGE=python:3.12-slim-trixie

# ---------------------------------------------------------------- builder
FROM ${PYTHON_IMAGE} AS builder
ARG UV_VERSION=0.13.12
RUN pip install --no-cache-dir --root-user-action=ignore --disable-pip-version-check "uv==${UV_VERSION}"

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /build

# 1) Dependencies only (cached while pyproject.toml / uv.lock are unchanged).
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --extra server --no-install-project

# 2) The project itself, installed non-editable so the runtime needs no source tree.
COPY README.md LICENSE LICENSE-CONTENT ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --extra server --no-editable

# 3) Validate the KB and bake the read-only index into the image (fails the build on any error).
COPY kb ./kb
RUN /opt/venv/bin/kb build --kb kb --out /opt/kb

# ---------------------------------------------------------------- runtime
FROM ${PYTHON_IMAGE} AS runtime
ARG KB_BUILD_ID=dev
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KB_BUILD_ID=${KB_BUILD_ID} \
    KB_INDEX=/opt/kb/kb.sqlite

RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin kb
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/kb /opt/kb

USER kb
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).status != 200)"]
CMD ["kb", "serve", "--host", "0.0.0.0", "--port", "8080"]
