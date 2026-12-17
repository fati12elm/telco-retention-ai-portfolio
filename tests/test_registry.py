from types import SimpleNamespace

import joblib
import pytest

from src import registry


@pytest.fixture
def evidence():
    candidate = {'name': 'rf', 'run_id': 'run-approved', 'threshold': 0.37}
    bundle = {'name': 'rf', 'model_sha256': 'model-hash', 'training_sha256': 'train-hash', 'threshold': 0.37}
    criterion = {'average_precision_min': 0.45, 'f1_min': 0.55}
    report = {
        'model': 'rf', 'run_id': candidate['run_id'], 'model_sha256': bundle['model_sha256'],
        'training_sha256': bundle['training_sha256'], 'threshold': bundle['threshold'],
        'test_sha256': 'test-hash', 'criterion': criterion, 'criterion_met': True,
        'metrics': {'average_precision': 0.62, 'f1': 0.61},
    }
    return report, candidate, bundle, 'test-hash', criterion


@pytest.mark.parametrize('field', ['run_id', 'model_sha256', 'test_sha256'])
def test_promotion_rejects_mismatched_evidence(evidence, field):
    report, *args = evidence
    registry.validate_promotion(report, *args)
    report[field] = 'another-value'
    with pytest.raises(ValueError, match='Rapport incompatible'):
        registry.validate_promotion(report, *args, allow_below_target=True)


def test_promotion_checks_report_verdict(evidence):
    report, *args = evidence
    report['metrics']['f1'] = 0.4
    with pytest.raises(ValueError, match='verdict'):
        registry.validate_promotion(report, *args)
    report['criterion_met'] = False
    with pytest.raises(ValueError, match='Objectifs non atteints'):
        registry.validate_promotion(report, *args)
    registry.validate_promotion(report, *args, allow_below_target=True)


class FakeRegistry:
    def __init__(self, aliases, failure=None):
        self.aliases = aliases.copy()
        self.failure = failure

    def get_registered_model(self, name):
        return SimpleNamespace(aliases=self.aliases.copy())

    def set_registered_model_alias(self, name, alias, version):
        self.aliases[alias] = version
        if (alias, version) == self.failure:
            # Simulate an operation committed before its response was lost.
            raise OSError('Alias update failed')

    def delete_registered_model_alias(self, name, alias):
        self.aliases.pop(alias, None)


@pytest.mark.parametrize('starting_aliases', [{}, {'production': '2', 'previous': '1'}])
def test_failed_activation_restores_aliases_and_export(tmp_path, monkeypatch, starting_aliases):
    monkeypatch.setattr(registry, 'ART', tmp_path)
    client = FakeRegistry(starting_aliases, failure=('production', '3'))
    active = tmp_path / 'active.joblib'
    joblib.dump({'version': '2'}, active)
    original = active.read_bytes()

    with pytest.raises(OSError, match='Alias update failed'):
        registry.activate(client, {'version': '3'}, '2', update_aliases=True)

    assert client.aliases == starting_aliases
    assert active.read_bytes() == original
    assert sorted(path.name for path in tmp_path.iterdir()) == ['active.joblib']


def test_failed_export_restores_aliases(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, 'ART', tmp_path)
    starting_aliases = {'production': '2', 'previous': '1'}
    client = FakeRegistry(starting_aliases)
    active = tmp_path / 'active.joblib'
    joblib.dump({'version': '2'}, active)
    original = active.read_bytes()

    def fail_replace(source, destination):
        raise OSError('Export failed')

    monkeypatch.setattr(registry.os, 'replace', fail_replace)
    with pytest.raises(OSError, match='Export failed'):
        registry.activate(client, {'version': '1'}, '2', update_aliases=True)

    assert client.aliases == starting_aliases
    assert active.read_bytes() == original
