# Diagnostic PANDA V2 — proposition de développement

Auto-diagnostic de prise de poste managériale de Stéphane Vachet.

**Branche de travail indépendante, non validée pour la production.** Ne pas fusionner avant validation pédagogique, commerciale et tests de navigateur. Production existante : https://casim1106-commits.github.io/diagnostic-panda/

## Lancer et tester

- Télécharger la branche en ZIP, décompresser, puis ouvrir `index.html`. Pour reproduire les conditions d’hébergement, utiliser un serveur local : `python -m http.server 8000`, puis ouvrir http://localhost:8000. Aucun serveur n’est nécessaire en production hors hébergement statique.
- Test de calcul exhaustif : `node tests/calculs.cjs` (Node.js).
- Tests JavaScript avec DOM simulé : `node tests/etat-interface.cjs` (Node.js).
- Tests navigateur : installer Python/Playwright et Chromium depuis leurs sources officielles, puis `python tests/navigateur.py`. Le script peut utiliser un navigateur installé en renseignant `PANDA_CHROMIUM_PATH`. La variable `PANDA_TEST_OUTPUT` définit le dossier des rapports et captures. Aucune inscription ou transaction réelle.
- Ne pas confondre tests simulés et tests de navigateur réels. Le Chromium de l’environnement d’audit était absent ; le script navigateur doit encore être exécuté sur la V2.

## Ce qui est préservé

10 questions et 40 réponses d’origine, cinq dimensions, barème 1–4 et formule historique (25–100; moyenne des cinq scores arrondis), panda et couleurs, polices locales Bebas Neue et Inter, accès libre aux résultats.

## Ce qui change

- Prénom ou pseudonyme facultatif. Traitement dans la page, aucun formulaire email, aucun stockage persistant ni collecte de scores.
- Radar SVG natif, sans Chart.js ni CDN ; résultat textuel indépendant. Polices locales avec leurs licences SIL OFL dans `fonts/`. Les fichiers sont des sous-ensembles latin/latin étendu.
- Repères 75–100, 50–74, 25–49 conservés depuis les seuils de barres historiques. La V2 propose de remplacer les identités de « profil » par une situation actuelle, de prendre en compte toutes les dimensions et de distinguer les égalités ; validation pédagogique indispensable.
- Impression/PDF via le navigateur ; aucun email réel. L’ancienne promesse de diagnostic et ressources par email est indiquée comme indisponible, le choix définitif appartient au propriétaire.
- CTA indépendants des scores. Le lien masterclass est vérifié (page gratuite) ; le Cockpit affiche bien 37 € mais sa page de vente contient une destination de commande provisoire `LIEN_COMMANDE`. Ne pas promettre un achat fonctionnel. Pas de RDV individuel tant que la destination réelle n’est pas fournie. Ces pages ne sont pas modifiées.
- Partage du seul lien public, sans données personnelles. Image Open Graph 1200×630 `partage-panda.jpg`, à tester après publication autorisée.
- Iframe : message de hauteur vers l’origine du referrer HTTP(S) seulement ; aucun message si referrer absent. Tester l’intégration réelle dans Systeme.io avant publication. Le parent doit vérifier l’origine de l’iframe avant d’appliquer sa hauteur.
- CSP locale sans connexion ni formulaire ; les liens externes volontaires s’ouvrent dans un nouvel onglet. Aucun pixel ni mesure d’audience. L’hébergeur et le parent d’une iframe peuvent avoir leurs propres journaux.
- Sur la page de destination masterclass : vérifier la durée (60 min + Q&R et 90 min), le jour (jeudi/mercredi), la date évoquée et le replay (24/48 h). Ne pas les reproduire tant qu’ils ne sont pas harmonisés.

## Maintenance

- `index.html` : interface, questions, règles de calcul, restitution et liens. `calculateScores` est la fonction pure ; garder les tests exhaustifs si le barème est modifié, et demander une validation pédagogique préalable.
- `panda.webp` : visuel original.
- `partage-panda.jpg` : image sociale (origine locale, à régénérer si l’identité évolue).
- `fonts/` : polices et licences.
- `tests/` : scripts de calcul, simulation DOM et parcours navigateur.
- UTM sans score : par exemple `?utm_source=linkedin&utm_medium=organic_social&utm_campaign=diagnostic_panda` ou `utm_source=instagram`. Ils distinguent la source de l’URL, mais ne produisent pas de statistiques sans dispositif autorisé.

## Restauration et déploiement

Commit initial vérifié : `1ff6b5ab68209e059ab0bb59a4851bf3039df963` (dernier déploiement Pages constaté sur main, 29/11/2026, action 46281684510). Ne pas modifier main pendant la revue. Le dépôt public a été conservé ; pas de déploiement V2 ni de fusion. Vérifier Settings > Pages, valider la PR et tous les tests réels avant publication.

Si une future mise en production autorisée doit être annulée, créer une PR de revert ciblé du commit de fusion V2 (ou restaurer les fichiers depuis le commit initial sur une branche dédiée), vérifier le diff puis fusionner uniquement cette restauration avec consentement. Ne pas réinitialiser de force main. Conserver les changements tiers intervenus entre-temps. Vérifier le retour de la page publique et le résultat GitHub Actions.
