# Audit académique du sujet 18

## Actualisation finale

- Dépôt académique GitHub privé publié.
- Déploiement Railway réalisé avec Node-RED et Prefect.
- Validation Kubernetes locale terminée.
- Application Android testée et APK Release signé.
- Workflow KNIME portable réimporté et exécuté avec succès
  dans un autre emplacement du même Mac.
- Audit Gitleaks sans détection sur le code publié.
- Dernière recette isolée d'authentification : 25/25 tests.

Les tableaux historiques ci-dessous sont complétés par cette actualisation.

Le bonus Cloud reste soumis aux conditions de disponibilité
pendant la soutenance et à l'évaluation du professeur.

La redistribution des données IBM et l'accès du professeur
aux ressources DVC restent à organiser.

Google Sign-In Android n'est pas validé.

Voir [la documentation finale](INSTALLATION_FINALE.md).


Référence lue intégralement. [Catalogue officiel, année 2026–2027](40-mini-projets-MLOps.docx). L’audit s’appuie sur le mode d’emploi, le socle commun, le barème, la fiche 18 et les annexes A à C. Les points indiqués sont ceux du barème officiel. L’évaluation et la note relèvent du professeur.

## Dix exigences du socle commun

| Exigence officielle | Preuve | Fichier ou trace | Statut | Limitation |
|---|---|---|---|---|
| 1. Cadrage écrit, problème, métrique justifiée et succès chiffré | Cibler la rétention à budget contraint. AP choisie pour la classe de résiliation minoritaire. Objectifs AP ≥ 0,45 et F1 ≥ 0,55 sur test. v2 atteint 0,6368 et 0,6256 | [Cadrage](CADRAGE.md), `params.yaml`, `reports/final-active-evaluation/evaluation.json` | Vérifié | Seuil 0,37 choisi sur validation. Données statiques |
| 2. Chaîne documentée et environnement figé | Verrous Python du noyau, XAI, Prefect et H2O, contraintes Docker, vérification des installations | `requirements-lock.txt`, `requirements-xai-lock.txt`, `requirements-prefect-lock.txt`, `requirements-h2o-recipe.lock`, `constraints-docker.txt` | Vérifié sur macOS arm64 | Rejeu sur une autre machine à organiser |
| 3. Au moins 15 exécutions comparables, registre et promotion par alias | 17 runs sur la validation commune avec paramètres, métriques et artefacts. Registre `telco-churn`, production v2 et previous v1. Promotion et rollback éprouvés en copie | `mlflow.db`, `artifacts/experiments.csv`, `src/registry.py`, `reports/phase3/registry-rehearsal.txt` | Vérifié | H2O et KNIME sont deux runs supplémentaires, séparés du décompte des 17 |
| 4. Données versionnées, pipeline DVC rejouable et démonstration du cache | Trois étapes, lock cohérent, cache synchronisé, restauration de 11 sorties en copie et rejeu complet déjà réalisé en copie | `dvc.yaml`, `dvc.lock`, `data/raw/*.dvc`, `reports/phase2/cache-restoration.txt`, [Validation](VALIDATION.md) | Vérifié localement | Stockage DVC à rendre accessible au professeur |
| 5. Baseline et recherche automatique comparées et commentées | AP validation de 0,2654 pour Dummy, 0,6746 pour FLAML, 0,6759 pour H2O et 0,6756 pour RF | `reports/phase4/performance-data.json`, [H2O](H2O.md), [KNIME](KNIME.md) | Vérifié | Séparer les classements sur validation des résultats sur test indépendant |
| 6. Explication globale et locale, écart entre groupes et fiche modèle | SHAP, permutation, LIME, PDP et facteurs locaux dans l’API. Écart de sélection senior/non senior de 31,38 points, analyse complémentaire par genre | `reports/phase5/`, `src/explain.py`, [Fiche modèle](../MODEL_CARD.md) | Vérifié | Écarts descriptifs, contributions associatives |
| 7. Image construite, ordonnée pour le cache, conteneur démarré et testé | Dépendances copiées avant le code, services sains et parité sur profil de recette | `Dockerfile`, `Dockerfile.web`, `compose.yaml`, `compose.node-red.yaml` | Vérifié | Démonstration en boucle locale |
| 8. Service avec validation, authentification, tests et latence mesurée | Schémas Pydantic, clé API, tests HTTP 200/401/422/429. 100 requêtes Docker, 5 workers, 0 erreur, p50 469,21 ms et p95 585,20 ms | `api/main.py`, `tests/`, `scripts/latency.py`, `reports/final-hardened-http-latency.json` | Vérifié | Mesure HTTP locale avec explication, sans objectif de latence chiffré propre au sujet 18 |
| 9. Application web ou mobile utilisable, erreurs et hors ligne | Sept pages Streamlit, formulaires, version v2, CSV invalides et perte/reprise API testés | `webapp/`, [Validation](VALIDATION.md) | Vérifié | Hors ligne, les derniers résultats disponibles restent consultables |
| 10. Dérive, seuils d’alerte, réentraînement et retour arrière | PSI 0,20 et TVD 0,15, simulation avec deux alertes, procédure et répétition isolée du réentraînement, rollback v2 → v1 → v2 | `params.yaml`, `reports/final-monitor-simulated.json`, `reports/retraining_rehearsal.json`, `reports/monitoring_rollback.json`, [Monitoring](MONITORING.md) | Vérifié en démonstration | Nouveau lot étiqueté nécessaire pour une mise à jour opérationnelle |

