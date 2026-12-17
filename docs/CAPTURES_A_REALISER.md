# Captures pour la soutenance

Les figures XAI déjà exportées en PNG peuvent être incorporées directement. Utiliser uniquement le lot IBM pseudonymisé et éviter d’afficher les valeurs de la clé API. Les captures ci-dessous sont des éléments à produire pour le rapport.

| Nº | Titre et objectif | Commande ou URL | Résultat attendu | Fichier | Emplacement |
|---:|---|---|---|---|---|
| 1 | Pipeline et versionnement | `.venv/bin/dvc dag` | Graphe préparation, entraînement et évaluation | `01-dag.png` | Reproductibilité |
| 2 | Registre et versions | [MLflow](http://127.0.0.1:5050) → Models → telco-churn | Alias production v2 et previous v1 | `02-registre.png` | Traçabilité |
| 3 | Vue métier | [Streamlit](http://127.0.0.1:8501) → Tableau de bord | Lot IBM, 1 409 clients, version v2 | `03-dashboard.png` | Interface |
| 4 | Prédiction individuelle | [Streamlit](http://127.0.0.1:8501) → Prédiction individuelle → Calculer le risque | Jauge et facteurs du profil saisi | `04-prediction.png` | Interface |
| 5 | Lot de fidélisation | [Streamlit](http://127.0.0.1:8501) → Campagnes → Tester avec le lot IBM | Hypothèses par défaut, 200 cibles, 10 000 MAD consommés et 10 010,41 MAD estimés | `05-campagne.png` | Sujet 18 |
| 6 | Monitoring | [Streamlit](http://127.0.0.1:8501) → Surveillance MLOps | PSI, TVD et seuils, simulation identifiée | `06-monitoring.png` | Surveillance |
| 7 | Déploiement | `docker compose ps` | API et web healthy | `07-compose.png` | Industrialisation |
| 8 | API | [Swagger](http://127.0.0.1:8000/docs) | Routes versionnées, schémas et authentification | `08-swagger.png` | Industrialisation |

| Nº | Titre | Commande ou URL | Résultat attendu | Fichier | Emplacement |
|---:|---|---|---|---|---|
| 9 | Node-RED et Prefect | [Node-RED](http://127.0.0.1:1880) puis lien du run retourné par `POST /telco/demo` | Flow de surveillance et traitement IBM Completed | `09-node-red-prefect.png` | Orchestration |
| 10 | H2O AutoML | Streamlit → Performance et explicabilité | Classement après exécution réelle et rapport disponible | `10-h2o.png` | Comparaison |
| 11 | Workflow KNIME | KNIME → workflow Telco | Nœuds exécutés, Scorer et export natif | `11-knime.png` | Comparaison |
