# ADR-0004 — Les agents proposent, le Publisher publie

- **Statut** : Proposé
- **Date** : 2026-12-10

## Contexte

Un corpus modifié directement par un agent peut propager erreurs, injection de contenu ou données non autorisées. Les changements doivent être justifiés, réversibles et audités.

## Décision

Les agents peuvent lire et créer des propositions; ils ne possèdent aucun accès d’écriture au canon. Validateur déterministe rapporte séparément conformité OKF et règles internes. Publisher est le seul composant autorisé à créer un commit, après approbation/politique. Par défaut, toutes les modifications sémantiques requièrent revue humaine; seules les catégories explicitement approuvées par règle versionnée pourront être auto-publiées.

## Conséquences

Ajoute une étape de revue et un modèle proposition/diff/décision, mais assure audit et rollback. Une validation conforme n’équivaut pas à une approbation. La politique d’auto-publication reste à décider avec preuves et risques documentés.
