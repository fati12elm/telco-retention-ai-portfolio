# Contrôles de dérive et reprise

Le modèle embarque les distributions de référence calculées sur l’entraînement. Le PSI compare les proportions dans les intervalles numériques de référence avec un plancher de (10^{-6}) pour les cases vides. La TVD mesure la moitié de la somme des écarts absolus entre les proportions catégorielles. Les seuils de revue sont 0,20 pour le PSI et 0,15 pour la TVD. Ils servent à déclencher une investigation. La sensibilité dépend de la variable, de l’échantillon et de la saisonnalité. Les lots de moins de 100 clients portent un avertissement.

```sh
.venv/bin/python -m scripts.monthly --input reports/2026-12/demo_batch.csv --month 2026-12 --demo --output reports/final-monthly-demo
.venv/bin/python -m src.monitor --input reports/2026-12/demo_batch.csv --simulate --output reports/final-monitor-simulated.json
```

L’exécution de démonstration sur 1 409 clients n’a levé aucune alerte. La simulation a déclenché des alertes sur les charges mensuelles (PSI 3,7959) et le contrat (TVD 0,4547). Ces deux rapports sont distincts du rapport actif. La simulation augmente les charges mensuelles et remplace les types de contrats par le contrat mensuel.

Après une alerte, contrôler le schéma, les volumes, les catégories et la provenance du lot. Confirmer la tendance sur de nouveaux lots et collecter des observations étiquetées avant d’envisager un réentraînement. Comparer le candidat sur validation, puis sur un test indépendant avec critères fixés à l’avance. La procédure de registre et la répétition v2 → v1 → v2 sont documentées dans le [README](../README.md) et dans `reports/monitoring_rollback.json`. La répétition sur IBM constitue un exercice technique.

## Prefect local

L’environnement dédié est distinct de celui de l’API. Prefect 3.6.22 prend en charge Python 3.11. FastAPI 0.115.12 est fixé pour conserver la compatibilité de l’API interne de Prefect. [Métadonnées PyPI de Prefect](https://pypi.org/project/prefect/3.6.22/)

```sh
.venv/bin/python -m venv .venv-prefect
.venv-prefect/bin/python -m pip install -r requirements-prefect-lock.txt
export PREFECT_HOME="$PWD/.venv-prefect/state"
export PREFECT_SERVER_ANALYTICS_ENABLED=false
.venv-prefect/bin/prefect server start --host 127.0.0.1 --port 4200
```

Dans un second terminal depuis la racine du projet :

```sh
export PREFECT_HOME="$PWD/.venv-prefect/state"
export PREFECT_API_URL=http://127.0.0.1:4200/api
.venv-prefect/bin/python -m scripts.prefect_monthly --input reports/2026-12/demo_batch.csv --month 2026-12 --output reports/repetition-prefect --demo
.venv-prefect/bin/python -m scripts.prefect_monthly --serve
```

Le [run de recette](http://127.0.0.1:4200/runs/flow-run/01b5c16e-5839-48ac-a428-2e09c772a0bb) a terminé la validation du fichier, le scoring et ciblage, puis le contrôle des rapports en état Completed. Il retrouve 1 409 scores, 200 cibles et le modèle v2. Le contrôle des rapports peut retenter deux fois en cas d’échec. Le traitement manque volontairement de retry sur les erreurs de validation et ne publie pas un deuxième résultat par-dessus un dossier existant.

Les déploiements locaux sont servis sur [Prefect](http://127.0.0.1:4200/deployments). Le dépôt mensuel est recherché à 8 h le premier du mois, dans `data/incoming/AAAA-MM.csv`. La surveillance des rapports publiés est planifiée chaque jour à 9 h. Le fuseau est Africa/Casablanca. Le serveur et le processus `--serve` doivent rester actifs pour exécuter les échéances. En l’absence de nouveau lot, la tâche se termine avec un journal informatif.

Après un redémarrage du Mac, redémarrer le serveur Prefect puis ses deux processus de service depuis la racine du projet. Lancer `scripts.prefect_monthly --serve` pour les planifications et `scripts.prefect_node_red` pour la démonstration à la demande. Le journal Node-RED et la base Prefect utilisent leurs volumes ou répertoires locaux persistants. Voir [Node-RED](NODE_RED.md).
