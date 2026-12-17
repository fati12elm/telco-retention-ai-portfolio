# KNIME Decision Tree · validation IBM Telco

Le workflow a été construit et exécuté manuellement dans KNIME Analytics Platform 5.12.1. L’archive exportée présente 12 nœuds et l’état EXECUTED. Le contrôle a confirmé Gini, l’élagage MDL et un minimum de 20 observations par nœud. Le renommeur associe score_yes à P (Churn=1).

Deux CSV Reader chargent 4 225 clients d’entraînement et 1 409 clients de validation. Deux Number to String convertissent SeniorCitizen et Churn. Les Column Filter gardent les dix entrées Telco et la cible. Le Learner s’ajuste sur l’entraînement, le Predictor score la validation et le Scorer exploite Prediction (Churn). Une seconde branche conserve et exporte la cible et la probabilité de classe 1.

Les deux CSV correspondent ligne par ligne aux partitions du projet après sélection des colonnes. Les 1 409 scores ont les deux colonnes attendues, sont finis et compris entre 0 et 1. La séquence des labels est identique à celle de la validation. Le format à deux colonnes ne permet pas de détecter une permutation entre clients de même classe.

| Mesure | Décision native | Seuil optimisé |
|---|---:|---:|
| Seuil | 0,50, reconstruction | 0,24 |
| Average Precision | 0,6154 | 0,6154 |
| ROC AUC | 0,8324 | 0,8324 |
| F1 | 0,5837 | 0,6253 |
| Exactitude | 0,8006 | 0,7729 |
| Précision | 0,6545 | 0,5563 |
| Rappel | 0,5267 | 0,7139 |
| Matrice, classes 0 puis 1 | [[931, 104], [177, 197]] | [[822, 213], [107, 267]] |

Le Scorer exporté contient 1 128 bonnes décisions, 281 erreurs et l’exactitude native. En l’absence d’égalité à 0,50, la reconstruction à ce seuil retrouve ce total. Toutes les mesures concernent la validation. La durée et la latence KNIME n’ont pas été enregistrées.

```sh
.venv/bin/python -m scripts.knime_inputs
.venv/bin/python -m scripts.import_knime --scores reports/knime/scores.csv --workflow reports/knime/Telco.knwf
```

L’import journalise les métriques, le rapport, le workflow et les scores dans l’expérience MLflow KNIME. Les mêmes empreintes réutilisent le run existant. Les originaux restent sous reports/knime/. L’archive contient des chemins absolus et des métadonnées d’auteur propres au poste.

## Reprise sur un autre poste

Importer une copie du .knwf dans KNIME. Déposer train.csv et val.csv dans le dossier de données du workflow. Dans les deux CSV Reader, choisir **Relative to → Current workflow data area** et sélectionner ces fichiers. Dans le CSV Writer, choisir la même option et saisir scores.csv. Exécuter et exporter à nouveau, puis lancer l’import avec les trois CSV et le .knwf dans le même dossier. Cette adaptation graphique reste à tester sur un autre poste. Le Batch Executor était absent lors de la vérification du lancement par terminal. [Guide officiel](https://docs.knime.com/ap/latest/analytics_platform_file_handling_guide/)
