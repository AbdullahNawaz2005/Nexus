# Nexus: one container serving the built frontend and the simulation API.
# Recorded-video inference is left out: it needs more memory than small hosts have.
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_TRAFFIC_API_URL=/api/v1
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
# SUMO's binaries link to X11 and GL even when they run without a window.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 libexpat1 libgl1 libx11-6 libxext6 libxrender1 \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt eclipse-sumo==1.28.0 sumo-data==1.28.0
ENV SUMO_HOME=/usr/local/lib/python3.12/site-packages/sumo
# Prefer the native binaries over pip's Python launchers so jobs own the real process.
ENV PATH=$SUMO_HOME/bin:$PATH
RUN ! ldd $SUMO_HOME/bin/sumo $SUMO_HOME/bin/netconvert | grep 'not found' \
    && sumo --version && netconvert --version
COPY backend/backend ./backend
COPY --from=web /web/dist ./static
ENV TRAFFIC_STATIC_DIR=/app/static TRAFFIC_VISION_ENABLED=0 PYTHONUNBUFFERED=1
RUN useradd --create-home nexus
USER nexus
# Jobs live in process memory, so keep a single worker.
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
