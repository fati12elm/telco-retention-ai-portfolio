# Architecture

```mermaid
flowchart LR
  IBM[CSV IBM pseudonymisé] --> DVC[DVC et stockage local]
  DVC --> Train[Préparation et entraînement]
  Train --> Reg[Runs et registre MLflow]
  Reg --> Export[Export du modèle actif]
  Export --> API[FastAPI]
  API --> UI[Streamlit]
  Lot[CSV mensuel pseudonymisé] --> API
  Lot --> CLI[CLI mensuel]
  Export --> CLI
  CLI --> Reports[Scores, ciblage, gain et dérive]
  Reports --> Review[Revue humaine]
  Reg --> Eval[Évaluation et rapports XAI]
  Eval --> UI
```

Les partitions sont produites en amont et l’historique MLflow est persistant sur le poste. Compose monte l’export et les rapports en lecture seule. Les campagnes web appellent l’API. Le traitement CLI peut publier un rapport séparé dans un répertoire dédié. Le contrôle de dérive fournit une alerte de revue humaine sans déclencher de promotion.

Voir [déploiement](DEPLOIEMENT.md), [API](API.md), [données](DATASET.md) et [dérive](MONITORING.md).

Node-RED interroge la santé FastAPI et journalise les transitions dans un volume local. Son déclenchement de démonstration appelle Prefect, qui reste propriétaire du scoring et du ciblage. H2O AutoML et le workflow KNIME exécuté en interface graphique utilisent les partitions existantes pour la comparaison sur validation. Les résultats de ces expériences sont séparés du registre actif.
