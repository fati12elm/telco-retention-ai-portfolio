# H2O AutoML · comparaison expérimentale

Le benchmark charge les partitions IBM déjà versionnées. Les seules entrées sont les dix colonnes du pipeline actif. La cible et le statut senior sont convertis en catégories. L’identifiant et le genre sont exclus. Trois familles Java sont autorisées, GLM, GBM et DRF. La limite par défaut est de huit modèles, deux threads et 2 Gio de tas JVM, avec la graine 42. L’Average Precision de scikit-learn sur validation classe les candidats et le seuil est choisi par F1 sur cette même partition. Le classement AUCPR H2O est exporté séparément. Le test indépendant est lu après sélection.

```sh
.venv/bin/python -m venv .venv-h2o
.venv-h2o/bin/python -m pip install -r requirements-h2o-recipe.lock
java_bin=$(find '/Applications/KNIME 5.12.1.app' -path '*/bin/java' -print -quit)
export JAVA_HOME="$(dirname "$(dirname "$java_bin")")"
.venv-h2o/bin/python -m scripts.h2o_benchmark
.venv/bin/python -m scripts.log_h2o
```

Le temps d’entraînement couvre l’appel AutoML. La latence batch couvre la prédiction sur 1 409 clients et la conversion du résultat via le client H2O. Elle ne se compare pas directement à la latence Python d’une seule ligne ou à celle de FastAPI. Le script vérifie la parité des scores après rechargement de l’export binaire et essaie la réimportation du MOJO. L’expérience MLflow est distincte du registre de production.

## Résultat de la recette arm64

Le serveur H2O 3.46.0.11 a démarré sur le JRE Temurin arm64 21.0.9 fourni par KNIME. La recette a chargé la roue PyPI vérifiée et les dépendances numériques déjà présentes, sans modifier l’environnement Python principal. Le verrou liste les versions effectivement utilisées.

| Mesure | Validation | Test indépendant |
|---|---:|---:|
| Average Precision | 0,6759 | 0,6275 |
| F1 | 0,6514 | 0,6143 |
| Précision | 0,5703 | 0,5347 |
| Rappel | 0,7594 | 0,7219 |
| ROC AUC | 0,8556 | 0,8341 |

GBM arrive devant GLM (AP 0,6734) et les meilleurs DRF (AP 0,6290) à la validation. L’AUCPR H2O du GBM vaut 0,6755, tandis que l’AP commune vaut 0,6759. Le seuil de 0,32 fixé en validation produit la matrice `[[800, 235], [104, 270]]` au test. La recherche mesure 2,39 s. L’inférence de tout le lot mesure 214,84 ms en p50 et 233,23 ms en p95. L’export binaire de 188 402 octets et le MOJO de 150 714 octets ont été réimportés avec parité de scores. Le MOJO est accompagné de son JAR de runtime.

Les rapports se trouvent dans `reports/h2o/`. Le run MLflow `a421bd14ed6d41459c2181a8fe29824e` appartient à l’expérience H2O distincte. La console H2O sur le port 54329 est temporaire et s’arrête après la recette.

KNIME figure désormais dans le même tableau de validation. Les deux comparateurs conservent leurs expériences MLflow distinctes. [Recette KNIME](KNIME.md)
