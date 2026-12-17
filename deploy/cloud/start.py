"""Run the single-instance cloud processes and exit if any one stops."""
import os
from pathlib import Path
import signal
import subprocess
import time
from urllib.parse import urlsplit

origin = os.environ.get('AUTH_ORIGIN') or os.environ['RENDER_EXTERNAL_URL']
parsed = urlsplit(origin)
if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
        or parsed.path or parsed.query or parsed.fragment):
    raise SystemExit('Une origine HTTPS sans chemin est requise.')
os.environ['AUTH_ORIGIN'] = origin
port = int(os.getenv('PORT', '10000'))
if not 1024 <= port <= 65535 or port in (8000, 8501):
    raise SystemExit('PORT invalide.')
if migration_url := os.environ.pop('AUTH_MIGRATION_DATABASE_URL', None):
    env = {**os.environ, 'AUTH_DATABASE_URL': migration_url}
    subprocess.run(['alembic', 'upgrade', 'head'], env=env, check=True)
config = Path('/tmp/telco-nginx.conf')
config.write_text(Path('/opt/telco/nginx.conf').read_text().replace('@PORT@', str(port)))
commands = [
    ['uvicorn', 'api.main:app', '--host', '127.0.0.1', '--port', '8000',
     '--no-access-log', '--forwarded-allow-ips', '127.0.0.1', '--limit-concurrency', '12'],
    ['streamlit', 'run', 'webapp/app.py', '--server.address=127.0.0.1', '--server.port=8501',
     '--server.baseUrlPath=espace', '--server.headless=true', '--client.showErrorDetails=none',
     '--browser.gatherUsageStats=false', '--browser.serverAddress', parsed.hostname],
    ['nginx', '-e', 'stderr', '-c', str(config), '-g', 'daemon off;'],
]
children = []

def stop(*_):
    raise SystemExit(0)

signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
try:
    for command in commands:
        children.append(subprocess.Popen(command))
    while all(child.poll() is None for child in children):
        time.sleep(0.5)
    raise SystemExit(1)
finally:
    for child in children:
        if child.poll() is None:
            child.terminate()
    for child in children:
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
