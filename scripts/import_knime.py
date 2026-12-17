"""Vérifie un export KNIME et journalise ses résultats de validation."""
import argparse
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import mlflow
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix

from src.common import FEATURES, dump_json, sha256, tracking_uri
from src.train import choose_threshold, metrics

NS = {'k': 'http://www.knime.org/2008/09/XMLConfig'}
EXPERIMENT = 'Telco Churn — comparaison KNIME'


def entries(root):
    return {entry.attrib['key']: entry.get('value') for entry in root.findall('k:entry', NS)}


def audit_workflow(path):
    with ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError('Archive KNIME corrompue.')
        names = archive.namelist()
        root_paths = [name for name in names if name.rsplit('/', 1)[-1] == 'workflow.knime']
        if len(root_paths) != 1:
            raise ValueError('Un workflow KNIME natif est requis.')
        root = ElementTree.fromstring(archive.read(root_paths[0]))
        settings = [ElementTree.fromstring(archive.read(name)) for name in names if name.endswith('/settings.xml')]
    if entries(root).get('state') != 'EXECUTED':
        raise ValueError('Le workflow exporté doit être dans l’état EXECUTED.')
    nodes = {entries(setting).get('node-name'): setting for setting in settings}
    learner = entries(nodes['Decision Tree Learner'].find("k:config[@key='model']", NS))
    renamer = nodes['Column Renamer']
    mappings = [entries(config) for config in renamer.findall('.//k:config', NS)]
    if not any(item.get('oldName') == 'P (Churn=1)' and item.get('newName') == 'score_yes' for item in mappings):
        raise ValueError('La probabilité exportée doit correspondre à Churn=1.')
    if learner['classifyColumn'] != 'Churn':
        raise ValueError('La cible du workflow doit être Churn.')
    scorer = nodes['Scorer']
    variables = [entries(item) for item in scorer.findall("k:config[@key='flow_stack']/k:config", NS)]
    native = {variable['name']: variable['value'] for variable in variables}
    return {
        'version': entries(root)['created_by'],
        'algorithm': 'Decision Tree',
        'criterion': learner['splitQualityMeasure'],
        'pruning': learner['pruningMethod'],
        'min_records_per_node': int(learner['minNumberRecordsPerNode']),
        'node_count': len(settings),
        'scorer_correct': int(native['#Correct']),
        'scorer_incorrect': int(native['#False']),
        'scorer_accuracy': float(native['Accuracy']),
    }


def load_scores(path, expected):
    result = pd.read_csv(path)
    if result.columns.tolist() != ['Churn', 'score_yes'] or result.isna().any().any():
        raise ValueError('Le CSV doit contenir exactement Churn et score_yes, sans valeurs manquantes.')
    actual = result.Churn.astype(str).map({'Yes': 1, 'No': 0, '1': 1, '0': 0})
    if not np.array_equal(actual.to_numpy(), expected):
        raise ValueError('La cible exportée diffère des étiquettes ou de l’ordre de la validation commune.')
    probabilities = pd.to_numeric(result.score_yes, errors='raise').to_numpy()
    if not np.isfinite(probabilities).all() or not ((probabilities >= 0) & (probabilities <= 1)).all():
        raise ValueError('Les scores doivent être compris entre 0 et 1.')
    return probabilities


def evaluate(y, p, threshold):
    pred = p >= threshold
    return {'threshold': threshold, **metrics(y, p, threshold), 'accuracy': float(accuracy_score(y, pred)),
            'confusion_matrix': confusion_matrix(y, pred, labels=[0, 1]).tolist()}


def import_results(scores_path, workflow_path, output):
    workflow = audit_workflow(workflow_path)
    partitions = {}
    for name in ('train', 'val'):
        source = Path(f'data/processed/{name}.csv')
        data = pd.read_csv(source, usecols=[*FEATURES, 'Churn'])[[*FEATURES, 'Churn']]
        exported = pd.read_csv(scores_path.with_name(f'{name}.csv'))
        pd.testing.assert_frame_equal(data, exported)
        partitions[name] = {'rows': len(data), 'sha256': sha256(source)}
    y = data.Churn.to_numpy()
    p = load_scores(scores_path, y)
    winner = {'name': 'KNIME Decision Tree', **evaluate(y, p, choose_threshold(y, p))}
    native = {'accuracy_scorer': workflow['scorer_accuracy'], 'correct': workflow['scorer_correct'],
              'incorrect': workflow['scorer_incorrect']}
    if native['correct'] + native['incorrect'] != len(y):
        raise ValueError('L’effectif du Scorer KNIME ne correspond pas à la validation.')
    if not (p == .5).any() and int(((p >= .5) == y).sum()) == native['correct']:
        native['reconstructed'] = evaluate(y, p, .5)
    report = {'winner': winner, 'native': native, 'workflow': workflow, 'partitions': partitions,
              'validation_rows': len(y), 'validation_sha256': partitions['val']['sha256'],
              'workflow_sha256': sha256(workflow_path), 'scores_sha256': sha256(scores_path),
              'confusion_matrix': winner['confusion_matrix'], 'positive_class': 1}
    mlflow.set_tracking_uri(tracking_uri())
    experiment = mlflow.set_experiment(EXPERIMENT)
    hashes = ['workflow_sha256', 'scores_sha256', 'validation_sha256']
    tags = {key: report[key] for key in hashes} | {'train_sha256': partitions['train']['sha256']}
    query = ' AND '.join(f"tags.{key} = '{value}'" for key, value in tags.items()) + " AND attributes.status = 'FINISHED'"
    matches = mlflow.MlflowClient().search_runs([experiment.experiment_id], filter_string=query, max_results=1)
    if matches:
        report['run_id'] = matches[0].info.run_id
        dump_json(output, report)
        return report
    with mlflow.start_run(run_name='KNIME Decision Tree', tags=tags) as run:
        report['run_id'] = run.info.run_id
        mlflow.log_params({**workflow, 'threshold': winner['threshold'],
                           'train_rows': partitions['train']['rows'], 'validation_rows': len(y), 'positive_class': 1})
        mlflow.log_metrics({f'validation_{key}': value for key, value in winner.items() if isinstance(value, (int, float))})
        mlflow.log_metric('native_accuracy', native['accuracy_scorer'])
        dump_json(output, report)
        for artifact in (output, workflow_path, scores_path):
            mlflow.log_artifact(str(artifact))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scores', required=True, type=Path)
    parser.add_argument('--workflow', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = import_results(args.scores, args.workflow, Path('reports/knime/result.json'))
    except (BadZipFile, ElementTree.ParseError, ValueError, KeyError, AssertionError, OSError) as exc:
        parser.error(str(exc))
    print(result['run_id'])


if __name__ == '__main__':
    main()
