# ADR-0002 — Monolithe modulaire pour le cœur de plateforme

- **Statut** : Proposé
- **Date** : 2026-12-10

## Contexte

Le périmètre couvre ingestion, publication, retrieval, graphe, gouvernance, API et interface. Les exigences de débit, équipes autonomes et déploiement distribué ne sont pas établies.

## Décision

Commencer avec un backend Python/FastAPI organisé par modules métier, une API commune et un worker séparé de processus mais partageant le code métier. React/TypeScript est la console. Garder des ports/adaptateurs pour stockage Git, sources, extracteurs et modèles.

## Alternatives

- Microservices : rejetés au départ, car multiplient réseau, contrats opérationnels et observabilité avant validation des frontières.
- Backend serverless : rejeté provisoirement, traitement long et dépendance au stockage Git exigent une cible non établie.
- Framework agentique autonome : différé, pipeline déterministe avec étapes explicites suffit pour prouver gouvernance et reprise.

## Conséquences

Déploiement/test local simple et refactorisation possible à partir de métriques; modules doivent préserver frontières pour éviter monolithe fortement couplé. Extraire un service seulement avec charge, isolation ou cycle de déploiement démontré.
