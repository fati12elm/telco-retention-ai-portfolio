"""Produire un bilan XAI et d’équité du modèle v2 en lecture seule."""
import argparse
from importlib.metadata import version
from itertools import combinations
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from scripts.xai_analysis import CATEGORY_LABELS, LABELS, descriptive_plots, lime_analysis, shap_analysis
from scripts.xai_fairness import fairness_audit
from src.common import ART, CAT, FEATURES, NUM, PROCESSED, RAW, config, dump_json, load_json, predict_proba, sha256
from src.explain import local_explanation


def audit_partitions(bundle, report, partitions, paths, model_path):
    run_id = report['run_id']
    logged_model = Path('mlruns/telco') / run_id / 'artifacts/model/model.pkl'
    checks = {
        'production_export_sha256': sha256(model_path),
        'model_sha256': sha256(logged_model),
        'train_sha256': sha256(paths['train']),
        'validation_sha256': sha256(paths['val']),
        'test_sha256': sha256(paths['test']),
    }
    assert report['export_sha256'] == checks['production_export_sha256']
    assert report['model_sha256'] == checks['model_sha256']
    assert report['test_sha256'] == checks['test_sha256']
    assert bundle['training_sha256'] == report['training_sha256'] == checks['train_sha256']
    assert (bundle['run_id'], bundle['version'], bundle['threshold']) == (run_id, report['version'], report['threshold'])
    groups = [set(part.customerID) for part in partitions.values()]
    assert all(len(part) == len(ids) for part, ids in zip(partitions.values(), groups))
    assert all(a.isdisjoint(b) for a, b in combinations(groups, 2))
    assert set.union(*groups) == set(pd.read_csv(RAW, usecols=['customerID']).customerID)
    assert list(bundle['model'].feature_names_in_) == FEATURES
    assert not set(FEATURES) & {'customerID', 'gender', 'Churn'}
    prep = bundle['model'].named_steps['prep']
    train = partitions['train']
    np.testing.assert_allclose(prep.named_transformers_['num'].mean_, train[NUM].mean(), rtol=1e-12)
    for name, categories in zip(CAT, prep.named_transformers_['cat'].categories_):
        assert set(categories) == set(train[name])
    return {
        'partition_rows': {name: len(part) for name, part in partitions.items()},
        'model_input_columns': FEATURES, 'excluded_columns': ['customerID', 'gender', 'Churn'],
        'customer_overlap': 0, 'preprocessing_matches_training': True, **checks,
    }


