"""Graphiques XAI et mesures réutilisables, sans identifiants clients."""
from itertools import combinations

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
import shap
from lime.lime_tabular import LimeTabularExplainer
from sklearn.model_selection import train_test_split

from src.common import CAT, FEATURES, NUM, predict_proba

LABELS = {
    'tenure': 'Ancienneté', 'MonthlyCharges': 'Charges mensuelles',
    'TotalCharges': 'Charges cumulées', 'Contract': 'Contrat',
    'InternetService': 'Accès Internet', 'PaymentMethod': 'Paiement',
    'TechSupport': 'Assistance technique', 'OnlineSecurity': 'Sécurité en ligne',
    'PaperlessBilling': 'Facture dématérialisée', 'SeniorCitizen': 'Statut senior',
}
CATEGORY_LABELS = {
    'Month-to-month': 'Mensuel', 'One year': 'Un an', 'Two year': 'Deux ans',
    'Fiber optic': 'Fibre optique', 'No': 'Non', 'Yes': 'Oui',
    'No internet service': 'Sans Internet', 'Electronic check': 'Chèque électronique',
    'Mailed check': 'Chèque postal', 'Bank transfer (automatic)': 'Virement automatique',
    'Credit card (automatic)': 'Carte automatique',
}
BLUE, TEAL, INK = '#2563EB', '#14B8A6', '#0F172A'


def save_plot(figure, path):
    figure.savefig(path, dpi=160, bbox_inches='tight', facecolor='white')
    plt.close(figure)


def ranked_chart(labels, values, title, xlabel, output, errors=None):
    fig, axis = plt.subplots(figsize=(8.2, 5))
    colors = [BLUE if value >= 0 else TEAL for value in values]
    axis.barh(labels, values, xerr=errors, color=colors)
    axis.invert_yaxis()
    axis.axvline(0, color=INK, linewidth=.7)
    axis.set(xlabel=xlabel, title=title)
    axis.spines[['top', 'right', 'left']].set_visible(False)
    axis.grid(axis='x', alpha=.18)
    save_plot(fig, output)


def shap_analysis(bundle, test, example, output, seed):
    sample_indices, _ = train_test_split(
        np.arange(len(test)), train_size=min(256, len(test) - 2), random_state=seed, stratify=test['Churn'],
    )
    sample = test.iloc[np.sort(sample_indices)][FEATURES]
    pipeline = bundle['model']
    prep, forest = pipeline.named_steps['prep'], pipeline.named_steps['classifier']
    explainer = shap.TreeExplainer(forest)
    matrix = prep.transform(sample)
    global_values = explainer(matrix)[..., 1]
    local_values = explainer(prep.transform(example))[..., 1]
    predicted = predict_proba(bundle, sample)
    reconstructed = global_values.base_values + global_values.values.sum(axis=1)
    np.testing.assert_allclose(reconstructed, predicted, atol=1e-8, rtol=0)
    local_probability = float(predict_proba(bundle, example)[0])
    local_baseline = float(local_values.base_values[0])
    np.testing.assert_allclose(local_baseline + local_values.values.sum(), local_probability, atol=1e-8, rtol=0)

    families = list(NUM)
    labels = [LABELS[name] for name in NUM]
    encoder = prep.named_transformers_['cat']
    for name, cats in zip(CAT, encoder.categories_):
        families.extend([name] * len(cats))
        labels.extend(f'{LABELS[name]} · {CATEGORY_LABELS.get(cat, cat)}' for cat in cats)
    global_values.feature_names = labels
    axis = shap.plots.beeswarm(global_values, max_display=14, show=False,
                               color_bar_label='Valeur encodée', group_remaining_features=False)
    axis.set(title='SHAP global · risque de résiliation', xlabel='Contribution au score de résiliation')
    color_axis = axis.figure.axes[-1]
    color_axis.set_yticks(color_axis.get_yticks(), ['Faible', 'Élevée'])
    save_plot(axis.figure, output/'shap_summary.png')

    grouped = [np.flatnonzero(np.array(families) == name) for name in FEATURES]
    global_grouped = np.column_stack([global_values.values[:, ids].sum(axis=1) for ids in grouped])
    local_grouped = np.array([local_values.values[0, ids].sum() for ids in grouped])
    importance = sorted(
        [{'feature': name, 'label': LABELS[name], 'mean_absolute_shap': float(abs(values).mean())}
         for name, values in zip(FEATURES, global_grouped.T)],
        key=lambda row: row['mean_absolute_shap'], reverse=True,
    )
    ranked_chart([row['label'] for row in importance], [row['mean_absolute_shap'] for row in importance],
                 'Importance SHAP par variable métier', 'Moyenne des contributions absolues', output/'shap_importance.png')

    explanation = shap.Explanation(values=local_grouped, base_values=local_baseline,
                                   feature_names=[LABELS[name] for name in FEATURES])
    shap.plots.waterfall(explanation, max_display=len(FEATURES), show=False)
    plt.title('SHAP individuel · exemple à risque élevé', pad=25)
    save_plot(plt.gcf(), output/'shap_waterfall.png')
    return {
        'global_rows': len(sample), 'global_method': 'TreeSHAP sur la classe 1, échantillon stratifié du test.',
        'grouping': 'Somme signée des contributions one-hot par variable, puis moyenne des valeurs absolues.',
        'max_additivity_error': float(np.max(np.abs(reconstructed - predicted))),
        'global_importance': importance,
        'local': {
            'base_value': local_baseline, 'score': local_probability,
            'contributions': [{'feature': name, 'label': LABELS[name], 'contribution': float(value)}
                              for name, value in zip(FEATURES, local_grouped)],
        },
    }


