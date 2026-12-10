# Knowledge local

Knowledge est une plateforme locale de consultation et d’apprentissage des connaissances du harness parent. Les sources restent en lecture seule; seules les propositions approuvées sont ajoutées aux bundles OKF versionnés dans Git.

## Démarrage

Depuis ce répertoire :

```sh
./start-local.sh
```

Le script crée un environnement virtuel local, installe les dépendances et lance l’ingestion initiale du dépôt parent `../`. La console s’ouvre sur <http://127.0.0.1:8765>. Les données opérationnelles et bundles sont stockés dans `data/` (ignoré par Git). Arrêter le serveur avec `Ctrl+C`. Pour les prochains lancements, démarrer sans re-ingestion :

```sh
.knowledge-venv/bin/knowledge start
```

Pour re-ingérer le dépôt parent plus tard :

```sh
.knowledge-venv/bin/knowledge start --source .. --ingest
```

L’ingestion lit les fichiers texte connus en lecture seule, ignore `.git`, les dossiers cachés sauf `.agents`, dépendances, clones et workspaces locaux (`repositories/`, `workspaces/`), fichiers sensibles détectés et fichiers dépassant 300 Ko. Les résultats sont consultables dès l’indexation dans l’Explorer et via les outils agent. L’ingestion ne modifie jamais le dépôt source.

## Fonctionnalités effectives

- Sources locales et historique d’ingestion (démarrage manuel ou par l’interface).
- Recherche plein texte SQLite FTS avec chemin, extrait et identité de source.
- Lecture de concepts OKF v0.3 depuis un bundle Git local; index FTS des sources conservé dans SQLite.
- Proposition d’un aperçu d’inventaire après ingestion; propositions d’agent via API/MCP.
- Validation séparée d’OKF `type`, revue humaine et commit Git local pour publier ou mettre à jour un concept.
- Console : Dashboard, Sources, Agent Studio, Explorer, Chat sourcé, Knowledge Map, Review & Governance, Monitoring et Modèles & clés.
- API REST documentée automatiquement à <http://127.0.0.1:8765/docs>.
- Configuration LLM locale : OpenAI API avec `gpt-6-luna` par défaut; clé conservée dans GNOME Keyring.

Sans clé OpenAI, le chat reste en mode retrieval-only et renvoie des passages et citations. Après configuration, il transmet à OpenAI la question et les extraits pertinents pour générer une réponse sourcée; les appels Responses utilisent `store=false`. Les clés ne sont jamais retournées par l’API ni stockées dans SQLite, et aucun fichier de secours en clair n’est utilisé. La structuration sémantique agentique, PDF/DOCX, planification, ACL multi-utilisateur, SSO et déploiement ne sont pas encore implémentés. L’interface affiche ces limites.

### Configurer le chat OpenAI

Dans **Modèles & clés**, le modèle `gpt-6-luna` est présélectionné. Saisissez votre clé API OpenAI dans le champ masqué, enregistrez-la dans GNOME Keyring, puis utilisez **Tester clé et accès au modèle**. Vous pouvez choisir un autre identifiant de modèle OpenAI ou supprimer la clé depuis cette page. Une clé active autorise l’envoi des passages retrouvés à l’API OpenAI; gardez le mode sans clé si les contenus indexés ne doivent pas quitter cette machine.

## Utiliser les outils depuis les agents Warp du harness

Après le premier démarrage, enregistrer le MCP project-scoped dans le harness parent :

```sh
python3 scripts/install-harness-mcp.py
```

Le script ajoute uniquement `knowledge-local` dans `../.warp/.mcp.json`, préserve les autres serveurs et ne remplace pas une entrée existante. Warp exige une approbation explicite pour lancer un MCP project-scoped. Cette configuration n’est ni globale ni utilisée par les agents cloud.

Outils disponibles :

- `search_knowledge(query, limit)` et `get_context(task, limit)` : extraits sourcés de l’index local.
- `get_knowledge(id)` et `get_related_knowledge(id, depth)` : bundle publié et liens.
- `propose_knowledge_update(title, body, type, metadata, concept_path, operation)` : proposition seulement.
- `validate_knowledge(proposal_id)` et `analyze_knowledge_impact(change)` : contrôles et recherche d’impact lexical.

Les outils ne peuvent pas approuver ni publier. La validation et publication s’effectuent dans **Review & Governance**.

## Stockage et configuration

`KNOWLEDGE_HOME` peut remplacer `./data`. Il contient `knowledge.sqlite3` et le dépôt Git `bundles/`. Le bundle se versionne localement; la base SQLite et index dérivés peuvent être supprimés/reconstruits en relançant une ingestion (les décisions/propositions opérationnelles supprimées ne sont toutefois pas récupérables sans sauvegarde).

L’API écoute uniquement `127.0.0.1` par défaut. Ne pas l’exposer à un réseau sans ajouter authentification et contrôles d’accès adaptés. Les fichiers de sources sont sensibles même lorsqu’ils ne sont que des extraits.

## Développement

```sh
.knowledge-venv/bin/python -m pytest
.knowledge-venv/bin/python -m compileall -q knowledge
```

Les tests unitaires utilisent des sources temporaires et n’ingèrent pas le harness réel.
