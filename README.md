# PANDA Diagnostic V3 — candidat premium, non publié

**À ne pas fusionner dans main :** V3 nécessite un service serveur pour le compte-rendu email. GitHub Pages ne peut pas exécuter ce service Python. La V1 en ligne et la V2 candidate restent intactes.

## Ce qui change

- Les 10 questions, 40 choix, 5 dimensions, calcul (25–100) et repères de V2 sont préservés.
- Accueil allégé, identité PANDA, vue d’ensemble et premier pas prioritaire ; en cas d’égalité, aucune priorité arbitraire.
- Résultat écran toujours gratuit sans email. Le véritable bilan premium PDF de trois pages est proposé **après** les résultats : radar et scores, leviers d’action, programme J1–J7, fiche personnelle de préparation d’échange. Ne pas confondre avec l’impression libre du navigateur.
- Vérification email à six chiffres (10 min, 5 essais) : un premier message neutre, puis le PDF en pièce jointe au destinataire vérifié. Les dix réponses ne quittent jamais le navigateur ; le service reçoit les 5 scores et le pseudonyme éventuel uniquement à la validation du code. Pas de compte, cookie, tracking ou stockage de résultat dans le CRM.
- Une case de marketing facultative, non cochée, n’est présentée en mode SMTP que si le connecteur CRM est configuré. Le consentement ne conditionne jamais la livraison du bilan.
- Les CTA masterclass/Cockpit et le partage public sont configurables ; sans URL confirmée ils sont masqués/désactivés. Aucune fausse confirmation d’envoi. Prévisualisations LinkedIn/Instagram et parent Système.io réel toujours à tester.
- Styles d’impression A4 avec 13 mm de marge et titres solidaires. Le PDF enrichi est généré séparément, avec trois pages A4 dessinées et marges fixes de 40 pt.

## 1. Tester en local sur Windows (sans aucun vrai email)

1. Télécharger le ZIP de cette branche, puis extraire tout dans un dossier.
2. Double-cliquer sur **LANCER-PANDA-DEMO.bat** (Python 3.14 déjà installé). Le script installe les dépendances PDF, lance le serveur sur ton ordinateur et ouvre le navigateur. Si l’ouverture est trop rapide, actualiser la page http://127.0.0.1:8000 après le message du serveur.
3. Faire le diagnostic comme d'habitude, avec ou sans pseudonyme.
4. Saisir exclusivement une adresse fictive, par exemple `alex@example.test`. En démo, le code est affiché localement à l'écran. Aucun email ne part ; aucun contact n'est créé.
5. Saisir le code et cliquer « Vérifier et recevoir mon bilan PDF ». Un téléchargement de démonstration apparaît. Le PDF est réellement généré à partir du diagnostic.
6. Fermer le serveur avec Ctrl+C dans sa fenêtre.

Alternative PowerShell, dans le dossier décompressé :
```powershell
py -3.14 -m pip install -r requirements.txt
py -3.14 -X utf8 serveur.py --demo
```
Puis ouvrir http://127.0.0.1:8000.

**Important :** double-cliquer sur index.html seul permet de consulter le questionnaire mais pas d'envoyer un bilan. Le service local est nécessaire pour tester la réception.

## 2. Recette automatique

Double-cliquer sur **RECETTE-PANDA-V3.bat**. Le navigateur Chromium installé lors de la V2 est réutilisé. Sinon, installer Playwright et Chromium :
```powershell
py -3.14 -m pip install playwright -r requirements.txt
py -3.14 -m playwright install chromium
py -3.14 -X utf8 tests\navigateur.py
```
Le dossier Téléchargements\PANDA-V3-recette contient les captures, un PDF de démonstration, une impression standard et le JSON des tests. Aucune donnée réelle ni navigation commerciale. Ne pas exécuter avec de vraies adresses.

Autres tests (Python local et Node.js si disponible) :
```sh
python -m pip install -r requirements-test.txt
python tests/test_service.py
node tests/calculs.cjs
node tests/etat-interface.cjs
```

## 3. Mise en service réelle (bloquée, validation propriétaire requise)

### Conditions techniques
L'application WSGI et les ressources statiques doivent être servies par **la même origine HTTPS**, par exemple un sous-domaine propriétaire. Prévoir un hébergement compatible avec Python/WSGI et les envois SMTP, une configuration TLS et un reverse proxy. Le serveur wsgiref utilisé par les .bat est réservé à la boucle locale : **ne jamais l'exposer publiquement**.

