# Checklist avant publication

- [ ] Choisir l’hôte, le domaine et les règles de pare-feu. Autoriser uniquement les entrées 80/443 et un accès administratif restreint.
- [ ] Établir la référence de charge, confirmer RAM, CPU et stockage, puis vérifier les images sur l’architecture cible.
- [ ] Scanner les dépendances Python, Dart et couches OS, examiner les vulnérabilités et épingler les digests retenus.
- [ ] Préparer le coffre de secrets et vérifier les permissions des fichiers. Séparer les secrets locaux et de production.
- [ ] Configurer les certificats, le renouvellement, les en-têtes, le reverse proxy et les WebSockets. Tester la redirection et les cookies Secure.
- [ ] Restaurer la sauvegarde dans une préproduction isolée. Vérifier les comptes, associations et volumes. Répéter le rollback.
- [ ] Valider les migrations, les healthchecks, les jobs Prefect après redémarrage et les alertes Node-RED.
- [ ] Recetter Google Web, Google Android signé et l’OTP par SMTP avec des comptes et destinataires autorisés.
- [ ] Contrôler les 49 empreintes, 19 runs, Random Forest v2, seuil 0,37 et le ciblage de référence.
- [ ] Signer l’APK release, contrôler l’empreinte du certificat, installer sur un Android de préproduction et vérifier toutes les pages et exports.
- [ ] Valider la politique de confidentialité, la rétention des sauvegardes et le plan d’incident avant la bascule.
