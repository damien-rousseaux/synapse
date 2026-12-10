# Knowledge — feuille de route proposée

## Incrément 0 — Décisions et socle de dépôt

Créer le dépôt autonome, conventions d’équipe, architecture et ADR approuvés, contrats d’API initiaux, configuration locale reproductible, CI, tests et bundle de démonstration non confidentiel. Vérifier un aller-retour parse/écriture OKF sans perdre champs inconnus.

**Acceptation** : installation documentée depuis clone propre; CI vérifie lint/types/tests et conformité; bundle versionné avec un commit; aucun secret; applications API/frontend démarrent localement.

## Incrément 1 — Référentiel et lecture

Parser les bundles OKF v0.3, indexer métadonnées et Markdown en PostgreSQL FTS, exposer opérations `get_knowledge`, `search_knowledge`, `get_related_knowledge` (liens) et contrats versionnés. Afficher Explorer minimal avec provenance/version. Les index sont reconstruits depuis Git.

**Acceptation** : recherche reproductible, type inconnu et extensions conservés, filtrage d’accès testé, erreurs de projection visibles et index reconstruisible.

## Incrément 2 — Sources locales et ingestion

Sources de fichiers Markdown/répertoires locales; identités stables, empreinte, historique de runs, détection de changements/doublons, extraction sécurisée, déclenchement manuel, états Dashboard/Sources. Ajout de PDF/DOCX ensuite seulement avec extracteurs isolés et fixtures.

**Acceptation** : modification identifiée par révision/hash, relance idempotente, sources/outputs traçables et aucun parcours ne contourne ACL.

## Incrément 3 — Propositions et gouvernance

Pipeline déterministe pilotant extraction/structuration contrôlée, schéma de proposition, validations OKF vs règles internes, diff, revue humaine et Publisher Git. SSE, journal événementiel et relance.

**Acceptation** : agent incapable d’écrire canon directement; approbation enregistrée; commit attribuable; rollback possible; indexation indépendante du commit.

## Incrément 4 — Intégration agents et RAG

API agent `get_context`, `propose_knowledge_update`, `analyze_knowledge_impact`, `validate_knowledge`, scopes service, citations et abstention; évaluation sur corpus/questions de démo. Adaptateur MCP si le harness l’adopte explicitement.

**Acceptation** : contexte versionné, sources citées, contrôles d’accès négatifs, contradictions/absence signalées; baseline lexicale évaluée avant recherche vectorielle.

## Incrément 5 — Cartographie et expérience de supervision

Vues graphe et arbre synchronisées, filtres, profondeur, chargement progressif, regroupement et repérage de relations orphelines/contradictoires/non vérifiées. Monitoring complet et santé de projections.

**Acceptation** : navigation par graphe/arbre ouvre le même concept; état du bundle séparé de l’état des index; alternative accessible à la vue canvas.

## Incrément 6 — Connecteurs et exploitation

Connecteurs Git, URLs/tech docs, formats bureautiques selon priorités; planifications, politique suppression/retention, OIDC, durcissement et déploiement. Moteur vectoriel ou broker dédié uniquement sur besoins chiffrés.

**Acceptation** : sécurité, restauration, purge, supervision et montée en charge vérifiées dans cible d’exploitation.

## MVP recommandé

Un utilisateur/équipe dans une instance locale, dépôt Git local de bundles OKF, PostgreSQL, API et worker, sources locales Markdown, recherche lexicale, proposition avec revue humaine, publication contrôlée, fiche Explorer et dashboard minimal. Chat, connecteurs web et graphe riche ne bloquent pas la valeur initiale; ils reposent sur des contrats et données traçables établis au MVP.

## Critères de passage communs

Chaque incrément inclut tests automatisés pertinents, migration/contrat, guide d’usage, scénario de démonstration reproductible et vérification sécurité. Une fonctionnalité n’est pas annoncée comme disponible si elle n’est qu’un écran ou un stub. Le passage d’un incrément à l’autre requiert approbation de ses critères et risques résiduels.

## Décisions à obtenir avant l’implémentation

Confirmer le profil utilisateur initial et l’usage mono-utilisateur vs équipe; politique de publication par défaut (proposition humaine obligatoire recommandée); taxonomie interne initiale; modèle d’accès et classification; disponibilité d’un fournisseur de modèle/embeddings et contraintes de données; environnement cible et exigences OIDC. Les détails de choix facilement réversibles (librairie UI, bibliothèque de parsing) peuvent être tranchés lors du socle après preuve de compatibilité.
