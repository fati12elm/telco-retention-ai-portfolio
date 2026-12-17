# syntax=docker/dockerfile:1
FROM nginx:1.30.9-trixie AS proxy
FROM python:3.11-slim-trixie
WORKDIR /app
ENV PYTHONPATH=/app PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MALLOC_ARENA_MAX=2
RUN apt-get update && apt-get install -y --no-install-recommends libc-bin libc6 libzstd1 ca-certificates libcrypt1 libpcre2-8-0 libssl3t64 zlib1g && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 telco
COPY requirements-runtime.txt requirements-auth.txt requirements-ui.txt ./
COPY deploy/cloud/constraints.txt ./constraints-cloud.txt
COPY deploy/production/requirements-*-security.txt ./
RUN python -m pip install --no-cache-dir --upgrade 'pip==26.2.0' 'setuptools==84.1.0' 'wheel==0.46.3'
RUN \
    awk 'tolower($0) !~ /^(fastapi|python-dotenv|pyjwt|streamlit|requests|uvicorn)[=\[]/' \
      requirements-runtime.txt requirements-auth.txt requirements-ui.txt > /tmp/cloud-base.txt \
 && pip install -r /tmp/cloud-base.txt -r requirements-api-security.txt -r requirements-web-security.txt \
      -c constraints-cloud.txt 'Pillow==13.0.0' 'uvicorn==0.56.0' \
 && pip check \
 && rm /tmp/cloud-base.txt
RUN python -m pip uninstall -y pip && python -c "import importlib.util; assert importlib.util.find_spec('pip') is None"
COPY api ./api
COPY src ./src
COPY webapp ./webapp
COPY branding ./branding
COPY .streamlit ./.streamlit
COPY migrations ./migrations
COPY alembic.ini ./
COPY examples/csv/clients_test_valides.csv ./examples/csv/clients_test_valides.csv
COPY deploy/cloud/start.py deploy/cloud/nginx.conf /opt/telco/
COPY --from=proxy /usr/sbin/nginx /usr/sbin/nginx
RUN nginx -v && ldd /usr/sbin/nginx > /tmp/nginx-libs && ! grep -q 'not found' /tmp/nginx-libs && rm /tmp/nginx-libs
COPY cloud_runtime/artifacts ./artifacts
COPY cloud_runtime/reports ./reports
ENV CHURN_MODEL_PATH=/app/artifacts/active.joblib CHURN_MONITOR_PATH=/app/artifacts/monitor.json TELCO_ACCOUNTS=1 TELCO_CLOUD=1
USER telco
CMD ["python","/opt/telco/start.py"]
