FROM node:22-alpine AS build
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 SENTINEL_STATIC=/app/frontend/dist SENTINEL_DB=/app/data/audit.sqlite3
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY scripts ./scripts
COPY --from=build /ui/dist ./frontend/dist
RUN useradd -m -u 10001 sentinel && mkdir /app/data && chown -R sentinel:sentinel /app
USER sentinel
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
