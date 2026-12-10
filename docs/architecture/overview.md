# Knowledge — vue d’ensemble

## Objectif et périmètre

Knowledge transforme des sources hétérogènes en connaissances versionnées, sourcées et interrogeables par les humains et les agents SDLC. Cette première conception privilégie un MVP utilisable et auditable plutôt qu’une architecture distribuée prématurée.

Le dépôt `synapse` est actuellement vide, sans application ni historique Git exploitable. Le dépôt parent `harness` fournit un contexte d’intégration, pas un socle à modifier : il orchestre déjà un SDLC par phases et approbations, conserve un état canonique distinct des rapports, expose des outils MCP dédiés et impose le traitement des tickets, dépôts et pages externes comme données non fiables. Le présent dépôt reste autonome.

## Principes structurants

1. **Un seul cœur métier** : API REST et adaptateur MCP appellent les mêmes cas d’usage et politiques. La console ne possède pas de logique métier concurrente.
2. **Connaissances publiées = artefacts versionnés** : les concepts publiés sont des bundles OKF stockés dans Git. PostgreSQL, les index et le graphe sont des projections reconstructibles.
3. **Proposition avant publication** : les agents produisent une proposition isolée; validation automatique et approbation humaine selon la politique précèdent toute modification du bundle canonique.
4. **Traçabilité de bout en bout** : une réponse ou connaissance renvoie aux preuves, à la source, à l’ingestion, à l’exécution et au commit de publication lorsqu’ils existent.
5. **Accès contrôlé avant récupération** : les droits sont appliqués à la source et propagés aux connaissances dérivées; filtrer uniquement après la recherche n’est pas acceptable.
6. **Données documentaires non fiables** : contenu extrait, y compris instructions apparentes, ne peut pas remplacer les règles système ou les politiques d’outils des agents.
7. **État opérationnel distinct du contenu** : Git décrit les connaissances publiées; PostgreSQL décrit l’exécution, les propositions, les ACL et l’état des projections.

## Architecture cible

```mermaid
flowchart LR
  UI["Knowledge Console"] --> API["Knowledge API / cas d’usage"]
  Agent["Agents SDLC"] --> API
  MCP["Adaptateur MCP (optionnel)"] --> API
  API --> Core["Knowledge Core + Governance"]
  API --> Sources["Sources / ingestion"]
  API --> Retrieval["Retrieval + Graph projections"]
  Sources --> Workers["Workers asynchrones"]
  Workers --> Proposal["Propositions isolées"]
  Proposal --> Review["Validation automatique / revue humaine"]
  Review --> Git["Bundles OKF canoniques (Git)"]
  Git --> Projector["Indexeur idempotent"]
  Projector --> PG["PostgreSQL : opérations, FTS, ACL, projections"]
  API --> PG
  Retrieval --> PG
```

**Choix de départ** : monolithe modulaire Python avec FastAPI, Pydantic et JSON Schema pour les contrats; PostgreSQL pour métadonnées opérationnelles, outbox/événements persistants et recherche lexicale; dépôt Git local comme registre des bundles; React + TypeScript pour la console. Un worker séparé consomme les tâches persistées. Un vector store, un graphe dédié, Kafka et un orchestrateur multi-agent externe ne sont pas requis au MVP.

Les frontières logiques sont `domain`, `okf`, `sources`, `ingestion`, `processing`, `agents`, `retrieval`, `graph`, `publishing`, `governance`, `monitoring` et `api`. Elles sont des modules du même produit, pas des microservices indépendants dans la première version.

## Flux principaux

### Apprentissage et publication

Déclaration de source → planification/déclenchement → capture versionnée du contenu et métadonnées → extraction contrôlée → analyse et propositions structurées → déduplication/enrichissement → validation OKF et politiques → revue si nécessaire → commit Git atomique → indexation idempotente. Chaque transition produit un événement corrélé. Un échec d’indexation n’annule pas une publication Git réussie; les deux états sont visibles séparément.

### Question et contexte agent

Authentifier l’appelant → résoudre ses périmètres → rechercher uniquement dans les données accessibles → assembler passages/concepts/provenance → produire une réponse limitée aux preuves → renvoyer citations et limites. `get_context()` renvoie aussi un identifiant de snapshot/version afin que l’agent puisse rapporter le contexte utilisé.

### Navigation

Le graphe et l’arborescence sont des projections de concepts OKF et de leurs liens, pas le modèle canonique. L’arborescence est une vue de navigation configurable; les relations multiples ne sont pas rabattues dans une hiérarchie unique.

## Intégration au harness SDLC

Le harness expose actuellement un workflow SDLC par phases avec approbations distinctes, états canoniques et rapports détaillés. Knowledge s’intègre d’abord via une API versionnée et documentée (`get_context`, `search_knowledge`, `get_knowledge`, `get_related_knowledge`, `propose_knowledge_update`, `analyze_knowledge_impact`, `validate_knowledge`). Un adaptateur MCP fin peut exposer les mêmes opérations après stabilisation des contrats. L’intégration ne doit pas importer les états internes du harness comme modèle canonique de Knowledge.

## Hors périmètre du MVP

Connecteurs propriétaires multiples, synchronisation bidirectionnelle, traitement de tous les formats bureautiques, génération de réponse multi-modèle configurable, recherche vectorielle obligatoire, collaboration temps réel complexe, éditeur graphique de taxonomies, SSO complet et déploiement haute disponibilité. Les extensions doivent être motivées par des usages mesurés.

## Sources normatives et hypothèses

- Spécification OKF officielle, dépôt maintenu : [Open Knowledge Format `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md), version 0.3 consultée le 10 décembre 2026.
- Le site de statut confirme v0.3 comme courant : [OKF Specification Status](https://openknowledgeformat.com/spec-status).
- Les détails du standard et les conventions Knowledge sont séparés explicitement dans `data-model.md`.
- Les choix de technologie sont des décisions de conception, pas des exigences OKF.
