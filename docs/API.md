# API locale

Swagger est accessible sur [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). FastAPI charge l’export au démarrage. La clé se trouve dans `.env`, ignoré par Git et Docker Build. Seul le service de santé est public dans l’API métier. Les ports Compose sont liés à l’interface de boucle locale.

| Méthode et chemin | Usage |
|---|---|
| `GET /health` | État du service et version |
| `GET /v1/model-info` | Seuil et métriques de validation |
| `POST /v1/predict` | Prédiction et facteurs calculés pour le profil courant |
| `POST /v1/score-batch` | Scores de tous les clients du lot |
| `POST /v1/batch` | Ciblage selon les hypothèses du modèle |
| `POST /v1/campaigns` | Scores et ciblage selon les hypothèses du corps JSON |
| `GET /v1/monitoring` | Rapport de dérive et signalement d’une version antérieure |

Les routes métier utilisent `X-API-Key`. La campagne attend `customers` et `settings`, avec un budget, un coût unitaire, une marge mensuelle, une durée en mois et un effet supposé compris entre 0 et 1. Les lots sont limités à 10 000 lignes et l’interface limite les fichiers importés à 8 Mio.

```sh
.venv/bin/python -m scripts.latency --requests 100 --workers 5 --output reports/final-hardened-http-latency.json
```

Mesure de recette locale sur Docker avec cinq requêtes concurrentes et trois appels de chauffe exclus. Sur 100 requêtes, p50 469,21 ms, p95 585,20 ms, débit 10,42 requêtes/s et zéro erreur. Cette durée comprend HTTP et le calcul des facteurs explicatifs.

La limite locale par défaut est de 600 requêtes authentifiées sur 60 secondes, par processus. Elle est configurable avec `CHURN_REQUESTS_PER_MINUTE`. Une limite atteinte renvoie 429 et l’en-tête `Retry-After`. Les réponses portent `X-Request-ID`. Les erreurs Pydantic publiques ne renvoient pas les valeurs d’entrée. L’interface appelle FastAPI côté serveur, de sorte qu’une permission CORS n’est pas requise pour ce parcours. HTTP reste limité à la boucle locale pour cette démonstration.
