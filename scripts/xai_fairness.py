"""Audit descriptif des prédictions avec un seuil commun et des groupes anonymes."""
import numpy as np
import pandas as pd
from fairlearn.metrics import MetricFrame, false_negative_rate, false_positive_rate, selection_rate
from sklearn.metrics import accuracy_score, recall_score
from sklearn.metrics import confusion_matrix


def counts(y, prediction):
    return len(y)


def prevalence(y, prediction):
    return float(np.mean(y))


def error_rate(y, prediction):
    return 1 - accuracy_score(y, prediction)


METRICS = {
    'count': counts, 'prevalence': prevalence, 'selection_rate': selection_rate,
    'error_rate': error_rate, 'false_positive_rate': false_positive_rate,
    'false_negative_rate': false_negative_rate, 'recall': recall_score,
}
GROUP_LABELS = {
    'gender': {'Female': 'Femmes', 'Male': 'Hommes'},
    'SeniorCitizen': {0: 'Non seniors', 1: 'Seniors'},
}
RATE_COLUMNS = [name for name in METRICS if name != 'count']


def fairness_audit(test, prediction, seed):
    actual = test['Churn'].to_numpy()
    audit = {}
    records = []
    for column, labels in GROUP_LABELS.items():
        group = test[column].to_numpy()
        frame = MetricFrame(metrics=METRICS, y_true=actual, y_pred=prediction, sensitive_features=group)
        for key, values in frame.by_group.iterrows():
            mask = group == key
            tn, fp, fn, tp = confusion_matrix(actual[mask], prediction[mask], labels=[0, 1]).ravel()
            rates = values.to_dict()
            rates['count'] = int(rates['count'])
            records.append({
                'attribute': column, 'group': labels[key], **rates,
                'true_negative': int(tn), 'false_positive': int(fp),
                'false_negative': int(fn), 'true_positive': int(tp),
            })
        audit[column] = {
            'groups': [row for row in records if row['attribute'] == column],
            'absolute_gap': frame.difference()[RATE_COLUMNS].to_dict(),
        }

    senior = test['SeniorCitizen'].to_numpy()
    contracts = test['Contract'].to_numpy()
    by_contract = []
    standardized = 0.0
    for contract, size in test['Contract'].value_counts().sort_index().items():
        cells = []
        for value in (0, 1):
            mask = (senior == value) & (contracts == contract)
            cells.append({
                'group': GROUP_LABELS['SeniorCitizen'][value], 'count': int(mask.sum()),
                'selection_rate': float(prediction[mask].mean()) if mask.any() else None,
                'prevalence': float(actual[mask].mean()) if mask.any() else None,
            })
        younger, older = cells
        gap = (older['selection_rate'] - younger['selection_rate']
               if younger['count'] and older['count'] else None)
        by_contract.append({'contract': contract, 'weight': float(size / len(test)), 'groups': cells, 'gap': gap})
        if gap is not None:
            standardized += (size / len(test)) * gap

    younger, older = audit['SeniorCitizen']['groups']
    rng = np.random.default_rng(seed)
    simulated_gaps = (
        rng.binomial(older['count'], older['selection_rate'], 5000) / older['count']
        - rng.binomial(younger['count'], younger['selection_rate'], 5000) / younger['count']
    )
    audit['senior_gap_analysis'] = {
        'direction': 'seniors moins non seniors',
        'selection_gap': older['selection_rate'] - younger['selection_rate'],
        'prevalence_gap': older['prevalence'] - younger['prevalence'],
        'bootstrap_95_selection_gap': np.quantile(simulated_gaps, [0.025, 0.975]).tolist(),
        'bootstrap_replicates': len(simulated_gaps),
        'by_contract': by_contract,
        'contract_standardized_gap': float(standardized) if all(cell['gap'] is not None for cell in by_contract) else None,
        'standardization': 'Poids des contrats observés sur le test complet, appliqués aux deux groupes.',
    }
    return audit, pd.DataFrame(records)
