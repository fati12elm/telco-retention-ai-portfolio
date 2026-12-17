# Déploiement et démarrage rapide

Sur macOS, démarrer Docker Desktop et utiliser le terminal VS Code depuis la racine du projet.

```sh
source .venv/bin/activate
docker compose up -d --build --wait api web
docker compose ps
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8501/_stcore/health
```

Si le terminal ne trouve pas les binaires Docker Desktop, préfixer la commande sur macOS avec `PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"`. La clé vient de `.env`. Utiliser [l’interface](http://127.0.0.1:8501), [Swagger](http://127.0.0.1:8000/docs) et [MLflow](http://127.0.0.1:5050).

Sur Windows, utiliser Docker Desktop en mode conteneurs Linux, PowerShell en racine du projet et `& .venv/Scripts/Activate.ps1` avec un environnement Windows Python 3.11. Les commandes Docker Compose sont identiques. Le déploiement Windows reste à tester.

## Kubernetes · complément TP09 sans exécution

Les manifests [API](../deploy/kubernetes/api.yaml) décrivent un Deployment non root, un Service interne et des probes. Dans un cluster de test, charger l’image locale, créer un Secret `telco-api` à partir d’une clé dédiée, puis préparer un PVC `telco-model` contenant `active.joblib` avec des permissions lisibles par l’UID 10001. Une deuxième version d’image ou d’export doit être validée avant de répéter un rollback.

```sh
kind load docker-image telcochurn_mlops-api:latest
kubectl apply -f deploy/kubernetes/api.yaml
kubectl rollout status deployment/telco-api
kubectl port-forward service/telco-api 8000:8000
kubectl scale deployment/telco-api --replicas=2
kubectl rollout undo deployment/telco-api
```

La mise à l’échelle suppose que le volume puisse être lu par les deux pods. La limite de débit FastAPI est appliquée par processus.

## Remise privée au professeur

Garder le dépôt Git avec son historique, le DOCX de référence si sa transmission est autorisée, les verrous, le pipeline DVC et les pointeurs. Un partage du code seul doit inclure les instructions pour récupérer les objets DVC. Le remote actuel est propre à la machine. Rendre une copie autorisée de ce stockage accessible au professeur ou convenir d’un remote privé, puis configurer ce chemin en local et exécuter `dvc pull`, `dvc status` et `dvc repro --dry`. Le jeu IBM et ses dérivés demandent une confirmation des conditions de redistribution. Si l’accès aux objets n’est pas accordé, le professeur peut récupérer le jeu à la source et reconstruire les artefacts, sous réserve de disposer des dépendances.

| Élément | Contenu et contrôle de réception |
|---|---|
| Artefacts DVC | Les 11 fichiers du pipeline couvrent le CSV pseudonymisé, la provenance, les partitions, le candidat et les rapports versionnés. Comparer les SHA-256 après restauration. |
| Recette et registre historique | Prévoir séparément un instantané cohérent de `mlflow.db` et son stockage d’artefacts (`mlruns/`), l’export `artifacts/active.joblib`, `artifacts/monitor.json` et les rapports nécessaires à Streamlit. Examiner les URI de stockage de MLflow et rétablir leur accès avant de tester le registre sur le poste de réception. Une copie brute vers un chemin différent demande cette vérification. |
| KNIME | Prévoir l’export natif et, si autorisés, les CSV KNIME et le rapport associé. L’original contient trois chemins absolus et des métadonnées d’auteur. Préparer une copie réexportée à chemins relatifs depuis KNIME et la rejouer avant transfert. [Procédure KNIME](KNIME.md) |
| Secrets et données | Créer la configuration locale depuis `.env.example` avec une nouvelle clé. Exclure `.env`, `.dvc/config.local`, les espaces personnels KNIME, les vrais lots clients et les métadonnées locales superflues. Vérifier séparément les artefacts des run stores, qui sont hors Git. |

Aucun transfert n’a été effectué lors de l’audit.
