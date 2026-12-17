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

COPY requirements-prefect.txt requirements-prefect-lock.txt /tmp/

RUN python -m venv /opt/prefect-venv \
 && /opt/prefect-venv/bin/pip install --no-cache-dir \
      -r /tmp/requirements-prefect.txt \
      -c /tmp/requirements-prefect-lock.txt \
 && /opt/prefect-venv/bin/pip check

COPY params.yaml /app/params.yaml

COPY scripts/monthly.py /app/scripts/monthly.py
COPY scripts/prefect_monthly.py /app/scripts/prefect_monthly.py
COPY scripts/prefect_node_red.py /app/scripts/prefect_node_red.py

RUN mkdir -p /app/data/incoming \
             /app/reports/monthly \
             /app/reports/node-red \
 && chown -R telco:telco /app/data /app/reports

ENV TELCO_ACCOUNTS=0 \
    TELCO_CLOUD=0 \
    TELCO_WORKFLOW_PYTHON=/usr/local/bin/python \
    TELCO_WORKFLOW_NODE_RED_DEMO=1 \
    PREFECT_HOME=/home/telco/.prefect \
    PREFECT_SERVER_ANALYTICS_ENABLED=false \
    PREFECT_RUNNER_PROCESS_LIMIT=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends util-linux \
 && rm -rf /var/lib/apt/lists/*

RUN rmdir /app/data/incoming \
          /app/reports/monthly \
          /app/reports/node-red \
 && ln -s /runner-data/incoming /app/data/incoming \
 && ln -s /runner-data/monthly /app/reports/monthly \
 && ln -s /runner-data/node-red /app/reports/node-red

COPY deploy/prefect/start-runner.sh /opt/telco/start-runner.sh

RUN chmod 755 /opt/telco/start-runner.sh

USER root

ENTRYPOINT ["/opt/telco/start-runner.sh"]

CMD ["/opt/prefect-venv/bin/python", "-m", "scripts.prefect_monthly", "--serve"]
