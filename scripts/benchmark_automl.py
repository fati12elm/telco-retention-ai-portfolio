"""Compare les runs archivés et mesure les coûts sur les partitions de validation."""
import argparse
from importlib.metadata import version
from pathlib import Path
import platform
import tempfile
from time import perf_counter_ns

import cloudpickle
import flaml  # Charger la bibliothèque avant de chronométrer la recherche.
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from src.common import ART, FEATURES, MODEL_NAME, PROCESSED, config, dump_json, load_json, sha256
from src.registry import client_setup, registered_aliases
from src.train import automl_pipeline, choose_threshold, metrics, preprocessing, specifications

WARMUP_CALLS = 5
SINGLE_CALLS = 40
BATCH_CALLS = 7


def inference_benchmark(model, validation):
    single_rows = [validation.iloc[[i]] for i in range(SINGLE_CALLS)]
    for row in single_rows[:WARMUP_CALLS]:
        model.predict_proba(row)
    model.predict_proba(validation)

    def time_predictions(inputs):
        samples = []
        for frame in inputs:
            start = perf_counter_ns()
            model.predict_proba(frame)
            samples.append((perf_counter_ns() - start) / 1_000_000)
        return float(np.median(samples)), float(np.percentile(samples, 95))

    p50, p95 = time_predictions(single_rows)
    batch_p50, batch_p95 = time_predictions([validation] * BATCH_CALLS)
    return {
        'single_p50_ms': p50, 'single_p95_ms': p95,
        'batch_p50_ms': batch_p50, 'batch_p95_ms': batch_p95,
    }


def fit_classical(train, target, seed):
    durations = {}
    for label, estimator in specifications(seed):
        model = Pipeline([('prep', preprocessing()), ('classifier', estimator)])
        start = perf_counter_ns()
        model.fit(train, target)
        durations[label] = (perf_counter_ns() - start) / 1_000_000_000
    return durations


def fit_flaml_budgets(train, target, validation, validation_target, settings, historical):
    rows = []
    for row in sorted(historical, key=lambda item: item['seconds']):
        budget = row['seconds']
        local = {**settings, 'training': {**settings['training'], 'automl_seconds': budget}}
        start = perf_counter_ns()
        model, detail = automl_pipeline(train, target, validation, validation_target, local)
        elapsed = (perf_counter_ns() - start) / 1_000_000_000
        probabilities = model.predict_proba(validation)[:, 1]
        threshold = choose_threshold(validation_target, probabilities)
        rows.append({
            **row,
            'measured_fit_seconds': elapsed,
            'benchmark_estimator': detail['best_estimator'],
            'benchmark_threshold': threshold,
            'benchmark_validation': metrics(validation_target, probabilities, threshold),
            'benchmark_model_bytes': len(cloudpickle.dumps(model)),
            **inference_benchmark(model, validation),
        })
        print(f'Budget FLAML {budget}s : recherche mesurée en {elapsed:.2f}s.', flush=True)
    return rows


