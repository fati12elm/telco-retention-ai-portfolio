"""Ajoute une expérience de comparaison MLflow sans toucher aux alias."""
import argparse
import json
from pathlib import Path

import mlflow

from src.common import tracking_uri


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report-dir', type=Path, default=Path('reports/h2o'))
    opts = parser.parse_args()
    report = json.loads((opts.report_dir / 'result.json').read_text())
    mlflow.set_tracking_uri(tracking_uri())
    mlflow.set_experiment('Telco Churn — comparaison H2O')
    with mlflow.start_run(run_name=report['winner']['name']) as run:
        mlflow.log_params({'h2o_version': report['version'], 'seed': report['seed'], 'max_models': report['max_models'],
                           'algo': report['winner']['algo'], 'threshold': report['winner']['threshold'],
                           **{f'{partition}_sha256': digest for partition, digest in report['partition_sha256'].items()}})
        for split, metrics in [('validation', report['winner']), ('test', report['test'])]:
            mlflow.log_metrics({f'{split}_{k}': v for k, v in metrics.items()
                                if k in {'average_precision', 'f1', 'precision', 'recall', 'roc_auc'}})
        mlflow.log_metrics({k: report[k] for k in ('training_seconds', 'batch_p50_ms', 'batch_p95_ms', 'binary_bytes')})
        mlflow.log_artifacts(str(opts.report_dir), artifact_path='h2o')
        print(run.info.run_id)


if __name__ == '__main__':
    main()
