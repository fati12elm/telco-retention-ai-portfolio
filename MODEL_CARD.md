# Fiche modèle — Telco Churn

- Modèle : rf_depth_6
- Version : 2
- Run MLflow : c3eed3c4f19e40268081d227d1300ea5
- SHA256 du jeu de test : cbaaa3ff4a09b31483de64ae2bb52fa2b29bb708ee222840401f142a453f4129
- SHA256 du modèle MLflow : 8e16f861a76d53f187bcfaa14141afdc5fd7a62079f28b0b7fec89f3754b41a3
- Seuil (validation) : 0.370
- SHA256 entraînement : d9477f536831c57c18071aebbc9934cce6687524ca5a146e98dd909442868672
- Test indépendant : 1409 lignes
- Critères atteints : True

## Performances test
- average_precision: 0.6368
- roc_auc: 0.8325
- f1: 0.6256
- precision: 0.5617
- recall: 0.7059
- brier: 0.1408

## Usage et limites
Aide à la fidélisation, pas de refus automatique de service ni de tarification personnalisée. Revue humaine avant contact. Données IBM d’exemple, non représentatives du Maroc; pas de validation temporelle possible sans dates. Un score n’est pas une probabilité calibrée garantie.
Les variations locales sont des perturbations univariées, non causales. Importance globale par permutation. Le genre est exclu des entrées du modèle mais utilisé pour l’audit; seniorité incluse et auditée.
Les écarts observés ne prouvent ni absence ni présence de discrimination; examiner les effectifs, les proxys et les causes.

## Équité
- gender: écart rappel=0.0012728166854696354, écart sélection=0.05346915744715153
- SeniorCitizen: écart rappel=0.10784313725490191, écart sélection=0.3138003790723456

## Surveillance
PSI/TVD, revue des alertes, collecte de labels, nouvelle validation avant promotion, rollback par alias. Données pseudonymisées, pas de données personnelles réelles dans Git.

## Phase 5 — Explicabilité et équité

Le run v2 a été relu en lecture seule sur le jeu de test figé. Les 1409 clients sont distincts des partitions d’entraînement et de validation. Le genre et l’identifiant sont exclus des prédicteurs.

### Facteurs et comportements du modèle

La permutation classe en tête Contrat, Ancienneté, Charges cumulées. SHAP, calculé sur 256 observations stratifiées du test, place en tête Contrat, Accès Internet, Ancienneté. La permutation mesure une baisse d’AP et SHAP répartit les contributions au score. Les classements répondent à des questions différentes.
Sur un exemple à risque élevé choisi près de la médiane des scores élevés, SHAP part de 26.53% et reconstitue un score de 51.26%. Le graphique local affiche uniquement les variables et leurs contributions.
LIME sur le même exemple a été répété sur 10 graines. Le Jaccard moyen des cinq variables les plus contributives est 0.844 et l’accord des signes pour les variables communes est 100.0%. Le R² local va de 0.661 à 0.690. Ce contrôle s’applique à cet exemple et ne garantit pas la stabilité de LIME sur les autres clients.
Sur le PDP du contrat, le score moyen passe de 32.19% en mensuel à 19.06% pour un an et 13.26% pour deux ans. Les PDP remplacent une variable par une valeur donnée et moyennent les prédictions sur le test. Les substitutions peuvent produire des combinaisons rares, en particulier entre ancienneté et charges cumulées.

### Équité au seuil fixe

| Groupe | Effectif | Résiliation observée | Sélection | Erreur | Faux positifs | Faux négatifs |
|---|---:|---:|---:|---:|---:|---:|
| Femmes | 714 | 28.99% | 35.99% | 24.09% | 21.89% | 29.47% |
| Hommes | 695 | 24.03% | 30.65% | 20.72% | 17.99% | 29.34% |
| Non seniors | 1170 | 23.25% | 28.03% | 19.83% | 16.04% | 32.35% |
| Seniors | 239 | 42.68% | 59.41% | 35.15% | 45.26% | 21.57% |

Le taux de sélection désigne le classement à risque élevé au seuil du modèle. Le ciblage commercial applique ensuite son propre calcul de gain et un budget. Les taux de faux positifs et de faux négatifs sont calculés respectivement chez les clients restés et chez ceux qui ont résilié.

### Écart de sélection selon le statut senior

L’écart seniors moins non seniors est de **+31.38 points**. L’intervalle bootstrap à 95 % est [24.52 ; 37.93] points sur les prédictions du modèle figé. Il ne mesure pas la variabilité due à un nouvel entraînement.
La résiliation observée diffère de +19.43 points entre les groupes. Les seniors ont +29.22 points de faux positifs et -10.78 points de faux négatifs par rapport aux non seniors. Le tableau compare ensuite les sélections à contrat identique.

| Contrat | Non seniors / seniors | Sélection non seniors | Sélection seniors | Écart |
|---|---:|---:|---:|---:|
| Mensuel | 614 / 172 | 53.09% | 82.56% | +29.46 pts |
| Un an | 245 / 39 | 0.82% | 0.00% | -0.82 pts |
| Deux ans | 311 / 28 | 0.00% | 0.00% | +0.00 pts |

Avec les mêmes poids de contrats pour les deux groupes, l’écart descriptif est de **+16.27 points**. Cette standardisation ne tient compte que du contrat et ne permet pas d’attribuer l’écart au statut senior. Les cellules de faible effectif doivent être lues avec prudence.

### Confidentialité et limites

- Les exports XAI contiennent des statistiques agrégées et des contributions locales. Ils excluent les identifiants et le profil complet du client illustré.
- Le statut senior entre dans le modèle. Avant un usage réel, vérifier la justification de cette variable, les effets des variables proxy et le coût des erreurs par groupe. Maintenir une revue humaine des décisions de contact.
- Le jeu IBM est statique et ne valide ni la stabilité dans le temps, ni la représentativité du Maroc. Les scores ne sont pas des probabilités calibrées garanties.
- SHAP, LIME, permutation et PDP décrivent le comportement du modèle. Ils ne mesurent ni un effet causal sur la résiliation ni l’efficacité d’une offre.

## Confidentialité et usage opérationnel

Le démonstrateur utilise le jeu d’exemple IBM. Les exports de ciblage contiennent des pseudonymes et restent locaux. Le code journalise le statut, la route, la durée et un identifiant de requête, sans journaliser les valeurs des champs. La clé API est fournie par l’environnement. Les revues Fairlearn ne nécessitent aucun nom ni coordonnée d’abonné.

Avec des abonnés réels, l’opérateur doit définir la finalité, les données strictement nécessaires, les personnes habilitées et les durées de conservation. Les pseudonymes peuvent rester des données personnelles lorsqu’une personne demeure identifiable. Les formalités applicables et l’information des personnes doivent être examinées avant tout usage réel. La fiche documente des mesures techniques et ne vaut pas certification de conformité. [Conditions de la CNDP](https://www.cndp.ma/conditions/) · [Texte officiel de la loi 09-08](https://www.cndp.ma/textes-et-lois/)
