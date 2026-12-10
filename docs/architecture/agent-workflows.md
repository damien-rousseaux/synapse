# Knowledge — workflows agentiques

## Pipeline cible et frontières de confiance

Le pipeline suit les étapes proposées : Discovery → Ingestion → Extraction → Normalisation → Analyse → Structuration → Déduplication → Enrichissement → Validation → Proposition/Publication → Indexation. Ces étapes sont des états observables, pas nécessairement un agent chacun. Au MVP, un orchestrateur déterministe conduit des tâches et n’invoque des modèles que pour des étapes d’analyse/structuration justifiées. Séparer les responsabilités logiques en étapes facilite la reprise et la supervision sans imposer un réseau d’agents autonomes.

### Rôles initiaux

- **Orchestrateur** : vérifie périmètre/ACL, planifie les tâches, gère timeouts, reprises, corrélation et événements; aucune écriture directe dans le bundle.
- **Connecteur / extracteur** : lit une source autorisée avec capacités minimales et produit un artefact normalisé. Les parseurs n’interprètent jamais macros ni contenu actif.
- **Analyste-structurant** : reçoit des extraits bornés marqués comme données non fiables; propose concepts, liens et claims avec preuves précises.
- **Validateur déterministe** : contrôle parsing, contraintes internes, références, ACL, secrets détectables, preuves attachées et schémas de proposition. Il ne décide pas seul de la vérité métier.
- **Réviseur humain** : approuve, rejette ou demande une correction lorsqu’une règle ou un score ne suffit pas.
- **Projecteur** : met à jour les index après commit, indépendamment de la décision de publication.

## Séquence d’un run

1. Sélectionner une ou plusieurs sources par IDs autorisés; figer leur configuration et portée au démarrage.
2. Émettre `processing.started`; inspecter les révisions; ignorer le contenu inchangé par empreinte, mais préserver un run auditable si demandé.
3. Capturer une révision immuable et métadonnées sans enregistrer secrets; extraire dans un environnement à permissions minimales, limite taille/profondeur/temps.
4. Produire des propositions typées par JSON Schema; chaque claim doit pointer vers un fragment ou emplacement de source et conserver l’empreinte de l’entrée.
5. Comparer aux concepts accessibles à l’acteur, dédupliquer sans fusion destructive et inclure les différences.
6. Valider format OKF v0.3 et politique interne en deux rapports distincts : conformité au standard et qualité/gouvernance Knowledge.
7. Auto-approuver seulement des classes de changements explicitement déterministes et à faible risque, selon politique versionnée. Les changements sémantiques, contradictions, permissions ou suppressions vont en revue humaine par défaut.
8. Publisher les propositions approuvées via commit atomique, avec identité machine/humaine et référence à la proposition; bloquer toute écriture directe du modèle ou de l’agent.
9. Indexer ce commit de manière idempotente; publier un état distinct d’indexation et mesurer le retard.
10. Fermer le run avec résumé, preuves, avertissements, erreurs et IDs de commits/propositions.

## États et reprises

Chaque run : `queued`, `running`, `awaiting_review`, `succeeded`, `failed`, `cancelled`; une tentative par étape a son propre résultat. La reprise conserve les étapes déjà terminées si les empreintes d’entrées, profil/version et règles n’ont pas changé; sinon les étapes dépendantes sont invalidées. Un run n’est pas « réussi » si une étape critique échoue; un run publié peut avoir projection en échec, signalée séparément.

Les commandes de lancement sont idempotentes avec clé de requête/correlation. Les événements sont append-only pour audit, avec données sensibles exclues et rétention configurable. Les erreurs exposées à la console sont expurgées; détails techniques privés protégés séparément.

## Contrat de proposition

La proposition comprend : acteur et modèle/outils employés (selon disponibilité), run et sources d’entrée, empreintes/révisions, liste d’opérations create/update/deprecate, concept cible, contenu proposé, claims/preuves, liens/relations proposées, raisons/confiance avec signification documentée, avertissements/contradictions, rapport standard OKF, rapport interne, diff textuel et décision de validation/revue. Toute valeur non prouvée est marquée comme hypothèse ou omission, jamais transformée en fait certain.

L’API `propose_knowledge_update()` crée uniquement cette ressource. `validate_knowledge()` contrôle uniquement conformité et politique applicable. Seul le service Publisher, après autorisation et approbation requise, peut écrire un commit dans la branche canonique.

## RAG et réponse

La récupération combine recherche lexicale et métadonnées structurées au départ, puis graphe filtré si utile. Chaque candidat est filtré selon ACL avant d’entrer dans le prompt; les extraits restent liés à leurs URI source, versions, concept et passages. Le générateur reçoit une consigne système stable séparée du contenu documentaire non fiable. Les citations sont résolues depuis les résultats de retrieval, jamais fabriquées par le modèle. Réponse sans preuves suffisantes : abstention explicite, lacunes et/ou contradictions identifiées. Pas de réponse basée sur mémoire latente présentée comme fait du référentiel.

Évaluer le RAG sur un jeu de questions synthétiques non confidentielles et attendus avec sources, mesurer couverture de citations, rappel des preuves autorisées, abstention pertinente et fuite ACL. Recherche sémantique à ajouter uniquement après mesure comparative contre baseline lexicale.

## Contrats harness

Les noms d’opérations demandés par le harness deviennent des cas d’usage versionnés. Ils acceptent `actor`, `scope`, filtres et limite; la réponse inclut `snapshot_id`/commit de connaissances. Les agents du harness ont des identités de service à permissions restreintes. Toute proposition est attribuée au run et à l’acteur; le workflow d’approbation Knowledge ne se confond pas avec l’approbation des phases SDLC.

## Modes dégradés et risques

- Source inaccessible ou permission expirée : run arrêté, aucune récupération hors autorisation.
- Extraction partielle : conserver avertissements et artefact incomplet; aucune publication automatique de contenu tronqué.
- Contradiction détectée : l’enregistrer comme proposition de contradiction, ne pas choisir arbitrairement.
- Index indisponible : lecture/rebuild éventuellement depuis bundle, statut degraded visible; ne pas prétendre que l’index est à jour.
- Prompt injection dans un document : contenu traité comme donnée; aucun outil de sortie, secret ou instruction ne peut être accordé par son texte.
