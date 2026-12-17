"""Promouvoir et exporter une version vérifiable du registre MLflow."""
import argparse
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import tempfile

import joblib

from src.common import ART, MODEL_NAME, PROCESSED, config, load_json, sha256, tracking_uri


def client_setup():
    import mlflow
    from mlflow import MlflowClient

    mlflow.set_tracking_uri(tracking_uri())
    return mlflow, MlflowClient()


@contextmanager
def registry_lock():
    """Sérialiser les commandes locales qui modifient les alias ou l'export."""
    with closing(sqlite3.connect(ART / 'registry-operation.db', timeout=30)) as lock:
        with lock:
            lock.execute('BEGIN EXCLUSIVE')
            yield


def load_run_bundle(mlflow, client, run_id):
    from mlflow.models import Model

    run = client.get_run(run_id)
    if run.info.status != 'FINISHED':
        raise ValueError(f'Run MLflow non terminé : {run_id}.')
    with tempfile.TemporaryDirectory() as tmp:
        model_dir = Path(client.download_artifacts(run_id, 'model', tmp))
        manifest = Model.load(str(model_dir / 'MLmodel'))
        if manifest.run_id != run_id or manifest.signature is None:
            raise ValueError(f'Identité ou signature MLflow invalide pour le run {run_id}.')
        payload = model_dir / manifest.flavors['sklearn']['pickled_model']
        fingerprint = sha256(payload)
        metadata_path = client.download_artifacts(run_id, 'metadata.json', tmp)
        metadata = load_json(metadata_path)
        if (metadata['name'] != run.data.params.get('algorithm')
                or metadata['training_sha256'] != run.data.params.get('train_sha256')
                or metadata['threshold'] != float(run.data.params['threshold'])):
            raise ValueError(f'Métadonnées incohérentes pour le run {run_id}.')
        model = mlflow.sklearn.load_model(str(model_dir))
    return {
        **metadata,
        'model': model,
        'run_id': run_id,
        'model_sha256': fingerprint,
    }


def registered_aliases(client):
    from mlflow.exceptions import MlflowException

    try:
        return {name: str(version) for name, version in client.get_registered_model(MODEL_NAME).aliases.items()}
    except MlflowException as exc:
        if exc.error_code == 'RESOURCE_DOES_NOT_EXIST':
            return {}
        raise


def validate_promotion(report, candidate, bundle, test_sha256, criterion, allow_below_target=False):
    identity = {
        'run_id': candidate['run_id'],
        'model': candidate['name'],
        'model_sha256': bundle['model_sha256'],
        'training_sha256': bundle['training_sha256'],
        'test_sha256': test_sha256,
        'threshold': bundle['threshold'],
        'criterion': criterion,
    }
    if any(report.get(key) != value for key, value in identity.items()):
        raise ValueError('Rapport incompatible avec le run, le modèle ou le test courant. Regénérez l’évaluation du candidat.')
    if candidate['name'] != bundle['name'] or candidate['threshold'] != bundle['threshold']:
        raise ValueError('Candidat incohérent avec le modèle journalisé dans MLflow.')
    passed = (
        report['metrics']['average_precision'] >= criterion['average_precision_min']
        and report['metrics']['f1'] >= criterion['f1_min']
    )
    if report.get('criterion_met') is not passed:
        raise ValueError('Le verdict du rapport ne correspond pas aux métriques.')
    if not passed and not allow_below_target:
        raise ValueError('Objectifs non atteints. --allow-below-target est réservé à une démonstration dégradée.')


def load_registered_bundle(mlflow, client, version):
    registered = client.get_model_version(MODEL_NAME, version)
    bundle = load_run_bundle(mlflow, client, registered.run_id)
    expected = registered.tags.get('model_sha256')
    if expected and bundle['model_sha256'] != expected:
        raise ValueError(f'Empreinte incohérente pour la version {version}.')
    return {**bundle, 'version': str(registered.version)}


def set_alias(client, alias, version):
    if version is None:
        client.delete_registered_model_alias(MODEL_NAME, alias)
    else:
        client.set_registered_model_alias(MODEL_NAME, alias, version)


