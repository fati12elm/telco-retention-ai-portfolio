"""Stage explicit demo inputs and published reports, excluding operational data."""
import shutil
from pathlib import Path

FILES = (
    'artifacts/active.joblib', 'artifacts/monitor.json',
    'reports/2026-12/demo_batch.csv', 'reports/2026-12/campaign_summary.json',
    'reports/2026-12/targeting.csv', 'reports/final-hardened-http-latency.json',
    'reports/about-mlflow.json', 'reports/dataset-audit.json',
    'reports/h2o/result.json', 'reports/knime/result.json',
    'reports/phase4/performance-data.json', 'reports/phase5/xai-data.json',
    'reports/phase5/MODEL_CARD.md', 'reports/phase5/equite_groupes.png',
    'reports/phase5/pdp.png', 'reports/phase5/shap_summary.png',
    'reports/phase5/shap_importance.png', 'reports/phase5/shap_waterfall.png',
    'reports/phase5/lime_local.png', 'reports/phase5/lime_stabilite.png',
    'reports/phase5/permutation.png',
)

if __name__ == '__main__':
    destination = Path('cloud_runtime')
    existing = {str(p.relative_to(destination)) for p in destination.rglob('*') if p.is_file()}
    if existing.difference(FILES):
        raise SystemExit('cloud_runtime contient des fichiers hors liste.')
    for filename in FILES:
        source = Path(filename)
        if not source.is_file():
            raise SystemExit(f'Artefact requis absent : {filename}')
        target = destination / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
