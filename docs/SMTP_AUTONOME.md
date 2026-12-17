# Livraison SMTP autonome

## Choisir l’hôte d’envoi

| Option | Trajet | Condition |
|---|---|---|
| Mac | FastAPI → Postfix Docker sur le Mac → MX sur TCP 25 | IPv4 stable, PTR configurable chez le FAI et livraison vérifiée |
| Hôte distant | FastAPI Docker sur le Mac → STARTTLS et certificat client sur TCP 587 → Postfix et OpenDKIM sur votre VPS → MX sur TCP 25 | VPS avec IPv4 publique stable, PTR configurable et TCP 25 sortant |

Pour vérifier le CGNAT, comparez l’IPv4 WAN affichée par le routeur avec l’adresse observée par le MX. Une adresse WAN comprise dans 100.64.0.0/10 ou dans une plage privée, avec une IPv4 de sortie publique différente, indique un NAT en amont. Le FAI peut confirmer s’il s’agit d’un CGNAT, proposer une IPv4 publique fixe et préciser ses conditions de reverse DNS et de trafic SMTP sortant. Deux mesures identiques ne suffisent pas à établir que l’adresse est fixe.

Un VPS OVHcloud hors Local Zones est une option à vérifier au panier auprès du support. Confirmez l’IPv4 dédiée, la gestion du PTR et le TCP 25 sortant pour l’offre et la localisation choisies. La réputation doit être vérifiée sur l’adresse attribuée avant l’envoi. FastAPI, Streamlit, PostgreSQL, les outils MLOps et les données restent sur le Mac.

## Enregistrer le domaine et définir les adresses

Choisissez un domaine chez un bureau d’enregistrement et vérifiez la disponibilité et le prix de renouvellement au panier. L’inscription au registre et la gestion DNS sont deux fonctions distinctes. Une zone DNS gratuite peut héberger vos enregistrements. Un sous-domaine délégué gratuitement est envisageable seulement si vous contrôlez les noms A, MX et TXT nécessaires, que ses conditions autorisent l’usage SMTP et que l’hébergeur accepte d’y pointer le PTR.

Dans les exemples ci-dessous, `D` désigne votre domaine réel, `H=smtp.D` le nom du serveur et `P` l’IPv4 d’envoi attestée. Utilisez `verification@D` comme expéditeur et une adresse de retour surveillée, par exemple `retours@D`. L’expéditeur n’exige aucune boîte payante. Pour les avis de non-distribution asynchrones, provisionnez une boîte ou un alias de réception que vous contrôlez. Le conteneur de soumission fourni ici ne reçoit pas le courrier Internet sur TCP 25. Un MX de réception distinct, éventuellement autohébergé, peut desservir l’adresse de retour.

| Type | Nom | Valeur | TTL initial | Où modifier | Vérifier |
|---|---|---|---|---|---|
| A | `H` | `P` | 300 s | Zone DNS | `dig +short A "$POSTFIX_HOSTNAME"` |
| PTR | Reverse de `P` | `H` | Géré par le fournisseur | FAI ou hébergeur VPS | `dig +short -x "$POSTFIX_PUBLIC_IPV4"` |
| TXT SPF | `D` | `v=spf1 ip4:P -all` si seule source, sinon intégrer `P` au SPF unique existant | 300 s | Zone DNS | `dig +short TXT "$POSTFIX_DOMAIN"` |
| TXT DKIM | `SELECTEUR._domainkey.D` | `v=DKIM1; k=rsa; p=CLE_PUBLIQUE` | 300 s | Zone DNS | `dig +short TXT "$POSTFIX_DKIM_SELECTOR._domainkey.$POSTFIX_DOMAIN"` |
| TXT DMARC | `_dmarc.D` | `v=DMARC1; p=none` pour observer. Ajoutez `rua=mailto:...` uniquement avec une adresse de rapports opérationnelle | 300 s | Zone DNS | `dig +short TXT "_dmarc.$POSTFIX_DOMAIN"` |
| MX entrant | `D` | Priorité et nom du MX qui reçoit réellement les retours | 300 s | Zone DNS du domaine de retour | `dig +short MX "$POSTFIX_DOMAIN"` |
| Nom SMTP/EHLO | Postfix | `H`, par `POSTFIX_HOSTNAME` | — | Configuration du Postfix d’envoi | `docker compose exec -T postfix postconf myhostname smtp_helo_name` |

Si l’interface impose un TTL minimal plus élevé, utilisez le minimum permis. Aucun DNS ci-dessus ne doit être saisi avec les valeurs symboliques `D`, `H` ou `P`.