def lime_analysis(bundle, train, example, output, seed):
    columns = list(CAT)
    category_values = {name: list(train[name].drop_duplicates().sort_values()) for name in columns}

    def encode(frame):
        values = frame[FEATURES].copy()
        for name, categories in category_values.items():
            values[name] = values[name].map({value: index for index, value in enumerate(categories)})
        return values.to_numpy(dtype=float)

    def predict(perturbations):
        frame = pd.DataFrame(perturbations, columns=FEATURES)
        frame['tenure'] = np.rint(frame['tenure']).clip(0, 120)
        frame['MonthlyCharges'] = frame['MonthlyCharges'].clip(0, 10000)
        frame['TotalCharges'] = frame['TotalCharges'].clip(0, 1000000)
        for name, categories in category_values.items():
            indices = np.rint(frame[name]).astype(int).clip(0, len(categories) - 1)
            frame[name] = np.asarray(categories)[indices.to_numpy()]
        scores = predict_proba(bundle, frame)
        return np.column_stack([1 - scores, scores])

    training = encode(train)
    instance = encode(example)[0]
    categorical_names = {
        FEATURES.index(name): [str(CATEGORY_LABELS.get(value, value)) for value in categories]
        for name, categories in category_values.items()
    }
    runs = []
    for random_seed in range(seed, seed + 10):
        explainer = LimeTabularExplainer(
            training, feature_names=[LABELS[name] for name in FEATURES],
            categorical_features=list(categorical_names), categorical_names=categorical_names,
            class_names=['Pas de résiliation', 'Résiliation'],
            discretize_continuous=True, random_state=random_seed,
        )
        result = explainer.explain_instance(instance, predict, labels=(1,), num_features=5, num_samples=3000)
        runs.append({
            'seed': random_seed, 'local_r2': float(result.score),
            'local_prediction': float(result.local_pred[0]),
            'weights': {FEATURES[index]: float(weight) for index, weight in result.local_exp[1]},
        })

    anchor = runs[0]['weights']
    representative = [{'feature': name, 'label': LABELS[name], 'weight': weight} for name, weight in anchor.items()]
    ranked_chart([row['label'] for row in representative], [row['weight'] for row in representative],
                 'LIME individuel · poids du modèle local', 'Poids du modèle de substitution', output/'lime_local.png')

    jaccards, same_sign = [], []
    for left, right in combinations((run['weights'] for run in runs), 2):
        shared = left.keys() & right.keys()
        jaccards.append(len(shared) / len(left.keys() | right.keys()))
        same_sign.extend(np.sign(left[name]) == np.sign(right[name]) for name in shared)
    occurrences = []
    for name in FEATURES:
        values = [run['weights'][name] for run in runs if name in run['weights']]
        if values:
            occurrences.append({
                'feature': name, 'label': LABELS[name], 'count': len(values),
                'negative_weights': int(sum(value < 0 for value in values)),
                'positive_weights': int(sum(value > 0 for value in values)),
            })
    occurrences.sort(key=lambda row: row['count'], reverse=True)
    ranked_chart([row['label'] for row in occurrences], [row['count'] for row in occurrences],
                 'Stabilité LIME · variables parmi les cinq premières', 'Nombre de sélections sur 10 graines',
                 output/'lime_stabilite.png')
    return {
        'training_rows': len(training), 'samples_per_seed': 3000, 'features_per_explanation': 5,
        'pair_count': len(jaccards), 'mean_jaccard': float(np.mean(jaccards)), 'min_jaccard': min(jaccards),
        'shared_sign_agreement': float(np.mean(same_sign)) if same_sign else None,
        'local_r2_min': min(run['local_r2'] for run in runs), 'local_r2_max': max(run['local_r2'] for run in runs),
        'representative': representative, 'occurrences': occurrences, 'runs': runs,
    }


