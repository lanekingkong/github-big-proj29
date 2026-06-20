#!/bin/bash
set -e

echo "=== SkillForge Docker Entrypoint ==="

# Wait for PostgreSQL
if [ -n "${SKILLFORGE_DATABASE_URL}" ]; then
    echo "Waiting for database..."
    until curl -s "${SKILLFORGE_DATABASE_URL%/*}" > /dev/null 2>&1; do
        sleep 1
    done
    echo "Database ready"
fi

# Run database migrations
echo "Running database migrations..."
python -m alembic upgrade head || echo "Migration skipped (no alembic config)"

# Register skills from /skills directory
if [ -d "/skills" ] && [ "$(ls -A /skills)" ]; then
    echo "Registering skills from /skills..."
    for f in /skills/*.yaml /skills/*.yml; do
        if [ -f "$f" ]; then
            echo "  Registering: $f"
            python -m skillforge.cli skills register "$f" || true
        fi
    done
fi

exec "$@"
