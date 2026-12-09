# Image de l'interface Gradio : requirements-app.txt seulement (Gradio n'entre pas dans l'image de l'API).
FROM python:3.11-slim

# GRADIO_ANALYTICS_ENABLED : pas de statistiques d'usage envoyées par Gradio
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 GRADIO_ANALYTICS_ENABLED=False
WORKDIR /app

COPY requirements.txt requirements-app.txt ./
RUN pip install -r requirements-app.txt

RUN useradd --create-home app
COPY src ./src
USER app

EXPOSE 7860
CMD ["python", "-m", "src.app.main"]
