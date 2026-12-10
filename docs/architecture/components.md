# Knowledge — composants et responsabilités

## Découpage logique

| Composant | Responsabilités | Données possédées |
| --- | --- | --- |
| Knowledge Core | Identité de connaissance, version publiée, relations, règles métier et cas d’usage partagés | Concepts publiés lus depuis bundles; modèle d’accès interne |
| Source Management | Déclarer, configurer, autoriser, planifier et désactiver une source; détecter empreintes et changements | Références de sources, ACL, curseurs de synchronisation |
| Ingestion | Découvrir et capturer les révisions d’une source; préserver métadonnées et empreinte | Runs d’ingestion et snapshots/artefacts temporaires |
| Processing | Extraction, normalisation, analyse, structuration, déduplication et validation | Sorties intermédiaires immuables liées au run |
| Agent Orchestrator | Construire le plan de traitement, déclencher et suivre les étapes/reprises | Runs, tentatives, statut, événements |
| Governance / Publisher | Évaluer les politiques, créer propositions, obtenir décision humaine, publier un commit atomique ou rejeter | Propositions, décisions, liens commits |
| Git bundle store | Stocker les documents OKF publiés et leur historique | Bundles canoniques, commits |
| Retrieval Engine | Recherche textuelle/structurée, filtrage ACL, assemblage de preuves pour RAG | Projections dérivées, versionnées par commit |
| Graph Engine | Construire nœuds/arêtes à partir des concepts et liens, naviguer et calculer impacts | Projection dérivée reconstructible |
| Knowledge Gateway / API | Authentifier, autoriser et exposer cas d’usage aux humains et agents | Aucun modèle métier parallèle |
| Web Console | Dashboard, sources, exécutions, recherche/chat, carte, revue, monitoring | État UI seulement; écritures via API |
| Monitoring | Événements, journaux expurgés, métriques, santé et fraîcheur des projections | Événements/outbox et métriques opérationnelles |

## Architecture d’exécution initiale

Un dépôt Python avec paquet `knowledge` et application FastAPI; worker(s) séparés du serveur web mais partageant les modules métier. Le stockage des bundles est une interface (`BundleStore`) avec implémentation Git locale au MVP. Les adaptateurs de sources (`SourceConnector`) et extracteurs (`Extractor`) sont des ports avec registre explicite, pas un framework de plugins avant besoin.

PostgreSQL héberge tables de sources, ACL, runs, propositions, événements/outbox, état d’indexation et documents/projections nécessaires à la recherche. FTS PostgreSQL fournit la recherche lexicale initiale. Les embeddings et graphe sont des index reconstructibles; différer leur moteur dédié jusqu’à démonstration d’un besoin qualité/performance qui ne peut être satisfait par PostgreSQL.

Pour le MVP, un worker utilisant une file persistante en PostgreSQL/outbox peut éviter l’ajout d’un courtier. L’adoption de Redis/RabbitMQ/Celery est un point de décision basé sur exigences de débit, reprise et planification. Les tâches sont idempotentes par identifiant et révision d’entrée.

## Contrats d’API

Versionner `/api/v1`. Contrats OpenAPI générés depuis FastAPI/Pydantic, événements sérialisés et validés par JSON Schema. Les opérations partagées sont des cas d’usage appelables par REST, MCP et tests; aucun appel direct UI à la base ou au dépôt Git.

Opérations agent initiales :

- `get_context(task, scope, filters, limit)` → snapshot, éléments sourcés, exclusions/limites.
- `search_knowledge(query, filters, scope)` → concepts/passes, score et provenance.
- `get_knowledge(id, version?)` → concept et version précise.
- `get_related_knowledge(id, relation_types?, depth, scope)` → voisins autorisés.
- `propose_knowledge_update(proposal)` → proposition persistée, jamais publication directe.
- `analyze_knowledge_impact(change)` → concepts/sources liés et justification.
- `validate_knowledge(proposal_id)` → rapport de conformité, sans accorder l’approbation de publication.

Toutes les opérations reçoivent une identité d’acteur et un contexte d’autorisation dérivés de l’identité authentifiée, pas d’un champ libre fourni par le client.

## Événements et traitement asynchrone

Événements métier minimaux : `source.created|updated|disabled`, `ingestion.started|completed|failed`, `processing.stage.started|completed|failed`, `proposal.created|validated|approved|rejected`, `publication.committed`, `projection.started|completed|failed`. Enveloppe interne : `event_id`, `correlation_id`, `occurred_at`, `actor`, `aggregate_id`, `type`, `schema_version`, `payload` expurgé. Écrire l’état et l’événement dans la même transaction (outbox), puis diffuser via SSE depuis l’API. WebSocket n’est pas nécessaire au MVP.

La reprise ne relance que les étapes idempotentes ayant les mêmes entrées; les artefacts intermédiaires sont conservés selon rétention et ACL. Les journaux ne contiennent ni contenu source complet ni secrets par défaut.

## Déploiement

Développement local reproductible avec API, worker, PostgreSQL et frontend. Un seul processus Git local est acceptable pour un service mono-instance; déploiement multi-instance exige un backend Git coordonné (bare partagé avec verrouillage sûr ou forge) avant ouverture à plusieurs éditeurs. Cette contrainte est un risque de déploiement, pas une garantie implicite de Git.

Authentification locale de développement peut être simple et isolée; un déploiement partagé doit utiliser OIDC/SSO et identifiants de service scellés. Les secrets sont injectés par environnement/gestionnaire de secrets et jamais dans les bundles.
