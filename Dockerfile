FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
# Dependency layers first, source last: until a source file changes the
# install layer stays cached and every build reuses the resolved deps.
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv export --frozen --no-dev --no-emit-project -o /tmp/requirements.txt \
    && uv pip install --system --require-hashes -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt
COPY mcp_server_odoo/ mcp_server_odoo/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --no-deps .

FROM python:3.12-slim-bookworm

RUN useradd -m -u 1000 mcp

COPY --from=builder --chown=mcp:mcp /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder --chown=mcp:mcp /usr/local/bin/odoomcp /usr/local/bin/

ENV PYTHONUNBUFFERED=1

LABEL org.opencontainers.image.title="odoomcp"
LABEL org.opencontainers.image.description="MCP Server for Odoo ERP — connect AI assistants to Odoo via XML-RPC"
LABEL org.opencontainers.image.url="https://github.com/Pacoaldev/OdooMCP"
LABEL org.opencontainers.image.source="https://github.com/Pacoaldev/OdooMCP"
LABEL org.opencontainers.image.licenses="MIT"

USER mcp

ENTRYPOINT ["odoomcp"]