def descriptive_plots(bundle, test, permutation, fair_groups, output):
    ranked_chart([LABELS[row['feature']] for row in permutation], [row['mean_ap_decrease'] for row in permutation],
                 'Importance par permutation · ensemble de test', 'Baisse moyenne d’Average Precision',
                 output/'permutation.png', errors=[row['std'] for row in permutation])

    pdp = []
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for name, axis in zip(('Contract', 'tenure', 'MonthlyCharges'), axes):
        categorical = name == 'Contract'
        levels = CAT[name] if categorical else np.unique(np.quantile(test[name], np.linspace(.05, .95, 13)))
        if name == 'tenure':
            levels = np.unique(np.rint(levels)).astype(int)
        elif name == 'MonthlyCharges':
            levels = np.unique(np.round(levels, 2))
        points = []
        for level in levels:
            score = float(predict_proba(bundle, test.assign(**{name: level})).mean())
            points.append({
                'value': level if categorical else float(level),
                'label': CATEGORY_LABELS.get(level, level) if categorical else str(level),
                'mean_score': score,
            })
        if categorical:
            axis.bar([point['label'] for point in points], [point['mean_score'] for point in points], color=TEAL)
        else:
            axis.plot(levels, [point['mean_score'] for point in points], color=BLUE, marker='o', markersize=3)
            axis.set_xlabel('Mois' if name == 'tenure' else 'Unités du jeu IBM')
        axis.set(title=LABELS[name], ylim=(0, 1))
        axis.grid(axis='y', alpha=.20)
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        pdp.append({'feature': name, 'label': LABELS[name], 'test_rows': len(test), 'points': points})
    axes[0].set_ylabel('Score moyen de résiliation')
    fig.suptitle('Dépendance partielle du modèle · classe résiliation', color=INK)
    fig.tight_layout()
    save_plot(fig, output/'pdp.png')

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for axis, attribute, title in zip(axes, ('gender', 'SeniorCitizen'), ('Genre', 'Statut senior')):
        groups = fair_groups[fair_groups.attribute == attribute]
        indexes = np.arange(len(groups))
        axis.bar(indexes - .17, groups.selection_rate, width=.34, color=BLUE, label='Taux de sélection')
        axis.bar(indexes + .17, groups.error_rate, width=.34, color=TEAL, label='Taux d’erreur')
        axis.set_xticks(indexes, groups.group)
        axis.set(title=title, ylim=(0, 1))
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        axis.legend(loc='upper left')
    fig.tight_layout()
    save_plot(fig, output/'equite_groupes.png')
    return pdp
