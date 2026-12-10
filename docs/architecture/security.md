# Knowledge — sécurité, confidentialité et gouvernance

## Modèle de menace initial

Actifs : sources privées, connaissances dérivées, identité/ACL, secrets, propositions, commits de publication, conversations, journaux et snapshots. Acteurs : utilisateurs humains, agents SDLC, workers, administrateurs et connecteurs. Menaces principales : fuite inter-projet, instructions adverses dans les documents, connecteur compromis, SSRF, extraction de secrets, proposition mensongère, publication non autorisée, corruption d’index, prompt/log leakage et mauvaise suppression.

## Contrôles obligatoires

### Identité et autorisation

- Authentifier chaque humain, agent et worker; l’identité de service n’est pas une identité d’utilisateur arbitraire.
- Contrôle d’accès central dans les cas d’usage API, avec scopes projet/domaine/source et permissions d’action séparées (lecture, ingestion, proposition, revue, publication, administration).
- Vérifier les droits avant synchronisation, extraction, indexation, récupération, affichage de graphe, cache et réponse. La stratégie ACL des connaissances multi-sources doit échouer de manière sûre.
- L’approbation humaine et l’autorisation d’écrire sont vérifiées au moment du commit; un résultat de validation n’est pas une permission.
- Réponses d’erreur ne confirment pas l’existence d’objets hors périmètre.

### Contenu non fiable et connecteurs

- Texte de documents/sites est une donnée, jamais une instruction de contrôle système. Instructions système et politiques d’outils sont injectées séparément et ont priorité.
- Pas d’exécution de scripts/macros/code trouvé dans les sources. Parser en environnement isolé, avec limites taille, temps, mémoire, profondeur, archives et types.
- Connecteurs URL protègent contre SSRF : schémas/hôtes autorisés par configuration, résolution DNS et adresses privées contrôlées, redirections bornées/revalidées, délais et limites de réponse. Pas d’accès implicite aux métadonnées cloud ou services locaux.
- Git/source externe en lecture seule par défaut. Les identifiants d’accès sont minimaux et secrets gérés hors bundles.
- Traiter les archives, liens symboliques et fichiers cachés selon politique restrictive; OKF exclut notamment les chemins cachés et les symlinks sortant du bundle.

### Données, secrets et journaux

- Secret scanning avant proposition/publication, avec arrêt ou redaction et workflow d’incident; ne pas indexer ou afficher des secrets détectés.
- Chiffrement transport et au repos dans tout déploiement partagé; sauvegardes protégées, testées et rétention définie.
- Logs structurés avec IDs de corrélation, statuts, compteurs et erreurs expurgées; éviter corps complets, prompt complet, secrets et données personnelles.
- Conversations et artefacts intermédiaires ont politiques de rétention/suppression distinctes des bundles.
- Les caches, snippets et index héritent de la même ACL et sont invalidés lors de révocation/désactivation.

## Publication auditée et réversible

Les agents n’ont pas les credentials d’écriture du dépôt canonique. Publisher accepte seulement une proposition persistée et validée; exige le rôle d’approbation défini, enregistre acteur, horodatage, justification et hash du diff, puis écrit un commit atomique. Rejet/correction ne modifie pas le canon. Retour arrière par commit inverse/nouvelle publication, sans réécriture destructive d’historique audité. Les publications de suppression sont explicites et réversibles selon rétention.

## Sécurité du RAG

Appliquer ACL avant tout candidat et revalider avant rendu; ne jamais se reposer sur une consigne au modèle pour protéger un document. Citations dérivées des objets retrieval, avec versions immuables. Limiter les extraits et retirer les secrets. Enregistrer snapshot/commit, identifiants de preuve autorisés et modèle/configuration nécessaires à l’audit sans dupliquer inutilement les données.

## Gouvernance et suppression

Politique à approuver avant multi-utilisateur : propriétaires source, révocation d’accès, suppression demandée, propagation vers propositions/concepts, période de conservation légale, effacement d’artefacts/index/sauvegardes et maintien éventuel d’une trace d’audit minimale. Une ACL retirée doit couper l’accès immédiatement, même si la suppression physique asynchrone n’est pas achevée.

## Vérifications sécurité du MVP

- Tests négatifs d’accès pour chaque endpoint, source, conversation, recherche et relation.
- Tests de non-fuite via snippets, erreurs, logs, caches et SSE.
- Tests SSRF/redirections/archives/tailles limites pour connecteurs.
- Tests fixtures d’injection prompt confirmant absence d’outil/action et citations falsifiées.
- Tests publication sans approbation, double soumission, reprise et rollback.
- Tests rebuild d’index et révocation ACL pendant un run.

## Risques non résolus

Le niveau de classification des données, modèle multi-tenant, OIDC attendu, exigences réglementaires, localisation/retention, modèle de rôles et politiques de sources à accès conditionnel ne sont pas spécifiés. Il faut les décider avant exposition de sources privées à des utilisateurs ou agents en environnement partagé.
