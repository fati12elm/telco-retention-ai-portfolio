import numpy as np
import pytest

from scripts.import_knime import evaluate, load_scores


def test_knime_import_preserves_class_one_scores(tmp_path):
    path = tmp_path / 'scores.csv'
    path.write_text('Churn,score_yes\n0,0.4\n1,0.7\n')
    scores = load_scores(path, np.array([0, 1]))
    assert scores.tolist() == [0.4, 0.7]
    assert evaluate(np.array([0, 1]), scores, 0.5)['confusion_matrix'] == [[1, 0], [0, 1]]


@pytest.mark.parametrize('csv', [
    'Churn,score_yes\n1,0.4\n0,0.7\n',
    'Churn,score_yes,customerID\n0,0.4,a\n1,0.7,b\n',
    'Churn,score_yes\n0,\n1,0.7\n',
    'Churn,score_yes\n0,1.2\n1,0.7\n',
])
def test_knime_rejects_invalid_export(tmp_path, csv):
    path = tmp_path / 'scores.csv'
    path.write_text(csv)
    with pytest.raises(ValueError):
        load_scores(path, np.array([0, 1]))