Exemple de commande Linux de préproduction (Gunicorn à installer sur l'hébergement choisi, un seul processus pour cohérence des jetons en mémoire, plusieurs threads) :
```sh
gunicorn --workers 1 --threads 4 --bind 127.0.0.1:8000 'serveur:create_app()'
```
Pas de déploiement, nouvelle dépense ou activation de service autorisés par cette livraison. Le code est un candidat de recette et doit être revu dans le contexte réel d'hébergement (limites, proxy, sécurité, SMTP, confidentialité).

La configuration se fait avec variables d'environnement **serveur uniquement** (voir .env.example). Ce fichier est documentaire ; le serveur ne charge pas automatiquement un .env. Utiliser le coffre de secrets de l'hébergeur, ne jamais mettre identifiants/API keys dans index.html, GitHub, ou le chat.
- `PANDA_MODE=disabled` : défaut, aucun envoi.
- `PANDA_MODE=smtp` : nécessite origine/public URL HTTPS, URL de notice, SMTP authentifié TLS (465 SSL ou 587 STARTTLS), expéditeur vérifié. Les valeurs sont à fournir après décision. Un envoi accepté par le serveur SMTP ne prouve pas sa livraison en boîte : recette avec adresse de test autorisée, SPF/DKIM/DMARC, indésirables, erreurs et délais.
- Le CRM, facultatif, reçoit un webhook HTTPS authentifié par Bearer token **seulement après vérification de l'adresse et consentement explicite**. Le scénario Make/Système.io doit être créé et testé séparément ; il doit dédupliquer par email, enregistrer le texte/version/date du consentement, gérer désinscriptions et exceptions. Aucune note, prénom ou réponse n'y est transmis. Sans ce connecteur configuré, la case n'est pas proposée. Un échec CRM ne bloque pas la livraison PDF et n'est pas déclaré comme succès d'inscription.
- Aucun SMTP réel ni webhook réel n'a été testé. La recette serveur utilise un SMTP simulé qui contrôle la pièce jointe.

### Décisions métier et confidentialité
- Confirmer les destinations validées : masterclass (date, durée, replay) et Cockpit 37 € (URL de commande effective et conditions). La V3 désactive les CTA non configurés. Si un lien de RDV est souhaité, le définir lors d'une évolution séparée.
- Confirmer le responsable de traitement, le contact d'exercice des droits, la base légale, les prestataires et leur durée de conservation, la notice détaillée, la délivrabilité et la politique de suppression. Les codes expirent après 10 minutes ; challenge et adresse sont gardés en mémoire jusqu'à utilisation/expiration avec purge aux demandes suivantes, aucune base de résultats locale. Le transport des emails et leurs pièces jointes impliquent une conservation possible chez les services de messagerie, y compris le destinataire.
- Le PDF email est une pièce jointe au destinataire vérifié ; ce n'est pas un coffre-fort chiffré de bout en bout. Le rapport est un outil pédagogique et non médical ; éviter toute collecte de données individuelles dans le CRM, tout usage d'évaluation des salariés ou conservation de rapports par défaut.
- Protection anti-abus : codes aléatoires, hash HMAC des codes, jeton aléatoire à usage unique, plafond d'essais et de demandes par origine/IP/email, validation stricte des champs, requêtes JSON même origine, aucun accès statique aux sources/secrets, CSP et TLS SMTP. Les limites en mémoire sont locales à un processus et se réinitialisent au redémarrage ; prévoir une limitation distribuée si besoin, reverse proxy sécurisé, protection anti-abus en périphérie et monitoring agrégé sans données nominatives. Ne pas retirer les limites pour passer en production. L'IP est prise dans REMOTE_ADDR, jamais depuis un en-tête non fiable ; la stratégie proxy doit être vérifiée (si toutes les IP sont celle du proxy, les plafonds peuvent s'appliquer collectivement).

### Intégration Système.io
Renseigner l'origine exacte autorisée dans PANDA_PARENT_ORIGIN (scheme et domaine ; aucun chemin). Le serveur utilise une CSP frame-ancestors et envoie uniquement un message hauteur à cette origine depuis l'iframe. Sans l'origine, aucun message inter-page ; sur un parent réel dont le referrer ne transmet pas l'origine, prévoir scroll/hauteur fixe. Contrôler le fragment HTML dans integration-systeme-io.md sur une page de recette, puis sur mobile physique.

Le parcours ne sera mis en ligne qu'après validation du propriétaire et recette en conditions réelles. En particulier, ne pas fusionner la V3 sur GitHub Pages en pensant que cela activera le service de messagerie.

## 4. Données / décisions pédagogiques
Les sept jours et la fiche d'échange sont de nouvelles propositions éditoriales et non un protocole psychométrique ou médical certifié. Aucun conseil de récupération ne doit compenser une surcharge organisationnelle. Revue PANDA STRATÈGE et propriétaire préalable à publication. Les scores et leur calcul sont ceux de V2. La priorité affichée respecte les égalités ; si les 5 dimensions sont ressources perçues, elle invite à les entretenir.