def benchmark(output):
    mlflow, client = client_setup()
    settings = config()
    train_path, val_path = PROCESSED / 'train.csv', PROCESSED / 'val.csv'
    train, validation = (pd.read_csv(path) for path in (train_path, val_path))
    train_x, val_x = train[FEATURES], validation[FEATURES]
    train_hash, val_hash = sha256(train_path), sha256(val_path)
    archived = pd.read_csv(ART / 'experiments.csv')
    aliases = registered_aliases(client)
    active_version = client.get_model_version(MODEL_NAME, aliases['production'])
    evaluation = load_json(Path('reports/phase3/active/evaluation.json'))
    if str(active_version.version) != evaluation['version'] or active_version.run_id != evaluation['run_id']:
        raise ValueError('Le rapport de test et le modèle actif désignent des versions différentes.')

    classical = fit_classical(train_x, train.Churn, settings['seed'])
    historical = load_json(Path('reports/phase2/validation-summary.json'))
    reference = archived.loc[archived.name == 'FLAML_AutoML'].iloc[0]
    nominal_budget = settings['training']['automl_seconds']
    historical.append({
        'experiment': reference['run_id'],
        'seconds': nominal_budget,
        'flaml_validation_ap': float(reference['average_precision']),
        'flaml_validation_f1': float(reference['f1']),
    })
    budgets = fit_flaml_budgets(train_x, train.Churn, val_x, validation.Churn, settings, historical)
    nominal = next(row for row in budgets if row['seconds'] == nominal_budget)

    runs = []
    for row in archived.to_dict('records'):
        run = client.get_run(row['run_id'])
        if run.info.status != 'FINISHED' or (run.data.params['train_sha256'], run.data.params['val_sha256']) != (train_hash, val_hash):
            raise ValueError(f"Run non comparable : {row['run_id']}")
        if any(abs(float(row[key]) - run.data.metrics[key]) > 1e-12
               for key in ('average_precision', 'f1', 'precision', 'recall', 'roc_auc', 'brier')):
            raise ValueError(f"Métriques divergentes : {row['run_id']}")
        with tempfile.TemporaryDirectory() as tmp:
            model_dir = Path(client.download_artifacts(run.info.run_id, 'model', tmp))
            manifest = mlflow.models.Model.load(str(model_dir/'MLmodel'))
            payload = model_dir / manifest.flavors['sklearn']['pickled_model']
            model = mlflow.sklearn.load_model(str(model_dir))
            search = row['name'] == 'FLAML_AutoML'
            runs.append({
                **row,
                'family': 'automl' if search else 'dummy' if row['name'] == 'baseline_dummy' else 'classical',
                'estimator': type(model.named_steps['classifier']).__name__,
                'fit_benchmark_seconds': nominal['measured_fit_seconds'] if search else classical[row['name']],
                'pickle_bytes': payload.stat().st_size,
                'model_sha256': sha256(payload),
                **inference_benchmark(model, val_x),
            })

    active = next(row for row in runs if row['run_id'] == evaluation['run_id'])
    if active['model_sha256'] != evaluation['model_sha256']:
        raise ValueError('L’empreinte du modèle actif diffère de celle du rapport de test.')
    output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(runs).to_csv(output/'comparaison-validation.csv', index=False)
    budget_rows = []
    for budget in budgets:
        flat = {key: value for key, value in budget.items() if key != 'benchmark_validation'}
        flat.update({f'benchmark_{key}': value for key, value in budget['benchmark_validation'].items()})
        budget_rows.append(flat)
    pd.DataFrame(budget_rows).to_csv(output/'budgets-flaml.csv', index=False)
    dump_json(output/'performance-data.json', {
        'schema_version': 1,
        'protocol': {
            'seed': settings['seed'], 'architecture': platform.machine(), 'python': platform.python_version(),
            'packages': {'flaml': flaml.__version__, **{
                name: version(name) for name in ('scikit-learn', 'numpy', 'pandas')
            }},
            'train_rows': len(train), 'validation_rows': len(validation),
            'train_sha256': train_hash, 'validation_sha256': val_hash,
            'fit_repetitions': 1, 'single_warmup_calls': WARMUP_CALLS, 'single_calls': SINGLE_CALLS,
            'batch_warmup_calls': 1, 'batch_calls': BATCH_CALLS,
            'timing': 'Nouvel ajustement en mémoire et inférence Python sans API ni XAI.',
            'archived_model_size': 'Exactement le fichier model.pkl du run MLflow, en octets.',
            'budget_model_size': 'Taille du modèle du nouveau benchmark sérialisé par cloudpickle, en octets.',
        },
        'deployment': {
            'api_requirements': 'requirements-runtime.txt',
            'versions': aliases,
            'automl_fit_only': 'FLAML et ses extras AutoML',
            'shared_inference': 'Pipeline scikit-learn exporté, chargé par FastAPI avec joblib.',
        },
        'validation_models': runs,
        'flaml_budgets': budgets,
        'production_test': evaluation,
    })
    print(f'{len(runs)} runs comparés, {len(budgets)} budgets mesurés. Rapports dans {output}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default=Path('reports/phase4'), type=Path)
    benchmark(parser.parse_args().output)
