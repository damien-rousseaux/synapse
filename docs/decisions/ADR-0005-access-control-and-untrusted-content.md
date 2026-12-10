# ADR-0005 — Appliquer l’accès avant retrieval et traiter le contenu comme non fiable

- **Statut** : Proposé
- **Date** : 2026-12-10

## Contexte

Les sources peuvent contenir données privées et instructions hostiles. Les résumés, graphes, extraits et réponses RAG peuvent divulguer autant que le document lui-même.

## Décision

Chaque opération reçoit une identité authentifiée et un scope d’accès dérivé côté serveur. Les candidats sont filtrés avant d’entrer dans un prompt; citations et graphes sont également autorisés. Tout contenu documentaire est encapsulé comme donnée non fiable et ne peut pas changer instructions système ou autorisations d’outils. Les connecteurs appliquent limites et protections SSRF; extraction n’exécute pas le contenu.

Pour les connaissances provenant de plusieurs sources, appliquer par défaut l’intersection des droits requis par les preuves exposées, et refuser toute exposition ambiguë jusqu’à politique plus précise.

## Conséquences

Les ACL doivent être présentes dans les index/projections et revérifiées lors du rendu; le post-filtrage seul est interdit. Les tests incluent fuite via snippet, cache, graphe, conversation et événements. Le modèle multi-tenant et la classification des données doivent être finalisés avant déploiement partagé.
