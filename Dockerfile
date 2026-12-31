# Build the static frontend from its lockfile.
FROM node:22-bookworm-slim AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
RUN npm run build

# The final image needs only Python, the backend and the compiled frontend.
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AUTOBLUEPRINT_FRONTEND_DIR=/app/frontend-dist \
    PORT=8000

WORKDIR /app

COPY backend/requirements.txt backend/constraints.txt ./backend/
RUN python -m pip install --no-cache-dir -r backend/requirements.txt -c backend/constraints.txt \
    && python -m pip check

COPY backend ./backend
COPY --from=frontend-build /frontend/dist ./frontend-dist

# Run the web service without root or privileged Linux capabilities.
USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/healthz', timeout=2).close()"]

CMD ["sh", "-c", "exec python -m uvicorn backend.main:app --host 0.0.0.0 --port \"$PORT\""]
