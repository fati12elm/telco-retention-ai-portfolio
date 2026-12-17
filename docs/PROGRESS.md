# Reprise de la finalisation

## Changements dans cette itération

- Thème natif de barre latérale avec couleurs explicites, marque et septième page À propos.
- Campagnes configurables via `POST /v1/campaigns` et scoring unique pour le ciblage et la segmentation.
- Hypothèses modifiables, rapport JSON de campagne et export des scores filtrés.
- Calcul exact du nombre d’offres finançables en décimal, y compris pour un budget inférieur au coût unitaire.
- Contrôle automatique du dataset et de la séparation des partitions. Voir [DATASET.md](DATASET.md).
- Healthcheck Streamlit et redémarrage automatique du service web.
- Suite locale `.venv/bin/python -m pytest -q` à 29 tests réussis et 7 avertissements. Les deux environnements virtuels passent `python -m pip check`.
- Les preuves historiques des phases précédentes restent dans `reports/phase2/`, `reports/phase3/`, `reports/phase4/` et `reports/phase5/`.

## Travaux à reprendre

1. Les routes principales ont des schémas de sortie. La limitation, les identifiants de requête, la journalisation et les erreurs 422 masquées ont été testés. La mesure HTTP actuelle est dans `reports/final-hardened-http-latency.json`. Restent la décision sur HTTPS et les limites globales en cas de déploiement au-delà de la boucle locale.
2. Le CLI mensuel accepte un lot sans cible et publie ses quatre fichiers dans un répertoire inédit. Il a été exécuté sur le lot IBM. Les offres à coûts variables demandent une optimisation différente du ciblage uniforme actuel.
3. Le flow Prefect est installé en environnement isolé et a terminé sur le lot IBM. Les deux planifications locales sont servies. Le rollback et le réentraînement restent documentés par les répétitions isolées précédentes. Aucun nouveau lot réel étiqueté n’est disponible.
4. Safari confirme le contraste de la barre latérale et le tableau de bord sur une fenêtre étroite. Les tests en conteneur couvrent les sept pages. La liste de captures et le scénario de soutenance sont documentés.
5. Les entrées KNIME sont vérifiées et le workflow natif a été exécuté dans l’interface. Les manifests Kubernetes restent à déployer sur un cluster de test.
6. Finaliser l’audit des dix éléments du socle et du sujet 18, les documents d’exploitation, les captures et les commits locaux thématiques après contrôle des secrets et données personnelles.
7. La matrice s’appuie désormais sur le catalogue officiel et les preuves du dépôt.

La reconstruction a abouti après ajout du dossier des binaires Docker Desktop au PATH de la commande. AppTest a ensuite parcouru les sept pages dans le conteneur web. Le parcours de campagne a retrouvé 200 cibles et un CSV identique à la référence. Les empreintes des 13 fichiers protégés sont identiques à la base de la phase 8. La base MLflow en lecture seule confirme 17 runs terminés, `production=2` et `previous=1`.

Consulter la [matrice de preuves](CONFORMITE_SUJET18.md) avant la recette et la soutenance.

Le dépôt principal a recalculé uniquement `evaluate` après comparaison avec la copie isolée. Le lock est régénéré par DVC. Les anciens rapports sont archivés dans `reports/dvc-evaluation-historical/`. Le cache et `localstore` sont synchronisés et la reproduction à blanc ne relance aucune étape.

La recette finale a confirmé la parité sur un profil entre le modèle chargé nativement et la route Docker, hors durée et identifiant de requête. Les 100 requêtes de la mesure finale ont réussi. Voir [API](API.md), [Prefect et surveillance](MONITORING.md) et [déploiement](DEPLOIEMENT.md).

Le rejeu final de l’évaluation active a produit les mêmes métriques sur le test et a écrit ses résultats dans `reports/final-active-evaluation/`. En copie isolée, la reproduction DVC a recalculé l’évaluation et le lock et les deux rollbacks ont activé v1 puis v2. Les trois étapes ont aussi été rejouées dans une copie avec sa propre base MLflow. Le workflow a été exécuté en interface graphique, puis importé. La stabilité de la démonstration n’exige aucun de ces deux changements.

Les PDF de TP sont présents localement et exclus des commits de code et de documentation.

L’intégration H2O a été exécutée avec le Java arm64 fourni par KNIME. Le benchmark, les métriques, les deux exports réimportés et le run MLflow figurent dans le [guide H2O](H2O.md). Node-RED est sain dans Compose et a déclenché un run Prefect terminé. Le workflow KNIME est intégré et le [guide KNIME](KNIME.md) documente la migration vers des chemins relatifs. La commande batch a confirmé que son extension est absente.

H2O, KNIME et Node-RED sont intégrés. KNIME a été construit et exécuté dans son interface graphique. Le rejeu KNIME sur un autre poste reste à vérifier.

Le catalogue officiel 2026–2027 a été retrouvé, copié dans docs/ et lu intégralement. Les conclusions et les réserves actuelles figurent dans la matrice de conformité.
