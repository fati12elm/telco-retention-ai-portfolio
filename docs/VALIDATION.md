# Validation locale du sujet 18

Exécution du 8 décembre 2026 sur macOS 26.4.1, Apple Silicon, CPU, Python 3.11.18. Les versions Python installées sont dans [requirements-lock.txt](../requirements-lock.txt).

| Exigence | Résultat vérifié | Preuve locale |
|---|---|---|
| Cadrage métier et critères | AP ≥ 0,45 et F1 ≥ 0,55 sur le test indépendant. Le seuil de classification est choisi sur la validation. | [Cadrage](CADRAGE.md), [paramètres](../params.yaml) |
| Environnement | `pip check` sans conflit, compilation Python réussie. FLAML charge avec `libomp` sur ce Mac. | [Dépendances verrouillées](../requirements-lock.txt) |
| Données IBM et DVC | 7 043 clients, split stratifié de 4 225 / 1 409 / 1 409. Identifiants disjoints, empreinte source vérifiée. Un second `dvc repro` confirme les étapes à jour. Le CSV brut pseudonymisé et le tableau d’expériences ont été restaurés à l’identique dans des dossiers temporaires. | [Pointeur IBM](../data/raw/telco.csv.dvc), [dvc.lock](../dvc.lock), `artifacts/experiments.csv` |
| Entraînement et registre | 17 runs terminés, dont 16 configurations classiques et FLAML. L’alias `production` désigne Random Forest profondeur 6 (v2). L’alias `previous` désigne FLAML AutoML (v1). | `artifacts/experiments.csv`, MLflow local sur le port 5050 |
| Évaluation, explications et équité | Sur les 1 409 lignes de test, AP **0,6368**, F1 **0,6256**, ROC AUC **0,8325**. Seuil **0,37**. Les explications globale et locale et les audits par genre et statut senior sont disponibles. L’écart de taux de sélection par statut senior est de **31,38 points de pourcentage**. | `reports/active_evaluation/evaluation.json`, `reports/active_evaluation/MODEL_CARD.md` |
| Docker, API et Swagger | Deux services démarrés en local sur Apple Silicon. Utilisateurs non root, modèle monté en lecture seule. Swagger et prédiction 200, erreurs 401 pour la clé et 422 pour une entrée invalide vérifiées par HTTP. | `docker compose ps`, `/docs`, `/openapi.json` |
| Tests et latence | **14 tests pytest passés** sur une fixture synthétique, avec 6 avertissements de dépréciation. **100/100** requêtes HTTP réussies avec 5 workers sur le modèle IBM, médiane **428,5 ms**, p95 **457,0 ms**. La mesure inclut l’explication locale. | `python -m pytest -q`, `reports/latency.json` |
| Streamlit | Prédiction v2, trois facteurs, erreur d’authentification et coupure réelle de FastAPI vérifiées avec AppTest. La saisie et le dernier résultat réussi sont conservés et un nouveau résultat arrive après redémarrage. | Application locale sur le port 8501 |
| Campagne mensuelle | Commande complète `scripts.monthly` vérifiée. Sur 1 409 clients de démonstration, 200 offres et 10 000 MAD de coût. L’export Streamlit via l’API correspond à l’export de la commande locale. | `reports/2026-12/` |
| Dérive et alertes | Aucune alerte sur le lot de référence. La simulation déclenche des alertes sur les charges mensuelles (PSI **3,7959**) et le contrat (TVD **0,4547**). L’alerte apparaît dans Streamlit. | `artifacts/monitor.json`, `reports/monitor_simulated.json` |
| Rollback et réentraînement | Les réponses de prédiction confirment v2 → v1 → v2. Le rapport associé à une autre version est signalé. Un nouvel import des mêmes données IBM a permis de répéter les 17 runs et la promotion dans une base séparée. | `reports/monitoring_rollback.json`, `reports/retraining_rehearsal.json` |
| Historique et données | Commits réels sur `main`. Git suit le code, les configurations et les pointeurs DVC. Les données, le modèle binaire, la base MLflow, le fichier `.env` et les rapports restent locaux. | `git log --oneline`, `git ls-files`, `git check-ignore` |

## Comparaison sur la validation

| Configuration | Average Precision | F1 |
|---|---:|---:|
| Random Forest profondeur 6 | 0,6756 | 0,6602 |
| FLAML AutoML | 0,6746 | 0,6550 |
| Dummy | 0,2654 | 0,4195 |

## Comparaison AutoML

Les scores ci-dessous proviennent des runs MLflow archivés sur les **1 409 clients de validation**. Pour chronométrer l’entraînement, les mêmes configurations ont été réessayées en mémoire sur les **4 225 clients d’entraînement**, avec la même validation et la même graine. Les durées de journalisation des anciens runs commencent après l’ajustement.

