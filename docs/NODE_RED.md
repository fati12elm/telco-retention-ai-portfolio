# Node-RED · supervision et lancement Prefect

L’image Compose officielle propose son éditeur sur la boucle locale et stocke le journal de transitions dans le volume `node_red_data`. Le fichier [flows.json](../deploy/node-red/flows.json) peut être importé dans un éditeur Node-RED via **Menu → Importer**. Dans Compose, le fichier exporté est déjà monté. Le flux de santé n’a besoin d’aucune clé et utilise uniquement `/health`.

```sh
docker compose -f compose.yaml -f compose.node-red.yaml up -d node-red
export PREFECT_HOME="$PWD/.venv-prefect/state"
export PREFECT_API_URL=http://127.0.0.1:4200/api
.venv-prefect/bin/python -m scripts.prefect_node_red
```

Le serveur Prefect doit être lancé comme décrit dans [MONITORING.md](MONITORING.md), dans un autre terminal. Le lancement Node-RED est manuel et limité au lot IBM fixe. Le workflow suit son exécution via Prefect, et les rapports restent sous `reports/node-red/<run_id>/`. Le lot réel reste sous le calendrier Prefect existant. Le lancement de démonstration est idempotent pour une même date UTC.

```sh
curl -fsS http://127.0.0.1:1880/telco/events
curl -fsS -X POST http://127.0.0.1:1880/telco/demo
curl -fsS http://127.0.0.1:1880/telco/runs/<run_id>
```

Le contrôle s’exécute toutes les 30 secondes. Il confirme le code HTTP, l’état, le chargement du modèle et sa version attendue. Un changement d’état crée une alerte ou un retour à la normale dans le journal, consultable depuis Streamlit.

## Recette

Le journal a enregistré le service en ligne avec la version 2, une alerte pendant l’arrêt contrôlé de FastAPI et le retour à la normale après redémarrage. Un conteneur temporaire attendant une autre version a reçu la réponse réelle v2 et l’a classée comme inattendue. Une requête de lancement contenant un mois arbitraire a renvoyé 400. Deux demandes de démonstration le même jour ont retrouvé le même identifiant de run. Le traitement Prefect de référence a terminé avec 1 409 scores et 200 cibles. Les journaux et sorties se trouvent dans `reports/node-red-revalidation.json`, `reports/node-red-version-anomaly.json` et `reports/node-red/`.

Le panneau Surveillance MLOps affiche séparément Prefect et Node-RED. Les résultats KNIME alimentent la page Performance et explicabilité. Les flows continuent d’utiliser le modèle v2 de FastAPI.