## Certificats pour le VPS

Créez trois répertoires hors dépôt dans un dossier privé en mode 0700. Conservez `ca.key` hors des machines de service et des images. Exécutez les commandes dans le dossier privé après avoir défini `POSTFIX_HOSTNAME` avec le nom réel.

```sh
umask 077
mkdir -p serveur client
openssl req -new -x509 -newkey rsa:3072 -nodes -days 365   -subj '/CN=TELCO SMTP CA' -addext 'basicConstraints=critical,CA:TRUE'   -addext 'keyUsage=critical,keyCertSign,cRLSign' -keyout ca.key -out ca.crt
openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$POSTFIX_HOSTNAME"   -keyout serveur/tls.key -out serveur.csr
printf 'extendedKeyUsage=serverAuth\nsubjectAltName=DNS:%s\n' "$POSTFIX_HOSTNAME" > serveur.ext
openssl x509 -req -days 90 -in serveur.csr -CA ca.crt -CAkey ca.key   -CAcreateserial -extfile serveur.ext -out serveur/tls.crt
openssl req -new -newkey rsa:2048 -nodes -subj '/CN=telco-fastapi'   -keyout client/client.key -out client.csr
printf 'extendedKeyUsage=clientAuth\n' > client.ext
openssl x509 -req -days 90 -in client.csr -CA ca.crt -CAkey ca.key   -CAserial ca.srl -extfile client.ext -out client/client.crt
cp ca.crt serveur/client-ca.crt
cp client/client.crt serveur/client.crt
cp ca.crt client/server-ca.crt
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out serveur/dkim.key
openssl pkey -in serveur/dkim.key -pubout -outform DER | openssl base64 -A
```

La dernière commande affiche la clé **publique** à utiliser dans le TXT DKIM. Transférez seulement le dossier `serveur` au VPS par un canal SSH authentifié. Les clés privées TLS et DKIM du VPS restent en mode 0600. Le dossier `client` reste sur le Mac. Il doit être lisible par l’UID 10001 du conteneur FastAPI. Avec un bind mount sans correspondance d’UID, appliquez `chmod 755 client` et `chmod 444 client/*` uniquement sous le parent privé en mode 0700. Ne montez jamais le parent ni la clé de CA dans le conteneur. Planifiez le renouvellement des certificats avant leur expiration et remplacez le certificat autorisé côté serveur lors d’une rotation du client.

## Activation après vérification du DNS

Sur le VPS, copiez uniquement `deploy/postfix/`. Dans son `.env` privé, définissez `POSTFIX_DOMAIN`, `POSTFIX_HOSTNAME`, `POSTFIX_FROM`, `POSTFIX_ENVELOPE_FROM`, `POSTFIX_DKIM_SELECTOR`, `POSTFIX_LISTEN_IPV4` (adresse d’écoute locale du VPS) et `POSTFIX_SECRETS_DIR` (chemin absolu du dossier `serveur`). Autorisez le port 587 entrant via le pare-feu de l’hébergeur et TCP 25 sortant vers les MX publics. Restreignez le 587 à votre IP source lorsqu’elle est stable. Le serveur exige un certificat client signé par la CA et n’autorise le relais que pour l’empreinte inscrite.

```sh
docker compose config --quiet
docker compose up -d --build --wait postfix
docker compose exec -T postfix postqueue -p
```

Sur le Mac, mettez dans le `.env` du projet les mêmes `POSTFIX_HOSTNAME`, `POSTFIX_FROM` et `POSTFIX_ENVELOPE_FROM`, puis `AUTH_SMTP_CLIENT_DIR` avec le chemin absolu vers le dossier `client`.

```sh
dc=(docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.remote.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" up -d --build --no-deps --wait api
```

Pour une installation SMTP sur le Mac, suivez l’overlay `compose.accounts.postfix.yaml` dans le README. Les deux variantes utilisent le profil de développement Mailpit uniquement lorsqu’il est sélectionné explicitement.

Après validation de la configuration, ouvrez `http://127.0.0.1:8501/compte/inscription`. Inscrivez uniquement l’adresse de test autorisée. Contrôlez la file et les journaux Postfix, puis vérifiez vous-même la réception et saisissez l’OTP dans l’interface. Si un code arrive après dix minutes, demandez un nouveau code depuis la page de vérification. Un statut `sent` indique l’acceptation par le MX. La présence dans la boîte ou dans les indésirables se vérifie côté destinataire.