def model_card(source, summary):
    fairness = summary['fairness']
    senior = fairness['senior_gap_analysis']
    baselines = summary['shap']['global_importance'][:3]
    leaders = ', '.join(row['label'] for row in baselines)
    perm = ', '.join(LABELS[row['feature']] for row in summary['permutation'][:3])
    low, high = senior['bootstrap_95_selection_gap']
    contract_lines = []
    for row in senior['by_contract']:
        first, second = row['groups']
        contract = CATEGORY_LABELS.get(row['contract'], row['contract'])
        contract_lines.append(
            f"| {contract} | {first['count']} / {second['count']} | "
            f"{first['selection_rate']:.2%} | {second['selection_rate']:.2%} | {row['gap'] * 100:+.2f} pts |"
        )

    group_lines = []
    for attribute in ('gender', 'SeniorCitizen'):
        for row in fairness[attribute]['groups']:
            group_lines.append(
                f"| {row['group']} | {row['count']} | {row['prevalence']:.2%} | "
                f"{row['selection_rate']:.2%} | {row['error_rate']:.2%} | "
                f"{row['false_positive_rate']:.2%} | {row['false_negative_rate']:.2%} |"
            )

    example = summary['shap']['local']
    lime = summary['lime']
    contract_pdp = summary['pdp'][0]['points']
    non_senior, older = fairness['SeniorCitizen']['groups']
    fpr_gap = older['false_positive_rate'] - non_senior['false_positive_rate']
    fnr_gap = older['false_negative_rate'] - non_senior['false_negative_rate']
    lines = [
        source.read_text(encoding='utf-8').rstrip(),
        '', '## Phase 5 — Explicabilité et équité', '',
        f"Le run v{summary['model_version']} a été relu en lecture seule sur le jeu de test figé. "
        f"Les {summary['audit']['partition_rows']['test']} clients sont distincts des partitions d’entraînement "
        "et de validation. Le genre et l’identifiant sont exclus des prédicteurs.",
        '', '### Facteurs et comportements du modèle', '',
        f"La permutation classe en tête {perm}. SHAP, calculé sur {summary['shap']['global_rows']} "
        f"observations stratifiées du test, place en tête {leaders}. La permutation mesure une baisse d’AP "
        "et SHAP répartit les contributions au score. Les classements répondent à des questions différentes.",
        f"Sur un exemple à risque élevé choisi près de la médiane des scores élevés, SHAP part de "
        f"{example['base_value']:.2%} et reconstitue un score de {example['score']:.2%}. "
        "Le graphique local affiche uniquement les variables et leurs contributions.",
        f"LIME sur le même exemple a été répété sur {len(lime['runs'])} graines. "
        f"Le Jaccard moyen des cinq variables les plus contributives est {lime['mean_jaccard']:.3f} "
        f"et l’accord des signes pour les variables communes est {lime['shared_sign_agreement']:.1%}. "
        f"Le R² local va de {lime['local_r2_min']:.3f} à {lime['local_r2_max']:.3f}. "
        "Ce contrôle s’applique à cet exemple et ne garantit pas la stabilité de LIME sur les autres clients.",
        f"Sur le PDP du contrat, le score moyen passe de {contract_pdp[0]['mean_score']:.2%} en mensuel "
        f"à {contract_pdp[1]['mean_score']:.2%} pour un an et {contract_pdp[2]['mean_score']:.2%} pour deux ans. "
        "Les PDP remplacent une variable par une valeur donnée et moyennent les prédictions sur le test. "
        "Les substitutions peuvent produire des combinaisons rares, en particulier entre ancienneté et charges cumulées.",
        '', '### Équité au seuil fixe', '',
        '| Groupe | Effectif | Résiliation observée | Sélection | Erreur | Faux positifs | Faux négatifs |',
        '|---|---:|---:|---:|---:|---:|---:|',
        *group_lines,
        '', 'Le taux de sélection désigne le classement à risque élevé au seuil du modèle. Le ciblage '
        'commercial applique ensuite son propre calcul de gain et un budget. Les taux de faux positifs '
        'et de faux négatifs sont calculés respectivement chez les clients restés et chez ceux qui ont résilié.',
        '', '### Écart de sélection selon le statut senior', '',
        f"L’écart seniors moins non seniors est de **{senior['selection_gap'] * 100:+.2f} points**. "
        f"L’intervalle bootstrap à 95 % est [{low * 100:.2f} ; {high * 100:.2f}] points sur les "
        "prédictions du modèle figé. Il ne mesure pas la variabilité due à un nouvel entraînement.",
        f"La résiliation observée diffère de {senior['prevalence_gap'] * 100:+.2f} points entre les groupes. "
        f"Les seniors ont {fpr_gap * 100:+.2f} points de faux positifs et {fnr_gap * 100:+.2f} points "
        "de faux négatifs par rapport aux non seniors. Le tableau compare ensuite les sélections à contrat identique.",
        '', '| Contrat | Non seniors / seniors | Sélection non seniors | Sélection seniors | Écart |',
        '|---|---:|---:|---:|---:|',
        *contract_lines,
        '', f"Avec les mêmes poids de contrats pour les deux groupes, l’écart descriptif est "
        f"de **{senior['contract_standardized_gap'] * 100:+.2f} points**. "
        "Cette standardisation ne tient compte que du contrat et ne permet pas d’attribuer l’écart au statut senior. "
        "Les cellules de faible effectif doivent être lues avec prudence.",
        '', '### Confidentialité et limites', '',
        "- Les exports XAI contiennent des statistiques agrégées et des contributions locales. Ils excluent les identifiants et le profil complet du client illustré.",
        "- Le statut senior entre dans le modèle. Avant un usage réel, vérifier la justification de cette variable, les effets des variables proxy et le coût des erreurs par groupe. Maintenir une revue humaine des décisions de contact.",
        "- Le jeu IBM est statique et ne valide ni la stabilité dans le temps, ni la représentativité du Maroc. Les scores ne sont pas des probabilités calibrées garanties.",
        "- SHAP, LIME, permutation et PDP décrivent le comportement du modèle. Ils ne mesurent ni un effet causal sur la résiliation ni l’efficacité d’une offre.",
    ]
    return '\n'.join(lines) + '\n'


