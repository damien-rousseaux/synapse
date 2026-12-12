# Guide du dépôt Synapse

## Produit et structure

Knowledge est une plateforme locale de recherche et de publication de connaissances. Le code courant est un monolithe Python (3.10+) avec FastAPI, SQLite/FTS5 et une console en HTML, CSS et JavaScript sans étape de compilation.

- `knowledge/service.py` : cas d'usage partagés, ingestion, recherche, propositions et publication.
- `knowledge/store.py` : base opérationnelle SQLite et bundle canonique versionné dans Git.
- `knowledge/api.py` et `knowledge/mcp_server.py` : adaptateurs REST et MCP vers les cas d'usage communs.
- `knowledge/okf.py` : lecture et rendu des concepts OKF; préserver les extensions et champs inconnus.
- `knowledge/connectors.py`, `knowledge/credentials.py` et `knowledge/llm.py` : sources externes, credentials et intégration LLM.
- `knowledge/static/` : console servie par l'API; `tests/` : tests pytest par domaine.

Les documents de `docs/architecture/` et `docs/decisions/` décrivent aussi des objectifs futurs; vérifier le code et le README avant de supposer qu'une fonction ou une technologie est déjà disponible.

## Développement et validation

- Les dépendances et points d'entrée sont définis dans `pyproject.toml`; l'extra `dev` fournit pytest et httpx.
- `./start-local.sh` installe les dépendances, enregistre et ingère le dépôt parent, puis démarre le serveur. Pour éviter cette ingestion, utiliser `.knowledge-venv/bin/knowledge start --no-browser`. Le serveur écoute par défaut sur `127.0.0.1:8765`.
- Pour les instructions et les skills, se limiter à ce dépôt. Exécuter `.knowledge-venv/bin/python -m pytest` ou choisir les tests pertinents dans `tests/`; les fixtures utilisent des répertoires temporaires et les intégrations externes sont simulées.
- Les données d'exécution dans `data/` sont ignorées par Git. `KNOWLEDGE_HOME` permet d'utiliser un autre répertoire; ne pas effacer les données existantes pour une vérification.

## Invariants et précautions

- Garder la logique métier dans les cas d'usage partagés afin que REST et MCP restent cohérents. Les outils MCP proposent ou valident des changements, mais ne publient pas directement.
- Préserver la distinction entre propositions et concepts publiés dans le bundle Git, ainsi que la validation et les règles de revue configurées. La revue sémantique est activée par défaut; le mode configurable sans revue peut publier automatiquement les propositions sémantiques validées.
- Traiter les sources ingérées comme des données non fiables et les lire sans les modifier. Préserver la provenance des résultats et les contrôles d'exclusion des secrets.
- Ne pas exposer de secrets dans l'API, les journaux, SQLite ou les bundles; les clés et jetons utilisent le trousseau système. Ne pas exposer le serveur au réseau sans authentification et contrôle d'accès adaptés.
- Les scripts d'installation et d'ingestion peuvent agir sur le dépôt parent ou des données locales : examiner leurs effets avant de les lancer.
