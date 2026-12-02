FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 CONSUMERSIM_HOST=0.0.0.0 CONSUMERSIM_PORT=8502
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . ./
EXPOSE 8502
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8502/api/health',timeout=3)" || exit 1
CMD ["python", "run_web.py"]
