# ADR-0003 — Git canonique, PostgreSQL opérationnel et recherche initiale

- **Statut** : Proposé
- **Date** : 2026-12-10

## Contexte

Les connaissances publiées doivent être auditables, diffables et restaurables. Les sources, exécutions, propositions, ACL et index nécessitent requêtes transactionnelles et statuts opérationnels.

## Décision

Git contient les bundles OKF publiés; PostgreSQL contient métadonnées opérationnelles, ACL, événements/outbox, propositions et projections. PostgreSQL Full Text Search est la première recherche lexicale. Graphe et index sont reconstruits depuis commits. Une file PostgreSQL/outbox et worker suffisent au MVP jusqu’à mesure indiquant le besoin d’un broker.

## Conséquences et limites

Publication commit puis indexation asynchrone implique deux états visibles. L’idempotence et le suivi de commit source sont requis. Plusieurs éditeurs ou instances nécessitent verrouillage/coordination fiable du dépôt avant mise en production. Pas d’engagement de vector search ni graphe spécialisé avant benchmark et besoin produit démontré.
