# Image construite depuis la racine du dépôt (contexte « . ») pour embarquer aussi l'interface :
#   docker build -f backend/Dockerfile .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Torch en version CPU, installé avant le reste : sinon pip tire la version CUDA et ses Go de dépendances
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/scripts ./scripts
COPY frontend /frontend

ENV FRONTEND_DIR=/frontend DATA_DIR=/data/raw
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
