# Knowledge — modèle de données et OKF

## Vérification du standard

Référence normative au moment de cette conception : [Open Knowledge Format, `SPEC.md`, version 0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md), dépôt officiel maintenu `open-knowledge-format/open-knowledge-format` (consulté le 10 décembre 2026). Le dépôt Google Cloud antérieur est marqué déprécié; ne pas s’appuyer sur sa copie v0.2 comme source de vérité.

OKF définit un bundle comme une arborescence de fichiers Markdown UTF-8 avec frontmatter YAML 1.2 et corps Markdown. Un concept est un fichier `.md` non réservé avec un `type` non vide; **`type` est le seul champ de frontmatter toujours requis**. Les types ne sont pas centralisés et les consommateurs doivent tolérer les types inconnus. Les champs additionnels sont extensibles et doivent être préservés par les consommateurs. `index.md` et `log.md` sont réservés; les liens Markdown entre concepts sont dirigés et non typés, le texte environnant exprime la relation. La hiérarchie des répertoires ne donne qu’une relation parent/enfant implicite.

OKF v0.3 fournit des conventions standard optionnelles pour les sources/provenance, génération, vérification/confiance, statut de cycle de vie et fraîcheur, et computation attestée. Les champs précis, leurs formes, dates d’effet et règles de résolution doivent être implémentés à partir du texte normatif, pas de ce résumé. Les chemins commençant par `/` se résolvent depuis la racine du bundle; le consommateur ne suit pas les liens symboliques sortant de la racine. Les fichiers cachés ne font pas partie du bundle.

OKF **ne** prescrit ni base de données, API, moteur RAG, taxonomie métier, ACL, identifiant opérationnel universel, modèle d’approbation, historique de traitement, type de relation, schéma JSON des concepts ou politique de suppression. Ces éléments ci-dessous sont des conventions internes Knowledge ou des projections.

## Modèle canonique publié

Chaque concept publié est un document OKF Markdown. Son ID d’échange côté Knowledge est le chemin relatif du concept sans `.md`, conformément à la notion OKF de Concept ID; un identifiant interne UUID peut exister pour référencer les enregistrements opérationnels et ne doit pas remplacer ce chemin dans le bundle. Le chemin peut évoluer avec migration explicite et alias de compatibilité.

### Conventions Knowledge (extensions, non exigences OKF)

- Taxonomie indicative contrôlée par version : `Domain`, `Application`, `Component`, `Business Entity`, `Business Rule`, `Decision`, `Requirement`, `Process`, `Source Reference`, `Concept`. Le consommateur reste tolérant à tout autre `type`.
- Noms d’extension sous espace réservé, par exemple `x-knowledge-*`; toutes extensions inconnues sont conservées au round-trip.
- Relations typées (ex. `depends_on`, `implements`, `documents`, `supersedes`, `contradicts`, `consequence_of`) stockées dans une convention Knowledge explicite et extraites du contenu/liens; elles ne sont pas présentées comme sémantique OKF. Les liens Markdown restent valides et interopérables.
- Métadonnées internes de publication, statut d’approbation et corrélation des runs restent d’abord dans PostgreSQL/événements; ne les ajouter au frontmatter que si l’interopérabilité apporte une valeur documentée.
- Le format des sources et leur citation suit OKF v0.3; l’ID stable de source et l’URI d’origine sont enrichis par un registre interne lorsque nécessaire.

Le document conserve au minimum le texte et les métadonnées que le producteur a effectivement fournis. Les champs « titre », « version », « créé le », « propriétaire » et « statut » de la demande initiale ne sont pas tous obligatoires dans OKF; Knowledge peut les adopter comme règles de qualité/profil interne optionnelles, jamais comme contraintes de conformité universelle.

## Modèle opérationnel (PostgreSQL)

- **Source** : `source_id`, type/connecteur, URI ou référence, projet/domaine, propriétaire, politique ACL, fréquence, configuration sans secret, état, dernière révision/hash, timestamps.
- **IngestionRun** : `ingestion_id`, `source_id`, déclencheur, acteur, révision/hash observé, début/fin, résultat, avertissements, correlation ID.
- **ProcessingRun / StageRun** : IDs, profil et version, source runs, étape, tentatives, agent/version, états, durée, artefact d’entrée/sortie, erreur expurgée.
- **Proposal** : `proposal_id`, concepts créés/modifiés/supprimés proposés, preuves, source/run/agent, diff, résultat validation, état de revue, décision/acteur/raison, commit éventuel.
- **Publication** : commit Git, branche/référence, proposition(s), empreinte de bundle, version du projecteur et date.
- **ProjectionState** : commit source, statut FTS/graphe/vecteurs (si activés), version projecteur, dernier succès/erreur. N’affecte pas l’état canonique Git.
- **Conversation** : propriétaire, ACL/scope, timestamps et messages avec références/version des preuves; politique de rétention configurable.
- **Event / Outbox** : événements corrélés et état de livraison, payload minimal et expurgé.

Les schémas de tables, index et contraintes détaillés seront conçus pendant l’implémentation du socle, à partir de migrations testées; cette vue n’est pas encore un contrat physique.

## Identifiants de traçabilité

À travers la chaîne : `source_id` → `ingestion_id` → `processing_run_id` / `stage_run_id` → `proposal_id` → commit Git → `bundle_commit` / `concept_id`, plus `correlation_id`. Chaque citation de réponse précise `concept_id`, commit/version projetée, source(s) admissibles et, si le profil le permet, emplacement de preuve. Toute connaissance publiée doit permettre de remonter vers une ou plusieurs sources et le run ou l’auteur responsable; pour une connaissance manuelle, l’acteur humain est la provenance.

Les commits Git sont les versions immuables des bundles; PostgreSQL conserve les références consultables. Les index sont réhydratables depuis un commit. La suppression d’une source doit suivre une politique de rétention explicite : retirer les connaissances dérivées par proposition revue, ou les conserver avec provenance/suppression logique selon obligation; les copies d’artefacts et logs sont purgées séparément.

## ACL et dérivation

Une connaissance dérivée est accessible seulement si toutes ses preuves nécessaires sont consultables par le demandeur (règle sûre par défaut). Plusieurs sources peuvent avoir des politiques différentes; la politique interne doit définir le comportement pour les connaissances multi-sources, sans supposer que la recherche post-filtre suffit. Les index, snippets, graphe, réponses et caches appliquent le même périmètre. Le MVP peut commencer avec des espaces/projets et listes de contrôle explicites; le modèle multi-tenant fin est à valider avant tout usage partagé.

## Reconstruction des projections

Un constructeur déterministe lit un commit OKF, tolère fichiers non-concepts, champs inconnus et types inconnus, résout uniquement liens valides sous la racine, puis reconstruit FTS et graphe. Un échec de projection est visible et réessayable; le bundle publié reste la vérité canonique. Les embeddings éventuels incluront l’empreinte des textes, modèle et paramètres afin de permettre reconstruction/remplacement.