def generate(output):
    output.mkdir(parents=True, exist_ok=True)
    model_path = ART/'active.joblib'
    source = Path('reports/phase3/active')
    base_report = load_json(source/'evaluation.json')
    bundle = joblib.load(model_path)
    paths = {name: PROCESSED/f'{name}.csv' for name in ('train', 'val', 'test')}
    partitions = {name: pd.read_csv(path) for name, path in paths.items()}
    audit = audit_partitions(bundle, base_report, partitions, paths, model_path)
    test = partitions['test']
    scores = predict_proba(bundle, test)
    prediction = scores >= bundle['threshold']
    high_risk = np.flatnonzero(prediction)
    selected = high_risk[np.argmin(np.abs(scores[high_risk] - np.median(scores[high_risk])))]
    profile = test.iloc[[selected]][FEATURES]
    seed = config()['seed']

    fairness, groups = fairness_audit(test, prediction, seed)
    for attribute in ('gender', 'SeniorCitizen'):
        np.testing.assert_allclose(
            fairness[attribute]['absolute_gap']['selection_rate'],
            base_report['fairness'][attribute]['selection_rate_gap'], rtol=0, atol=1e-12,
        )
    shap_data = shap_analysis(bundle, test, profile, output, seed)
    print('SHAP calculé et additivité vérifiée.', flush=True)
    lime = lime_analysis(bundle, partitions['train'], profile, output, seed)
    permutation = base_report['global_explanation']
    pdp = descriptive_plots(bundle, test, permutation, groups, output)
    groups.to_csv(output/'equite_groupes.csv', index=False)
    pd.DataFrame([
        {'contract': row['contract'], 'selection_gap': row['gap'], **group}
        for row in fairness['senior_gap_analysis']['by_contract'] for group in row['groups']
    ]).to_csv(output/'equite_senior_par_contrat.csv', index=False)
    pd.DataFrame([{'feature': row['feature'], **point} for row in pdp for point in row['points']]).to_csv(output/'pdp.csv', index=False)
    summary = {
        'schema_version': 1, 'model_version': bundle['version'], 'run_id': bundle['run_id'],
        'threshold': bundle['threshold'], 'libraries': {name: version(name) for name in ('shap', 'lime', 'fairlearn')},
        'audit': audit, 'permutation': permutation, 'shap': shap_data, 'lime': lime, 'pdp': pdp, 'fairness': fairness,
        'perturbation': local_explanation(bundle, profile.iloc[0].to_dict()),
        'local_example_selection': 'Score le plus proche de la médiane parmi les scores au-dessus du seuil.',
    }
    dump_json(output/'xai-data.json', summary)
    (output/'MODEL_CARD.md').write_text(model_card(source/'MODEL_CARD.md', summary), encoding='utf-8')
    print(f"Fairlearn · écart de sélection senior : {fairness['senior_gap_analysis']['selection_gap'] * 100:+.2f} pts.", flush=True)
    print(f'LIME · Jaccard moyen : {lime["mean_jaccard"]:.3f}, accord des signes : {lime["shared_sign_agreement"]:.1%}.')
    print(f'Rapports et graphiques disponibles dans {output}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('reports/phase5'))
    generate(parser.parse_args().output)
