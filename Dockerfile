# One service serves the built web app and API. Build from the repository root.
FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY chess-frontend/package*.json ./
RUN npm ci
COPY chess-frontend/ ./
ARG VITE_API_BASE_URL=
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

FROM python:3.14-slim-trixie AS engine
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /engine
# Generic x86-64/SSE2, no AVX2 or BMI2 requirement. Immutable content is checked.
RUN curl --fail --location --retry 3 \
    https://github.com/official-stockfish/Stockfish/releases/download/sf_18/stockfish-ubuntu-x86-64.tar \
    --output stockfish.tar \
    && echo "5c6f38b02a4da5f3ffe763f27da6c3e743eebefd92b50cb3661623b96696adff  stockfish.tar" | sha256sum -c - \
    && tar -xf stockfish.tar \
    && cp stockfish/stockfish-ubuntu-x86-64 /usr/local/bin/stockfish \
    && chmod 755 /usr/local/bin/stockfish \
    && printf 'uci\nisready\nquit\n' | stockfish > /engine/uci.txt \
    && grep -q uciok /engine/uci.txt && grep -q readyok /engine/uci.txt

FROM python:3.14-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    AURA_ENV=production AURA_DATA_DIR=/data \
    STOCKFISH_PATH=/usr/local/bin/stockfish \
    STOCKFISH_THREADS=1 STOCKFISH_HASH_MB=32 \
    STOCKFISH_SEARCH_SECONDS=0.3 STOCKFISH_CONCURRENCY=1 \
    AURA_FRONTEND_DIR=/app/web
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=engine /usr/local/bin/stockfish /usr/local/bin/stockfish
COPY backend/ ./
COPY --from=web /web/dist /app/web
COPY third_party/stockfish /app/third_party/stockfish
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/health',timeout=4)"
CMD ["python", "start.py"]