| Modèle | AP | F1 | Précision | Rappel | ROC AUC | Ajustement mesuré (s) | Inférence p50 / p95 (ms) | Modèle (octets) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dummy | 0,26544 | 0,41952 | 0,26544 | 1,00000 | 0,50000 | 0,004 | 0,69 / 0,75 | 2 839 |
| Random Forest, profondeur 6 | 0,67561 | 0,66017 | 0,60626 | 0,72460 | 0,85727 | 0,072 | 14,24 / 14,35 | 843 597 |
| FLAML AutoML, 30 s | 0,67458 | 0,65496 | 0,61702 | 0,69786 | 0,85485 | 30,117 | 14,52 / 14,80 | 215 480 |

La latence mesure un appel Python à `predict_proba` incluant le prétraitement, après échauffement, sur les mêmes 40 lignes de validation. Le rapport mesure aussi sept appels sur le lot complet. La taille est celle du fichier `model.pkl` de chaque run MLflow. Ces mesures locales excluent le chargement du modèle, HTTP et l’explication individuelle.

Le Dummy rappelle l’importance du déséquilibre. Son rappel de 1 est obtenu en signalant tous les clients au seuil retenu, avec une précision de 0,26544. Random Forest garde une avance d’environ 0,0010 d’AP et 0,0052 de F1 sur FLAML. FLAML est légèrement plus précis, tandis que Random Forest retrouve davantage de clients qui résilient. Le fichier FLAML est environ quatre fois plus léger. Les deux modèles archivés ont une latence de prédiction individuelle proche lors de ce benchmark local.

| Budget FLAML (s) | AP historique | F1 historique | Recherche mesurée (s) | AP du nouvel essai | F1 du nouvel essai |
|---:|---:|---:|---:|---:|---:|
| 5 | 0,67352 | 0,64384 | 5,01 | 0,67352 | 0,64384 |
| 10 | 0,67445 | 0,65463 | 10,06 | 0,67445 | 0,65463 |
| 15 | 0,67446 | 0,65316 | 14,98 | 0,67458 | 0,65496 |
| 30 | 0,67458 | 0,65496 | 30,12 | 0,67458 | 0,65496 |

Le budget de 10 s a obtenu une AP proche de celui de 30 s lors du benchmark. À 15 s, le nouvel essai a retrouvé le score de 30 s. Une recherche bornée en temps peut explorer un nombre d’essais différent à budget identique. Ce constat repose sur une seule répétition chronométrée par configuration.

Pour déployer Random Forest ou le modèle sélectionné par FLAML, FastAPI charge le pipeline scikit-learn exporté avec joblib. Les dépendances d’inférence sont communes. FLAML et ses extras servent à la recherche, et MLflow sert au suivi et au registre en amont de l’export. Le service actif conserve le modèle v2.

`reports/phase4/comparaison-validation.csv` contient les 17 runs et `budgets-flaml.csv` les quatre budgets. Le fichier `performance-data.json` sépare les scores de validation du rapport de test v2 et reprend sa matrice de confusion, ses explications et son audit d’équité. Il est destiné à la future page Performance de l’interface.

## Explicabilité et équité complémentaires

Le modèle de production v2 et les partitions ont été relus dans un environnement XAI arm64 séparé. L’audit a confirmé l’absence de recoupement d’identifiants entre les partitions et l’ajustement du prétraitement sur l’entraînement. Les empreintes du modèle, de l’export et du test correspondent au rapport de la phase 3.

- **Permutation et SHAP.** Le contrat arrive en tête des deux méthodes. La permutation est mesurée sur l’ensemble du test. TreeSHAP utilise un échantillon stratifié de 256 clients et retrouve les scores de classe 1 à la précision numérique. Le waterfall de l’exemple illustré relie un score de base de 26,53 % à un score de **51,26 %**.
- **LIME.** Dix graines et 3 000 perturbations par graine sur le même exemple. Le Jaccard moyen des cinq variables retenues est **0,844**, avec 100 % d’accord sur les signes des variables communes. Le R² local varie de 0,661 à 0,690. La stabilité sur cet exemple ne garantit pas une explication exacte ou stable pour tous les clients.
- **PDP.** Les courbes couvrent le contrat, l’ancienneté et les charges mensuelles. Le score moyen du modèle est de **32,19 %** avec un contrat mensuel, **19,06 %** avec un an et **13,26 %** avec deux ans lorsque seule cette variable est substituée. Ces valeurs décrivent la réponse du modèle à des profils modifiés.
- **Fairlearn.** Au seuil 0,37, le taux de sélection des seniors est de **59,41 %** contre **28,03 %** chez les non seniors. L’écart est de **31,38 points**. La différence descriptive reste de **16,27 points** après standardisation sur la distribution des contrats. Les faux positifs sont plus fréquents chez les seniors (45,26 % contre 16,04 % parmi les clients restés). Les sections par contrat et les limites figurent dans la fiche modèle.

