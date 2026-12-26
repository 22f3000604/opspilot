FROM node:22-bookworm-slim AS ui
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m opspilot && install -d -o opspilot -g opspilot /sandbox
COPY backend/ ./
COPY --from=ui /frontend/dist /srv/frontend/dist
USER opspilot
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
