# Image de l'API, qui sert aussi l'interface React (frontend/dist sur /). Deux étapes : Node construit
# l'interface, puis l'image Python n'en copie que dist (ni Node ni node_modules dans l'image finale).
# Légère par défaut (mocks, comme la CI) ; ML=1 installe requirements-ml.txt (torch...).
# Ni données, ni index, ni modèles dans l'image : ils arrivent par les volumes de docker-compose.yml.

# Étape 1 : interface React (Vite 8 demande Node >= 22.12)
FROM node:22-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

# Étape 2 : API
FROM python:3.11-slim

ARG ML=0
# Roues PyTorch de l'image ML : CPU par défaut ; docker-compose.gpu.yml fournit l'index CUDA.
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/hf
WORKDIR /app

COPY requirements.txt requirements-ml.txt ./
RUN if [ "$ML" = "1" ]; then \
        pip install --extra-index-url "$TORCH_INDEX_URL" -r requirements-ml.txt; \
    else \
        pip install -r requirements.txt; \
    fi

# /index et /hf : points de montage des volumes, accessibles à l'utilisateur non-root
RUN useradd --create-home app && mkdir /index /hf && chown app /index /hf
COPY src ./src
COPY --from=frontend /frontend/dist ./frontend/dist
USER app

EXPOSE 8000
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
