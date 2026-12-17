FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements-runtime.txt constraints-docker.txt .
RUN pip install --no-cache-dir -c constraints-docker.txt -r requirements-runtime.txt && useradd --create-home --uid 10001 appuser
COPY requirements-auth.txt .
RUN pip install --no-cache-dir -c constraints-docker.txt -r requirements-auth.txt
ARG TELCO_PRODUCTION_SECURITY=0
COPY deploy/production/requirements-api-security.txt ./requirements-production-security.txt
RUN if [ "$TELCO_PRODUCTION_SECURITY" = "1" ]; then pip install --no-cache-dir -r requirements-production-security.txt -c constraints-docker.txt; fi
COPY src ./src
COPY api ./api
COPY branding ./branding
COPY examples/csv/clients_test_valides.csv ./examples/csv/clients_test_valides.csv
COPY migrations ./migrations
COPY alembic.ini .
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3)" || exit 1
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
