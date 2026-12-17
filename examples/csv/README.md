# Lots CSV fictifs pour la recette locale

- `clients_test_valides.csv` contient 20 clients fictifs. Dans Analyse des clients, importez ce fichier, cliquez sur « Analyser les clients » et filtrez par `EXEMPLE-01`. Dans Campagnes, utilisez le même fichier puis cliquez sur « Générer le ciblage ».
- `clients_test_securite.csv` contient deux clients valides. Le premier identifiant vaut `=1+1`. Vérifiez qu’il est conservé dans l’analyse et précédé d’une apostrophe dans le CSV téléchargé. Pour lire le fichier de test brut dans un tableur, importez sa colonne d’identifiants comme texte.
- `clients_test_invalide.csv` a le bon en-tête, mais contient une ancienneté négative et une catégorie de contrat invalide. L’action d’analyse doit rester désactivée.

Utilisez des identifiants pseudonymisés uniques. Conservez la virgule comme séparateur et le point comme séparateur décimal. L’application accepte l’UTF-8 avec ou sans BOM, jusqu’à 8 Mio et 10 000 lignes. Les formats et catégories autorisés sont affichés dans Analyse des clients.