## Huit critères du barème

| Critère officiel | Points | Preuve et fichiers | Statut | Limitation |
|---|---:|---|---|---|
| Reproductibilité | 3 | Git régulier, verrous, DVC et restauration isolée. [Remise](DEPLOIEMENT.md) | Vérifié localement | Accès du professeur et rejeu sur son poste à confirmer |
| Traçabilité | 3 | 17 runs comparables, promotion et rollback. `reports/phase3/registry-rehearsal.txt` | Vérifié | Remise distincte de l’instantané MLflow et des artefacts |
| Pertinence du modèle | 3 | AP justifiée, Dummy, FLAML, H2O, KNIME, choix sur validation et test v2 distinct. [Cadrage](CADRAGE.md), [Validation](VALIDATION.md) | Vérifié | Effet métier d’une offre inconnu |
| Industrialisation | 3 | Docker, API authentifiée, 34 tests, relevé HTTP réel. [API](API.md), [Validation](VALIDATION.md) | Vérifié localement | Résultats liés au Mac et à la charge de recette |
| Surveillance | 2 | Seuils, simulation, alertes, procédure et répétition isolée. [Monitoring](MONITORING.md) | Vérifié en démonstration | Pas de nouvelles données réelles étiquetées |
| Responsabilité | 2 | XAI, équité, fiche modèle, pseudonymisation du jeu IBM et revue humaine. [Fiche modèle](../MODEL_CARD.md), [Données](DATASET.md) | Mesures du prototype vérifiées | Formalités, droits, conservation et sécurité à confirmer avant tout traitement réel d’abonnés |
| Interface | 2 | Streamlit, version visible, reprise après erreur. `webapp/`, [Validation](VALIDATION.md) | Vérifié | Recette locale |
| Documentation et soutenance | 2 | README, diagramme et scénario conforme aux créneaux. [Architecture](ARCHITECTURE.md), [Soutenance](SOUTENANCE.md) | Dossier prêt | Démonstration et questions du jury à réaliser |
| Bonus en ligne | +2 | Déploiement local avec supervision | Hors périmètre de remise actuelle | Service publié pendant toute la soutenance et surveillance à jour requis |

## Sujet 18, jalons et annexes

