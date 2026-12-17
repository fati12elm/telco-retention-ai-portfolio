# Dimensionnement de l’hébergement

Le relevé local au repos donne FastAPI **151 Mio**, Streamlit **54 Mio**, PostgreSQL **25 Mio**, Nginx **10 Mio** et Node-RED **57 Mio**, soit environ **297 Mio** pour ces cinq conteneurs. Les rapports et artefacts observés occupent environ **39 Mio** avec le cache DVC et les artefacts MLflow. Ces mesures excluent les pointes, Prefect, le scheduler, les images, la base et la croissance des sauvegardes. Les chiffres ci-dessous sont des budgets initiaux.

| Option | RAM | CPU | SSD | Architecture |
|---|---:|---:|---:|---|
| Démonstration économique | 4 Gio minimum | 2 vCPU | 30 Gio | Hôte unique, services privés, registre à la demande |
| Plateforme publique stable | 8 Gio recommandé | 4 vCPU | 60 Gio | Hôte applicatif, sauvegardes externalisées, PostgreSQL local privé ou managé |
| Usage professionnel évolutif | 16 Gio applicatifs pour démarrer | 8 vCPU | 100 Gio ou plus | PostgreSQL et objets managés, orchestration et entraînement séparés, supervision et redondance |

Les manifestes de PostgreSQL, Nginx, Node-RED et MLflow déclarent ARM64 et AMD64. Les images applicatives ont été construites sur ARM64. Leur exécution AMD64 reste à recetter sur les digests choisis. Vérifier les manifestes des images, les roues Python et un scoring sur chaque cible, surtout si le registre optionnel est activé. Prévoir le port sortant 587 vers Gmail, DNS et HTTPS sortants pour OAuth. Les seules entrées publiques prévues sont 80 et 443. Les bases, journaux, lots, rapports et backups nécessitent un stockage persistant avec alertes d’espace et réplication des sauvegardes. Mesurer RSS, latence p95, débit et stockage sur une recette avec scoring et campagne concurrents avant de dimensionner un service public.

Docker Desktop a indiqué environ 844 Mo pour l’image API locale, 917 Mo pour Streamlit, 1,25 Go pour l’image Prefect avec son environnement de scoring, 883 Mo pour Node-RED, 393 Mo pour PostgreSQL et 77 Mo pour Nginx. Les couches communes peuvent être mutualisées. Prévoir de la place pour deux jeux d’images pendant un rollback.