Les huit graphiques, les tableaux d’équité et le fichier `xai-data.json` sont dans `reports/phase5/`. Les sorties sont agrégées ou limitées aux contributions de l’exemple illustré. Les résultats ne démontrent aucun effet causal et aucun seuil n’a été ajusté pendant l’audit.

## Périmètre restant

- Le rendu visuel dans le navigateur et les captures de soutenance restent à vérifier sur le Mac. Les tests Streamlit ont exercé les widgets et l’API avec AppTest.
- L’exécution des commandes mensuelles a été testée. La planification automatique et la mise en ligne publique restent hors du déploiement local.
- Le jeu IBM est statique. La validation temporelle, le réentraînement sur un lot réellement nouveau et l’effet causal d’une offre restent à mesurer. Les gains de campagne sont des scénarios.

La vérification initiale du ZIP utilisait Python 3.13 et des données synthétiques. Le fichier `docs/pytest_execution.txt` conserve cette trace historique.

## Recette locale de finalisation

- `python -m pytest -q` a donné 29 réussites et 7 avertissements. La suite couvre les erreurs 401, 422 et 429 et les cas limites du CSV et du budget.
- Les sept pages ont été exercées dans le conteneur web. Les deux services Compose étaient healthy. Le contraste de la navigation a été vérifié dans Safari. La prédiction native correspond à la prédiction Docker pour le profil de recette, y compris ses facteurs.
- `reports/final-hardened-http-latency.json` contient 100 réponses réussies sur 100 pour l’API Docker.
- `reports/final-active-evaluation/evaluation.json` contient le rejeu du modèle v2 sur le test indépendant avec AP 0,6368, F1 0,6256 et ROC AUC 0,8325.
- Les dossiers `reports/final-monthly-demo/` et `reports/final-prefect-demo/` contiennent les lots traités par le CLI et Prefect. Les 200 clients sélectionnés apparaissent dans le même ordre. L’écart maximal de gain calculé par ligne entre ces deux CSV est inférieur à 0,0000000001 MAD.
- Le rapport `reports/final-monitor-simulated.json` contient les alertes simulées sur les charges mensuelles et le contrat.
- Le dépôt principal a corrigé l’écart sur `evaluate` par reproduction DVC et synchronisé le stockage local. Le pipeline complet a été rejoué dans une copie indépendante.
- Dans une copie temporaire du dépôt et de la base MLflow, `dvc repro --single-item evaluate` a réussi et régénéré le lock de la copie. Le test indépendant a reproduit les mêmes métriques. Deux commandes `python -m src.registry rollback` ont ensuite activé v1 puis v2. Le registre de la copie termine avec `production=2` et `previous=1`. La copie a permis de conserver le lock et les artefacts historiques du dépôt principal.

Le scénario modifié dans Streamlit a appliqué un budget de 275 MAD, un coût de 25 MAD, une marge de 84 MAD, un horizon de quatre mois et un effet supposé de 35 %. Le backend a scoré 1 409 clients et ciblé 11 clients. Le coût vaut 275 MAD, pour un gain brut estimé de 1 023,79 MAD et un gain net estimé de 748,79 MAD. Le tableau de bord reprend ce résultat.

La recette H2O a exécuté huit modèles sur la validation commune, choisi GBM par Average Precision, puis évalué le test indépendant au seuil déjà fixé. Voir [les métriques, les mesures d’inférence et le MOJO](H2O.md). Le registre conserve v2 et v1, et les 17 runs d’origine coexistent avec un run H2O dans une expérience séparée. Voir [la recette Node-RED](NODE_RED.md) pour l’arrêt contrôlé de FastAPI, la reprise et le traitement Prefect lancé par le flow. Les sept pages et 29 tests du noyau ont été revérifiés.

La recette KNIME confirme l’intégrité du workflow, ses 12 nœuds exécutés et ses 1 409 scores sur validation. Deux imports successifs ont renvoyé le même run. Les résultats natifs et au seuil optimisé sont détaillés dans le [guide KNIME](KNIME.md).

Après intégration KNIME, la suite compte 34 tests réussis et 7 avertissements de dépréciation. FastAPI, Streamlit et Node-RED sont healthy. MLflow contient 19 runs et les alias restent sur v2 et v1. Prefect et MLflow répondent à leur contrôle de santé. DVC confirme un cache synchronisé et zéro étape à rejouer.

## Vérification académique du catalogue officiel

Le rejeu de vérification a restauré 11 fichiers dans une copie neuve par `dvc fetch` et `dvc checkout`. Le CSV pseudonymisé et le rapport d’évaluation sont identiques au dépôt principal. `dvc repro` a confirmé les étapes à jour dans cette copie. Avec la base MLflow copiée, le rollback a activé v1 et la promotion avec le rapport candidat a rétabli v2. Le registre principal conserve 17 runs comparables, deux comparateurs supplémentaires et les alias v2/v1. La suite de tests relancée après les corrections documentaires a donné 34 réussites et 7 avertissements.
