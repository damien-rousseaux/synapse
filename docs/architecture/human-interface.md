# Knowledge Console — conception de l’interface humaine

## Principes UX

Console desktop-first pour développeurs, architectes, analystes et responsables projet; responsive pour consultation, mais les vues de graphe et supervision privilégient l’espace large. La provenance, les statuts et les erreurs sont visibles au même niveau que le contenu. Les états canoniques (publication Git) et techniques (index, worker, connecteur) ne sont jamais fusionnés en un indicateur ambigu.

Navigation persistante : Dashboard, Sources, Agent Studio, Knowledge Explorer, Knowledge Chat, Knowledge Map, Review & Governance, Monitoring. Les pages utilisent recherche globale et filtres communs par projet/domaine/type/source. L’interface n’écrit que via l’API métier.

## Sections et parcours

- **Dashboard** : compteurs de sources/concepts/runs/propositions, fraîcheur par source, propositions à arbitrer, erreurs récentes, santé des projections, activités. Chaque KPI mène à la liste filtrée correspondante.
- **Sources** : tableau avec type, propriétaire, projet, accès, fréquence, révision/empreinte, dernière ingestion et état. Détail avec configuration expurgée, historiques, changements et concepts produits; actions d’ajout/modification/désactivation, synchronisation manuelle.
- **Agent Studio** : assistant de lancement par sélection explicite, profil, limites et aperçu des permissions. Vue run/timeline avec étapes, durée, événements, agent, sorties, logs expurgés, erreurs, comparaison des propositions et relance contrôlée.
- **Knowledge Explorer** : recherche, filtres, détails de concept avec version, provenance, statut de confiance/lifecycle selon OKF, relations et historique Git; lien vers les documents source si autorisé.
- **Knowledge Chat** : conversations persistées sous ACL du demandeur; réponses avec références cliquables, éléments utilisés, date/snapshot, niveau de couverture, contradictions et limites. Distinguer « pas trouvé » de « accès refusé » sans révéler l’existence d’informations non autorisées.
- **Knowledge Map** : modes graphe et arbre partageant la sélection de concept et les filtres. Graphe à chargement progressif, profondeur limitée, regroupement, recherche, vues filtrées et panneau latéral de détails. Arbre comme projection, avec favoris/racines configurables plutôt que hiérarchie canonique.
- **Review & Governance** : file de propositions avec auteur/agent, sources, justification, contrôles, diff et conflits. Actions distinctes accepter, rejeter, demander correction; confirmation pour publications et suppressions. Décision auditée avec identité, date et raison.
- **Monitoring** : runs et événements filtrables, latence par étape, retards de synchronisation, files, erreurs, fraîcheur des index et écart entre commit canonique et projection.

## États et accessibilité

Pour chaque page : chargement, vide, partiel, erreur récupérable, refus d’accès et données périmées explicitement traités. Indicateurs de statut accompagnés d’un libellé, pas uniquement d’une couleur. Contrôles clavier, focus visible, contraste et alternatives textuelles au graphe; proposer une table/liste équivalente aux informations essentielles du canvas.

Les événements de progression arrivent via SSE avec reconnexion et curseur; l’interface garde un état de lecture cohérent même si la connexion temps réel est interrompue et peut recharger l’état depuis API.

## MVP de l’interface

1. Dashboard minimal (sources, runs, propositions à traiter, dernier état d’index).
2. Liste/détail sources avec ajout de sources locales Markdown/répertoire et déclenchement manuel.
3. Agent Studio sous forme de lancement d’ingestion et détail de run.
4. Review avec diff, validation, approbation/rejet.
5. Explorer avec recherche lexicale et fiche connaissance sourcée.

Chat et cartographie interactive sont livrés ensuite, lorsque retrieval, ACL, relations et versions sont vérifiés. Une première liste/arborescence simple peut précéder le graphe sans prétendre à une cartographie complète.

## Éléments à valider visuellement

Avant développement du frontend, confirmer conventions UI existantes réutilisables du harness uniquement si l’intégration front est prévue; aucun code de `tasky-driver` n’est copié par défaut. Valider avec utilisateurs les libellés d’état de source, sévérité d’une proposition, structure des filtres et distinction des statuts Git/Index.
