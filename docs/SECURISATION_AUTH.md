# Sécurisation locale de l’authentification

Le portail local utilise FastAPI, PostgreSQL, le profil SMTP Gmail et Google OAuth en mode Test. Le portail et les interfaces techniques sont publiés sur la boucle locale. La passerelle n’expose pas Swagger, ReDoc, les routes métier `/v1` ni les interfaces des outils MLOps. Streamlit utilise la session applicative lorsque les comptes sont activés. Prefect charge les artefacts métier et Node-RED consulte la santé de l’API et Prefect. Ces trois services ne consomment pas la clé API dans ce mode. Les scripts opérateur qui utilisent la clé doivent relire le `.env` ou mettre à jour leur configuration privée.

## Rotation et récupération

Le `.env` reste en mode 0600. N’affichez jamais les valeurs, les configurations Compose interpolées, ni le contenu des conteneurs via une commande non filtrée. Utilisez un générateur cryptographique local et transmettez les secrets à l’outil de rotation via un canal privé. Pour le rôle PostgreSQL existant, utilisez la commande interactive `\password telco` de psql, qui évite une instruction SQL contenant le mot de passe en clair. Le remplacement du conteneur PostgreSQL réutilise son volume et synchronise son environnement avec le rôle déjà mis à jour.

1. Vérifiez l’accès d’administration local PostgreSQL, le profil Gmail actif et les empreintes des comptes et des associations. Préparez une possibilité de retour arrière protégée et temporaire.
2. Arrêtez FastAPI, changez le mot de passe du rôle PostgreSQL, puis remplacez atomiquement les trois variables renouvelées dans `.env`. Préservez les variables Gmail et Google.
3. Recréez PostgreSQL avec le même volume, puis FastAPI avec l’overlay Gmail. Contrôlez la connexion PostgreSQL par TCP, la nouvelle clé API, le rejet des anciens identifiants et la conservation des données.
4. En cas d’échec, utilisez psql via le socket local du conteneur PostgreSQL pour resynchroniser le rôle avec une valeur connue dans le fichier privé. Redémarrez le même profil et vérifiez la connexion avant de rouvrir le portail. Si un retour arrière a réintroduit un secret exposé, refaites la rotation dès que possible.
5. Renouvelez la session avec le mot de passe local ou Google. Si un code OTP était en attente, demandez un nouveau code. Relancez toute connexion Google interrompue avant la rotation.

Le secret d’authentification dérive les condensats OTP, les jetons de session, les transactions OIDC et les identifiants des compteurs de limitation. Sa rotation invalide les preuves antérieures et fait repartir les compteurs sous une nouvelle clé. Les seuils de limitation restent actifs. Les mots de passe utilisateurs, hachés avec Argon2id, et les associations Google ne dépendent pas de ce secret serveur.

## Contrôles et limites

- Les cookies d’authentification sont HttpOnly et SameSite=Lax. Le flag Secure est activé avec une origine HTTPS. Le HTTP est réservé à la boucle locale.
- Les écritures classiques exigent l’origine configurée et un en-tête anti-CSRF. OAuth utilise aussi PKCE S256, state, nonce, une transaction temporaire consommée une fois et la validation des jetons. Les rôles, la vérification de compte et l’isolation sont imposés côté serveur.
- Les demandes OTP et les tentatives de connexion sont limitées. Les OTP sont stockés sous forme de condensat à clé et expirent. Les erreurs publiques n’exposent pas les réponses SMTP brutes.
- Les CSV importés sont contrôlés sur le type attendu, la taille, le nombre de lignes, les colonnes, l’unicité des identifiants et les valeurs numériques. L’API valide le schéma métier. Les téléchargements CSV destinés aux tableurs neutralisent les préfixes de formule et délimitent chaque cellule. Les archives de pipeline restent en format machine. Lors de l’import d’un fichier tiers dans un tableur, définissez explicitement les colonnes texte. Une réécriture de CSV par le tableur peut modifier sa protection.
- Le contrôle Git couvre les fichiers suivis et les objets atteignables depuis les références locales. Il ne certifie pas les anciens clones, objets inaccessibles, captures d’écran, sauvegardes ou journaux externes. Le contrôle des images ne remplace pas un scan de vulnérabilités des dépendances.
- Dans Google Cloud Console, vérifier que l’ancien secret OAuth n’est plus actif pour le client de test. Une connexion réussie avec le secret actuel ne prouve pas la révocation de l’ancien.

Avant une ouverture publique, configurez un domaine TLS et `AUTH_ORIGIN` en HTTPS, enregistrez l’URI OAuth HTTPS exacte, verrouillez les accès aux ports internes et les adresses des proxies de confiance, séparez les secrets du runtime et restreignez l’accès au démon Docker. Validez les politiques Google applicables, les sauvegardes et leur restauration, les quotas sous charge, le traitement des CSV dans les tableurs, la conservation des journaux et les alertes de sécurité. Le rôle PostgreSQL d’exécution doit être distinct du rôle d’administration et disposer des seuls droits nécessaires.