| Exigence officielle | Preuve | Fichier | Statut | Limitation |
|---|---|---|---|---|
| Sujet 18 · lot mensuel | CLI, interface et Prefect sur lot IBM sans cible, 1 409 scores | `scripts/monthly.py`, `scripts/prefect_monthly.py`, `reports/final-prefect-demo/` | Vérifié en démonstration | Données statiques et période de simulation |
| Sujet 18 · fichier de ciblage et budget | 200 cibles, 10 000 MAD engagés à 50 MAD par offre et export CSV | `reports/final-monthly-demo/targeting.csv`, `src/campaign.py` | Vérifié | Coût uniforme par offre |
| Sujet 18 · gain net avec marge et coût | 10 010,41 MAD estimés sous effet supposé de 25 %, marge de 100 MAD/mois et horizon de 6 mois | `reports/final-monthly-demo/campaign_summary.json`, [README](../README.md) | Vérifié | Calcul de scénario à sensibilité documentée |
| Sujet 18 · distinguer risque et effet de l’action | Le score estime l’attrition. L’efficacité de l’offre est une hypothèse. Un essai avec témoin est requis pour estimer l’effet causal | [Cadrage](CADRAGE.md), [README](../README.md) | Vérifié | Le classement par gain peut coïncider avec le risque sous des hypothèses uniformes |
| J1 · cadrage, données chargées et versionnées, métrique, succès | Cadrage et pointeurs DVC | `params.yaml`, [Cadrage](CADRAGE.md), [Données](DATASET.md) | Livrables disponibles | Validation de la semaine de remise non auditée |
| J2 · DVC, comparaison et promotion | Pipeline, expérience commune et alias actifs | `dvc.yaml`, `dvc.lock`, `mlflow.db` | Livrables disponibles | Même réserve sur la date de remise |
| J3 · API conteneurisée, tests et interface | Images, API testée, Streamlit | `compose.yaml`, `tests/`, `webapp/` | Livrables disponibles | Même réserve sur la date de remise |
| J4 et annexe C · dérive, XAI, fiche modèle et 20 minutes | Preuves et plan dans l’ordre officiel | [Soutenance](SOUTENANCE.md), [Fiche modèle](../MODEL_CARD.md) | Préparé | Présentation en direct et questions à réaliser |
| Annexe A · source ou collecte documentée | IBM Telco, date de téléchargement, empreintes et origine consignées | `data/raw/provenance.json`, [Données](DATASET.md) | Provenance vérifiée | Date de collecte inconnue. Licence Apache-2.0 déclarée pour le code pattern IBM, droits de redistribution du CSV à confirmer |
| Annexe B · déclaration IA et citation si notebook repris | Usages de ChatGPT et Codex identifiés par étape. La source IBM est citée pour le jeu de données | [README](../README.md) | Documenté | Le binôme doit pouvoir expliquer les travaux et signaler toute reprise non encore déclarée |
| Annexe B · protection des personnes et revue humaine | Pseudonymes IBM, exclusion des données et secrets de Git, revue avant contact. [CNDP](https://www.cndp.ma/conditions/) | [Données](DATASET.md), [Fiche modèle](../MODEL_CARD.md), `.gitignore` | Mesures documentées pour le prototype | Aucune certification juridique. Pseudonymisation et accès restreint restent nécessaires pour tout lot réel |
| Organisation et dépôt partagé | Historique Git par jalons et procédure de remise privée | [Déploiement](DEPLOIEMENT.md) | Historique vérifié | Accès professeur, composition du binôme et inscription non confirmés par le dépôt |
| Portabilité KNIME · vérification du projet | Workflow exécuté, score importé, procédure relative documentée | `reports/knime/Telco.knwf`, [KNIME](KNIME.md) | Recette locale vérifiée | Trois chemins absolus dans l’original, reconfiguration graphique et rejeu sur autre poste à valider |

Kubernetes et une application mobile ne sont pas exigés au titre du socle ou du sujet 18. Le parcours web est utilisé pour la soutenance. H2O, KNIME, Prefect et Node-RED complètent les preuves du projet.
