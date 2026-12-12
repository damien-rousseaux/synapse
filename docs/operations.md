# Exploitation locale

## Données et confidentialité

`KNOWLEDGE_HOME` désigne le répertoire de données; par défaut, `data/` est relatif au répertoire courant. Il contient la base SQLite, ses éventuels fichiers WAL et le dépôt Git `bundles/`. Les documents indexés, extraits, propositions, décisions et événements peuvent contenir des informations sensibles. Le bundle Git seul ne sauvegarde pas la base opérationnelle.

Le trousseau système conserve les clés OpenAI et les jetons GitHub séparément; ils ne sont pas inclus dans la sauvegarde ci-dessous. Après restauration sur une autre machine, reconfigurer les credentials dans l'interface. L'accès à OpenAI transmet des extraits lors du chat et les documents sélectionnés lors de la compilation sémantique; une recherche web de concept transmet la demande et les directives au fournisseur.

## Sauvegarde cohérente

1. Arrêter le serveur et tout autre processus utilisant le même `KNOWLEDGE_HOME`, y compris le serveur MCP; attendre la fin de leur arrêt.
2. Copier **tout le répertoire de données**, y compris les fichiers cachés de `bundles/.git` et les éventuels fichiers SQLite `-wal` et `-shm`, vers un emplacement de sauvegarde protégé. Ne pas copier seulement la base pendant que des écritures sont en cours.
3. Protéger la sauvegarde selon la sensibilité des données, conserver les sources nécessaires séparément et tester périodiquement une restauration isolée. Ne pas la commiter dans le dépôt.

## Restauration et vérification

1. Arrêter tous les processus concernés. Conserver intacte la sauvegarde ainsi que toute instance existante; copier la sauvegarde dans un nouveau répertoire vide.
2. Définir `KNOWLEDGE_HOME` sur cette copie et démarrer l'application sans option d'ingestion. Vérifier la santé de l'API, les sources et propositions, puis le dernier commit et les concepts du bundle. Vérifier séparément le trousseau si des connecteurs ou le LLM sont nécessaires.
3. Si la copie est satisfaisante, suivre la procédure locale de remplacement de l'instance; conserver l'ancienne jusqu'à validation. Une ré-ingestion peut reconstruire les documents indexés depuis les sources disponibles, mais pas les décisions, propositions et historiques perdus.

## Limites d'exploitation

L'API n'a pas d'authentification ni d'ACL multi-utilisateur. La conserver sur la boucle locale; un déploiement partagé nécessite une authentification, des autorisations, une gestion des secrets et une supervision adaptées. Les documents externes sont non fiables et les filtres de secrets ne garantissent pas la détection exhaustive. Les réponses générées doivent être vérifiées sur leurs sources. Les archives bureautiques prises en charge ne constituent pas une extraction PDF générale.

Les requêtes navigateur vers des hôtes autres que `localhost`, `127.0.0.1` ou `::1` sont refusées lorsqu'elles portent les en-têtes d'origine ou Fetch Metadata. Les mutations inter-origines sont également refusées. Ces contrôles ne sont pas une authentification : les clients sans ces en-têtes et certains navigateurs anciens restent hors de leur portée.

Le schéma SQLite utilise des migrations versionnées à l'ouverture. Avant une mise à niveau, effectuer une sauvegarde cohérente : la migration ne crée pas de sauvegarde automatique.

Les connecteurs HTTP refusent les adresses non publiques, y compris localhost et les réseaux privés; les redirections restent sur la même origine et sont contrôlées à nouveau. Pour indexer un document local, utiliser une source locale plutôt qu'une URL locale.

Le chat renvoie un identifiant `evidence_snapshot` calculé sur le commit du bundle et les éléments retournés, ainsi qu'une empreinte de contenu par élément. Il identifie ces éléments mais ne constitue pas une archive des versions complètes des sources : conserver les sources et la réponse si leur restitution est nécessaire. Le contrôle des références numériques détecte les références absentes ou hors plage; il ne prouve ni qu'une affirmation est exacte ni qu'elle découle de la citation.

## Traitements interrompus

Une publication interrompue après son commit Git est réconciliée avec la base au démarrage ou à la prochaine revue. Si le bundle contient des modifications non commitées, les examiner et les résoudre manuellement avant de reprendre une publication; ne pas les supprimer sans les comprendre.

Une extraction abandonnée peut être marquée en échec avec `POST /api/extractions/{run_id}/interrupt`. L'opération refuse une extraction encore active. Elle ne relance pas le travail : examiner les propositions et la couverture déjà enregistrées avant de lancer un nouveau lot, notamment si certaines publications ont déjà eu lieu.
