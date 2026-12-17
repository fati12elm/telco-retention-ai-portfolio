# Jeu de données du sujet 18

Le pipeline utilise le jeu d’exemple télécom d’IBM, récupéré le 8 décembre 2026 à 15:08 UTC selon le manifeste local. La date de collecte n’est pas indiquée. Le dépôt source affiche une licence Apache-2.0. Les conditions propres à la redistribution du CSV restent à confirmer. [Dépôt IBM](https://github.com/IBM/telco-customer-churn-on-icp4d) · [CSV source](https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv)

| Contrôle | Résultat local |
|---|---|
| Observations | 7 043 |
| Cible `Churn` | 1 869 Yes et 5 174 No |
| Valeurs manquantes | 11 charges cumulées vides |
| Doublons de lignes | 0 |
| Partitions | 4 225 entraînement, 1 409 validation, 1 409 test |
| Intersection des identifiants | 0 |
| SHA-256 du CSV local | `14a3cd4684641064c5cd100c1d115fb2ed2c7cd8b221e7086cfc6a494d67642a` |

Les dix entrées du modèle couvrent l’ancienneté, les charges mensuelles et cumulées, le contrat, l’accès Internet, le paiement, le support, la sécurité en ligne, la facture dématérialisée et le statut senior. Le genre sert à l’audit d’équité et est exclu des entrées. Le pseudonyme du lot d’exemple est un hachage déterministe tronqué, avec un préfixe fixe. Un flux sur de vrais abonnés doit utiliser des pseudonymes fournis par l’opérateur et conserver la table de correspondance hors du projet.

Les empreintes amont et locale sont conservées dans `data/raw/provenance.json`. Les pointeurs DVC référencent le fichier local pseudonymisé et son manifeste. Les lots IBM sont statiques et servent à la démonstration. Dans les répertoires inspectés, la recherche de références explicites à un CSV de fraude bancaire n’a trouvé aucune correspondance hors PDF de TP. Ce contrôle textuel est complété par la vérification des colonnes, de l’empreinte et des partitions.

```sh
.venv/bin/python scripts/audit_dataset.py
.venv/bin/dvc status
.venv/bin/dvc dag
```

L’audit académique a de nouveau comparé le SHA-256 du CSV servi par IBM au manifeste. Il correspond à `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91`. La date de récupération documente l’import, tandis que la collecte des observations reste non datée dans les sources vérifiées. La rubrique License du dépôt IBM vise le code pattern. [Conditions indiquées par IBM](https://github.com/IBM/telco-customer-churn-on-icp4d#license)
