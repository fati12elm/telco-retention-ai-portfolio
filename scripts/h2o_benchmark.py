"""Benchmark H2O autonome. Les résultats ne modifient pas le registre actif."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
from time import perf_counter

import h2o
import numpy as np
import pandas as pd
from h2o.automl import H2OAutoML
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score

from src.common import FEATURES, TARGET


def evaluate(y, scores, threshold):
    predicted = scores >= threshold
    return {'average_precision': average_precision_score(y, scores), 'f1': f1_score(y, predicted),
            'precision': precision_score(y, predicted, zero_division=0), 'recall': recall_score(y, predicted),
            'roc_auc': roc_auc_score(y, scores), 'confusion_matrix': confusion_matrix(y, predicted, labels=[0, 1]).tolist()}


def prepare(name):
    path = Path('data/processed') / f'{name}.csv'
    data = pd.read_csv(path, usecols=[*FEATURES, TARGET])
    frame = h2o.H2OFrame(data, column_types={'SeniorCitizen': 'enum', TARGET: 'enum'})
    return frame, data[TARGET].to_numpy()


def score(model, data):
    return model.predict(data).as_data_frame()['p1'].to_numpy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('reports/h2o'))
    parser.add_argument('--models', type=int, default=8)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    h2o.init(ip='127.0.0.1', port=54329, max_mem_size='2G', nthreads=2, strict_version_check=True)
    h2o.no_progress()
    try:
        train, _ = prepare('train')
        validation, yval = prepare('val')
        automl = H2OAutoML(max_models=args.models, seed=42, nfolds=0, balance_classes=False,
                           sort_metric='AUCPR', include_algos=['GLM', 'GBM', 'DRF'])
        start = perf_counter()
        automl.train(x=FEATURES, y=TARGET, training_frame=train, validation_frame=validation,
                     leaderboard_frame=validation)
        duration = perf_counter() - start
        leaderboard = automl.leaderboard.as_data_frame()
        leaderboard.to_csv(args.output / 'leaderboard-aucpR.csv', index=False)
        results = []
        for name in leaderboard.model_id:
            model = h2o.get_model(name)
            p = score(model, validation)
            threshold = float(max(np.arange(.05, .96, .01),
                                  key=lambda t: (f1_score(yval, p >= t, zero_division=0), -abs(t-.5))))
            results.append({'name': name, 'algo': model.algo, 'threshold': threshold,
                            **evaluate(yval, p, threshold)})
        results.sort(key=lambda row: row['average_precision'], reverse=True)
        winner = results[0]
        model = h2o.get_model(winner['name'])
        test, ytest = prepare('test')
        ptest = score(model, test)
        binary = Path(h2o.save_model(model, path=str(args.output.resolve())))
        restored = h2o.load_model(str(binary))
        np.testing.assert_allclose(score(restored, test), ptest, rtol=0, atol=1e-12)
        mojo = {'verified': False}
        try:
            zip_path = Path(model.download_mojo(path=str(args.output.resolve()), get_genmodel_jar=True))
            imported = h2o.import_mojo(str(zip_path))
            np.testing.assert_allclose(score(imported, test), ptest, rtol=0, atol=1e-12)
            mojo = {'verified': True, 'file': zip_path.name, 'bytes': zip_path.stat().st_size}
        except (h2o.exceptions.H2OError, OSError) as exc:
            mojo['reason'] = str(exc).splitlines()[0]
        timings = []
        score(restored, test)
        for _ in range(9):
            start = perf_counter()
            score(restored, test)
            timings.append((perf_counter() - start) * 1000)
        result = {'version': h2o.__version__, 'architecture': platform.machine(), 'seed': 42,
                  'winner': winner, 'validation_models': results, 'training_seconds': duration,
                  'max_models': args.models, 'test': evaluate(ytest, ptest, winner['threshold']),
                  'test_rows': len(ytest), 'batch_p50_ms': float(np.percentile(timings, 50)),
                  'batch_p95_ms': float(np.percentile(timings, 95)), 'binary_file': binary.name,
                  'binary_bytes': binary.stat().st_size, 'mojo': mojo,
                  'partition_sha256': {name: hashlib.sha256(Path(f'data/processed/{name}.csv').read_bytes()).hexdigest()
                                       for name in ('train', 'val', 'test')}}
        (args.output / 'result.json').write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
    finally:
        h2o.cluster().shutdown(prompt=False)


if __name__ == '__main__':
    main()
