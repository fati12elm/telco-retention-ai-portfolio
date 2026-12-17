"""Create a new deployment-only tree. The source Git history stays local."""
import argparse
from pathlib import Path
import shutil

FILES = (
    '.dockerignore', '.env.cloud.example', 'render.yaml', 'alembic.ini',
    'constraints-docker.txt', 'requirements-runtime.txt', 'requirements-auth.txt',
    'requirements-ui.txt', 'examples/csv/clients_test_valides.csv',
    'deploy/production/requirements-api-security.txt', 'deploy/production/requirements-web-security.txt',
    'docs/RENDER_NEON_DEPLOYMENT.md',
)
DIRECTORIES = ('api', 'branding', 'webapp', 'src', 'migrations', '.streamlit', 'deploy/cloud', 'cloud_runtime')
EXCLUDE = shutil.ignore_patterns('__pycache__', '.env*', '*.key', '*.pem', '*.jks', '*.dump', '*.db*', '*.pyc', '.DS_Store')


def stage(destination):
    destination.mkdir(mode=0o700)
    for item in FILES:
        target = destination / item
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(item, target)
    for item in DIRECTORIES:
        if any(path.is_symlink() for path in Path(item).rglob('*')):
            raise ValueError(f'Lien symbolique dans {item}.')
        shutil.copytree(item, destination / item, ignore=EXCLUDE)
    (destination / '.gitignore').write_text('.env\n.env.*\n!.env.cloud.example\n__pycache__/\n*.jks\n*.dump\n')
    print('Arborescence Cloud créée. Vérifier son contenu avant tout transfert.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    stage(parser.parse_args().destination)
