# Corpus de référence hors ligne

Ce jeu synthétique et non confidentiel contient trois documents, cinq requêtes avec des sources pertinentes annotées, une requête sans réponse, deux citations exactes et deux citations invalides. Une requête ambiguë contient un terme présent dans un document annoté non pertinent. `test_quality_corpus.py` ingère le corpus et vérifie :

- le rappel micro à trois résultats (documents pertinents retrouvés / documents pertinents attendus), objectif 100 % ;
- la précision micro à trois résultats (documents pertinents retrouvés / résultats renvoyés pour les requêtes avec réponse), objectif au moins 80 % ;
- l'abstention pour la requête sans réponse, vérifiée sur la recherche et le chat, objectif 100 % ;
- la précision et le rappel d'acceptation des citations du parseur d'extraction à partir de sorties synthétiques, objectifs 100 % chacun.

Les échecs indiquent la requête ou la citation concernée et les seuils sont des garde-fous sur ce jeu, pas des garanties générales. Les requêtes sans réponse sont comptées dans l'abstention, pas dans la précision des requêtes avec réponse.

Cette base de non-régression est volontairement petite : elle ne mesure ni la pertinence générale, ni les réponses générées, ni la qualité sémantique ou l'exhaustivité d'une extraction LLM. Une citation présente dans un document ne prouve pas qu'une affirmation qui l'utilise est vraie. Pour évaluer un modèle, compléter ce jeu avec des attentes annotées, des contradictions et des questions sans réponse, puis mesurer séparément rappel, précision, citations et abstention sans y inclure de données sensibles.
