# ADR-0001 — OKF comme format canonique des bundles publiés

- **Statut** : Proposé
- **Date** : 2026-12-10

## Contexte

Knowledge a besoin d’artefacts lisibles, versionnables, portables, modifiables par humains/agents et reconstructibles sans service propriétaire. La spécification officielle maintenue OKF v0.3 décrit des bundles Markdown avec YAML frontmatter.

## Décision

Adopter OKF v0.3 pour représenter les connaissances publiées dans `bundles/`. Implémenter un lecteur tolérant aux types inconnus et extensions, préserver les champs inconnus, distinguer erreurs de conformité standard et avertissements/contraintes internes. Utiliser le chemin de concept sans `.md` comme Concept ID d’échange. Toute taxonomie, relation typée, ACL, approbation ou métadonnée opérationnelle ajoutée est une extension/convention Knowledge documentée séparément.

Les bundles publiés résident dans Git. Les propositions restent dans le stockage opérationnel ou une branche/espace isolé avant approbation; elles ne sont pas présentées comme connaissances publiées.

## Conséquences

- **Positives** : lecture humaine, diff Git, interopérabilité, provenance et données dérivées reconstructibles.
- **Négatives** : Markdown/YAML n’est pas un schéma métier strict; il faut des profils de qualité internes et une validation explicite. Chemins comme IDs demandent stratégie de renommage.
- **Garde-fou** : ne jamais déclarer un champ de produit « obligatoire OKF » sauf exigence explicite de la version normative.

## Référence normative

[Spécification officielle OKF `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md), v0.3; dépôt précédent `GoogleCloudPlatform/knowledge-catalog` signalé déprécié.
