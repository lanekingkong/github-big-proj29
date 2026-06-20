# ─── Build Stage ───────────────────────────────────────────────────────
FROM python:3.12-slim-bookworm AS builder

WORKDIR /build

# Install build dependencies
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# Copy project files
COPY pyproject.toml README.md ./
COPY src/ ./src/

# Build wheel
RUN pip wheel --no-deps --wheel-dir /wheels .


# ─── Runtime Stage ─────────────────────────────────────────────────────
FROM python:3.12-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="SkillForge"
LABEL org.opencontainers.image.description="Enterprise AI Skill Asset Management Platform"
LABEL org.opencontainers.image.version="0.1.0"
LABEL org.opencontainers.image.authors="SkillForge Team"

# Create non-root user
RUN groupadd -r skillforge && useradd -r -g skillforge -d /app skillforge

# Install runtime dependencies
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy wheels and install
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/*.whl \
    && rm -rf /wheels

# Create data directory
RUN mkdir -p /data /skills && chown -R skillforge:skillforge /app /data /skills

# Copy entrypoint
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

USER skillforge

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "skillforge.api:app", "--host", "0.0.0.0", "--port", "8000"]
