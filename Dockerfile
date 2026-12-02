# Backend image (FastAPI + AI modules).
# Build with the lightweight demo requirements by default; pass
#   --build-arg REQUIREMENTS=requirements.txt
# to include PyTorch, Transformers and sentence-transformers.
FROM python:3.12-slim

ARG REQUIREMENTS=requirements-demo.txt
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv/emotitrack

COPY requirements.txt requirements-demo.txt ./
RUN pip install --upgrade pip && pip install -r ${REQUIREMENTS}

COPY ai ./ai
COPY analytics ./analytics
COPY emotion ./emotion
COPY triggers ./triggers
COPY rag ./rag
COPY evaluation ./evaluation
COPY data ./data
COPY backend ./backend
COPY pytest.ini ./

RUN useradd --create-home --uid 1000 appuser && mkdir -p /data && chown -R appuser /srv/emotitrack /data
USER appuser

WORKDIR /srv/emotitrack/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
