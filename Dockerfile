# Image de l'API. Légère par défaut (mocks, comme la CI) ; ML=1 installe requirements-ml.txt (torch...).
# Ni données, ni index, ni modèles dans l'image : ils arrivent par les volumes de docker-compose.yml.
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
USER app

EXPOSE 8000
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
