FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY medibot_app/ medibot_app/
COPY data/demo_sources.json data/demo_sources.json
COPY data/gale_source.json data/gale_source.json
COPY .streamlit/config.toml .streamlit/config.toml
RUN mkdir -p /app/data/private /app/vectorstore \
 && useradd --create-home appuser \
 && chown -R appuser:appuser /app/data/private /app/vectorstore
USER appuser
EXPOSE 8501
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=3)" || exit 1
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
