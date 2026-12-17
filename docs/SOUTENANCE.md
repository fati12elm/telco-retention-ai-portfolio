# Soutenance du sujet 18 en 20 minutes

Ordre et durée repris de l’annexe C du [catalogue officiel](40-mini-projets-MLOps.docx).

| Temps | Attendu officiel | Démonstration et preuve |
|---|---|---|
| 00:00–03:00 | Métier, métrique et succès, sans code | Exposer le ciblage mensuel sous budget, la classe minoritaire et l’Average Precision. Annoncer les objectifs AP ≥ 0,45 et F1 ≥ 0,55, puis les valeurs v2 sur test indépendant (0,6368 et 0,6256). Expliquer que le bénéfice d’une offre reste une hypothèse. |
| 03:00–07:00 | En direct, DVC, comparaison MLflow et promotion | Lancer `dvc repro` dans la copie de démonstration. Montrer la restauration d’un artefact depuis le cache. Dans MLflow, ouvrir la validation commune avec 17 runs, comparer Dummy, Random Forest et FLAML, puis promouvoir v2 dans le registre de démonstration. |
| 07:00–11:00 | Application vue par l’utilisateur et erreur provoquée | Prédire un profil dans Streamlit, relever la version v2, puis importer volontairement un CSV incomplet. Reprendre avec le lot IBM, télécharger le fichier de ciblage et commenter les 200 cibles, le coût de 10 000 MAD et le gain estimé de 10 010,41 MAD. |
| 11:00–14:00 | Dérive simulée, alerte et procédure de réentraînement | Produire et afficher la simulation PSI/TVD. Expliquer la revue humaine, la collecte de labels, la validation d’un candidat et le retour arrière. Mentionner la séquence v2 → v1 → v2 déjà rejouée en copie. |
| 14:00–16:00 | Explication individuelle et fiche modèle | Montrer les facteurs du profil saisi, ouvrir la fiche modèle et commenter l’écart senior de 31,38 points. Expliquer les limites de l’interprétation. |
| 16:00–20:00 | Questions du jury | Préparer le choix du seuil, le cache, la décision de promotion, les coûts, les limites d’équité et les règles de protection des données. |

## Préparer la démonstration

Dans une copie de travail dotée du remote DVC et du registre de démonstration, préparer le cache, `reports/phase3/candidate/evaluation.json` et les URI d’artefacts MLflow. Pour montrer une bascule effective, placer cette copie sur v1 avant la séance. La base et l’export du projet principal restent sur v2.

```sh
dvc pull
python -m src.registry rollback
```

Pendant les quatre minutes MLOps, depuis la copie préparée, restaurer le tableau des runs en mettant de côté uniquement sa copie locale avant le checkout.

```sh
dvc repro
mv artifacts/experiments.csv /tmp/telco-experiments-soutenance.csv
dvc checkout artifacts/experiments.csv
python -m src.registry promote --report reports/phase3/candidate/evaluation.json
```

La promotion utilise le rapport lié au candidat et ses empreintes. Si le montage du stockage ou l’URI MLflow de la copie pose problème, expliquer ce point et montrer la trace vérifiée de la répétition. [Trace de promotion et rollback](../reports/phase3/registry-rehearsal.txt)

Pour la surveillance, produire un fichier distinct ou lancer la simulation dans l’environnement de démonstration relié à l’API. Afficher le rapport simulé et rétablir le rapport normal après démonstration.

```sh
.venv/bin/python -m src.monitor --input data/processed/test.csv --simulate --output reports/soutenance-monitor-simulated.json
```

[Procédure de remise et démarrage](DEPLOIEMENT.md) · [Matrice de conformité](CONFORMITE_SUJET18.md)

## Questions à préparer

- **Pourquoi l’Average Precision ?** L’attrition représente environ 26,5 % du jeu. L’AP compare la capacité à remonter les cas positifs sur plusieurs seuils. Le F1 complète l’AP au seuil choisi sur validation.
- **Le risque prédit mesure-t-il l’effet de l’offre ?** Le scénario applique un effet supposé au risque, à la marge et à l’horizon, puis soustrait le coût. Un groupe témoin permettrait d’estimer l’effet causal.
- **Pourquoi conserver v2 ?** La décision de promotion s’appuie sur l’évaluation liée au candidat et le test indépendant. H2O et KNIME complètent le comparatif.
- **Que signifie l’écart entre seniors et non-seniors ?** Il s’agit d’un écart descriptif de sélection. L’audit compare aussi les erreurs par groupe et motive une revue métier.
- **Que déclenche une dérive ?** Une investigation, suivie si nécessaire d’une collecte de labels, d’une validation et d’une décision humaine.
