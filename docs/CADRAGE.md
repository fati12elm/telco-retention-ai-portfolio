# J1 — Cadrage métier du sujet 18

**Problème :** une société télécom souhaite identifier les clients présentant un risque de résiliation pour préparer une campagne de rétention mensuelle à budget limité. L'application est une aide à la décision, non un outil de traitement discriminatoire ou de décision automatique.

**Cible :** Churn (Yes/No), score de risque individuel. Les données statiques d'IBM constituent une base d'apprentissage académique. Absence de dates : une validation temporelle réelle ne peut pas être revendiquée.

**Critères proposés :** Average Precision (aire résumée sous la courbe précision-rappel) ≥ 0,45 et F1 ≥ 0,55 sur un test indépendant, à comparer au dummy et à l'AutoML. L’AP privilégie la qualité du classement de la classe minoritaire (26,5 %). Son plancher de 0,45 vise une amélioration substantielle sur l’AP du Dummy (0,2654 en validation). Le F1 minimal de 0,55 fixe un compromis entre les relances pertinentes et la couverture des résiliations. Ce sont des seuils de recette académique. Le seuil de décision 0,37 est choisi sur la validation. Sur le test indépendant, v2 atteint AP 0,6368 et F1 0,6256.

**Succès opérationnel :** une API valide et authentifiée répond, une campagne respecte le budget, les exports sont reproductibles, le dashboard indique la version et gère les erreurs, la simulation de dérive déclenche une alerte et un rollback change la version réellement chargée. Les preuves de recette sont recensées dans [VALIDATION.md](VALIDATION.md).

**Hypothèses métier :** 10 000 MAD / mois de budget, 50 MAD / offre, 100 MAD / mois de marge, horizon 6 mois et effet supposé de 25 %. Comparer 10 %, 25 %, 40 % d'efficacité. Le modèle prédit le risque et non l'effet causal d'une offre. Une expérimentation randomisée permettrait de mesurer l'effet de rétention. Des clients à haut risque peuvent rester insensibles à une offre. Les résultats économiques sont des scénarios, pas des gains réels.

**Responsabilité :** accès limité, données pseudonymisées, aucune donnée personnelle réelle dans Git, revue humaine avant contact, audit par genre et statut senior. Les variables proxy et effets éventuels doivent être analysés. La loi 09-08 et les obligations organisationnelles doivent être vérifiées pour toute utilisation réelle. Ce prototype n'est pas une certification de conformité.