def activate(client, bundle, previous=None, *, update_aliases):
    """Préparer l'export avant de changer les alias et compenser un échec."""
    active = ART / 'active.joblib'
    before = registered_aliases(client) if update_aliases else {}
    with tempfile.NamedTemporaryFile(dir=ART, prefix='active-', suffix='.tmp', delete=False) as temp:
        staged = Path(temp.name)
    attempted = []
    try:
        joblib.dump(bundle, staged)
        if update_aliases:
            for alias, version in (('previous', previous), ('production', bundle['version'])):
                if before.get(alias) != version:
                    attempted.append(alias)
                    set_alias(client, alias, version)
        os.replace(staged, active)
    except Exception as transition_error:
        restore_errors = []
        for alias in reversed(attempted):
            try:
                set_alias(client, alias, before.get(alias))
            except Exception as exc:
                restore_errors.append(f'{alias}: {exc}')
        if restore_errors:
            raise RuntimeError(
                'Bascule interrompue et restauration incomplète des alias. '
                'Vérifiez le registre avant de relancer une commande. ' + '; '.join(restore_errors)
            ) from transition_error
        raise
    finally:
        staged.unlink(missing_ok=True)
    print('Version active :', bundle['version'])
    return bundle['version']


def register_candidate(mlflow, client, candidate):
    versions = client.search_model_versions(f"name = '{MODEL_NAME}'")
    existing = next((item for item in versions if item.run_id == candidate['run_id']), None)
    version = existing or mlflow.register_model(f"runs:/{candidate['run_id']}/model", MODEL_NAME)
    client.set_model_version_tag(MODEL_NAME, version.version, 'validation_ap', str(candidate['average_precision']))
    return str(version.version)


def promote(allow_below_target=False, report_path=None):
    with registry_lock():
        mlflow, client = client_setup()
        best, backup = load_json(ART / 'candidates.json')[:2]
        if not best.get('run_id') or not backup.get('run_id') or best['run_id'] == backup['run_id']:
            raise ValueError('Deux candidats distincts avec des runs MLflow sont requis.')
        report = load_json(report_path or ART / 'evaluation.json')
        bundle = load_run_bundle(mlflow, client, best['run_id'])
        validate_promotion(report, best, bundle, sha256(PROCESSED / 'test.csv'),
                           config()['criterion'], allow_below_target)

        backup_version = register_candidate(mlflow, client, backup)
        production = register_candidate(mlflow, client, best)
        recorded = client.get_model_version(MODEL_NAME, production).tags.get('model_sha256')
        if recorded and recorded != bundle['model_sha256']:
            raise ValueError(f'Empreinte incohérente pour la version {production}.')
        client.set_model_version_tag(MODEL_NAME, production, 'model_sha256', bundle['model_sha256'])
        aliases = registered_aliases(client)
        previous = aliases.get('production')
        if previous is None or previous == production:
            previous = aliases.get('previous')
        if previous is None or previous == production:
            previous = backup_version

        activate(client, {**bundle, 'version': production}, previous, update_aliases=True)
        print('Alias previous :', previous)


def rollback():
    with registry_lock():
        mlflow, client = client_setup()
        aliases = registered_aliases(client)
        current, previous = aliases.get('production'), aliases.get('previous')
        if not current or not previous or current == previous:
            raise ValueError('Deux alias production et previous distincts sont requis pour le rollback.')
        bundle = load_registered_bundle(mlflow, client, previous)
        activate(client, bundle, current, update_aliases=True)


def export_active():
    with registry_lock():
        mlflow, client = client_setup()
        production = registered_aliases(client).get('production')
        if production is None:
            raise ValueError('Aucune version associée à production.')
        return activate(client, load_registered_bundle(mlflow, client, production), update_aliases=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['promote', 'rollback', 'export'])
    parser.add_argument('--allow-below-target', action='store_true')
    parser.add_argument('--report', type=Path, help='Rapport d’évaluation à utiliser pour la promotion.')
    args = parser.parse_args()
    try:
        if args.action == 'promote':
            promote(args.allow_below_target, args.report)
        elif args.action == 'rollback':
            rollback()
        else:
            export_active()
    except ValueError as exc:
        parser.exit(1, f'{exc}\n')
