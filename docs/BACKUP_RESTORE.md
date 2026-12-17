# Sauvegarde et restauration

Les scripts sauvegardent PostgreSQL, comptes et liaisons Google, modèles, données DVC disponibles, artefacts et registre MLflow, rapports et workflow KNIME présent dans `reports/knime`, code Prefect et état SQLite local. La sauvegarde optionnelle du répertoire Node-RED contient son état de volume. Les données privées d’entrée, clés TLS, secrets de production et keystore sont à gérer dans un stockage chiffré séparé. Pour une sauvegarde cohérente de tous les rapports, exécuter hors génération de lot.

```bash
install -d -m 700 "$HOME/TelcoBackups"
bundle=$(TELCO_NODE_RED_CONTAINER=telcochurn_mlops-node-red-1 scripts/backup_telco.sh "$HOME/TelcoBackups")
scripts/restore_telco_isolated.sh "$bundle"
```

Le bundle contient un dump PostgreSQL au format archive, les copies SQLite prises via l’API de sauvegarde, les archives et `SHA256SUMS`. Par défaut, les secrets sont exclus. `TELCO_INCLUDE_PRIVATE_CONFIG=1` ajoute le fichier local `.env`, à réserver à une destination chiffrée. Le bundle utilise des permissions privées. Prévoir conservation hors machine et rotation selon la politique de rétention.

La restauration de recette crée un conteneur PostgreSQL 17 temporaire sans réseau sur un système de fichiers en mémoire. Le script contrôle les empreintes, restaure en transaction, puis compte les utilisateurs, associations et liaisons orphelines. La recette locale a obtenu **13 comptes**, **1 liaison Google** et **0 liaison orpheline**.

Pour les autres composants, vérifier le manifeste, extraire les archives dans un dossier de préproduction et rétablir les accès aux URI d’artefacts historiques MLflow. Vérifier les caches DVC et les modèles avant copie. Réimporter la base Prefect et le volume Node-RED avec les versions d’origine. Pour restaurer la pile de production, provisionner un nouvel espace privé et vérifier les accès et sauvegardes avant la bascule. La restauration de recette ne couvre pas le redémarrage de toute la pile à partir du bundle.
