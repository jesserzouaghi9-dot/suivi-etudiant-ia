# Cours d'Intelligence Artificielle — Chapitre 1 : Introduction à l'apprentissage automatique

## 1. Qu'est-ce que l'intelligence artificielle ?

L'intelligence artificielle (IA) est le domaine de l'informatique qui cherche à faire réaliser par une machine des tâches qui demandent habituellement de l'intelligence humaine : reconnaître une image, comprendre un texte, prendre une décision ou planifier une action. On distingue l'IA symbolique, fondée sur des règles écrites par des experts, et l'IA statistique, qui apprend à partir de données. Un système expert qui applique des règles « si… alors… » relève de l'IA symbolique. Un modèle qui apprend seul à reconnaître des chiffres manuscrits relève de l'apprentissage automatique.

## 2. L'apprentissage automatique

L'apprentissage automatique (machine learning) consiste à construire un modèle à partir d'exemples plutôt qu'à programmer explicitement chaque règle. Le modèle possède des paramètres, par exemple des poids, qui sont ajustés pendant une phase d'entraînement. Une fois entraîné, le modèle est utilisé pour faire des prédictions sur de nouvelles données : c'est la phase d'inférence.

Il existe trois grandes familles d'apprentissage. En apprentissage supervisé, chaque exemple est accompagné de la bonne réponse, appelée étiquette ; le modèle apprend à prédire cette étiquette. En apprentissage non supervisé, les données n'ont pas d'étiquette et le modèle cherche des structures, comme des groupes d'individus semblables (clustering). En apprentissage par renforcement, un agent apprend par essais et erreurs en recevant des récompenses.

## 3. Classification et régression

Un problème de classification consiste à prédire une catégorie : spam ou non spam, admis ou redoublant. Un problème de régression consiste à prédire une valeur numérique : un prix, une température, une note. La régression logistique, malgré son nom, est un modèle de classification : elle calcule une probabilité comprise entre 0 et 1 grâce à la fonction sigmoïde, puis compare cette probabilité à un seuil, souvent 0,5.

## 4. Les données et les variables

La qualité d'un modèle dépend d'abord de la qualité des données. Chaque exemple est décrit par des variables (features), comme la note d'un module ou le nombre d'heures d'absence. Il est conseillé de normaliser les variables, c'est-à-dire de les ramener à une échelle comparable, en soustrayant la moyenne et en divisant par l'écart-type. Les données doivent être nettoyées : valeurs manquantes, doublons et erreurs de saisie faussent l'apprentissage.

## 5. Entraînement et descente de gradient

Pendant l'entraînement, on mesure l'erreur du modèle avec une fonction de perte, par exemple l'entropie croisée (log-loss) pour la classification. La descente de gradient modifie les poids petit à petit dans la direction qui fait diminuer la perte. Le pas d'apprentissage contrôle la taille de chaque modification : trop grand, l'entraînement diverge ; trop petit, il est très lent.

## 6. Évaluer un modèle

On sépare toujours les données en un jeu d'entraînement et un jeu de test, par exemple 80 % et 20 %. Le modèle est évalué uniquement sur le jeu de test, qu'il n'a jamais vu. L'exactitude (accuracy) est la proportion de bonnes prédictions. La précision indique, parmi les cas prédits positifs, la part de vrais positifs. Le rappel indique, parmi les vrais positifs, la part que le modèle a retrouvée. La matrice de confusion résume les vrais positifs, faux positifs, faux négatifs et vrais négatifs. L'AUC mesure la capacité du modèle à classer un cas positif au-dessus d'un cas négatif.

## 7. Surapprentissage

Le surapprentissage (overfitting) se produit lorsque le modèle apprend par cœur les exemples d'entraînement, y compris leur bruit, et généralise mal à de nouvelles données. On le détecte quand l'erreur est faible sur l'entraînement mais élevée sur le test. Pour le limiter, on utilise plus de données, un modèle plus simple ou une régularisation, comme la pénalité L2 qui empêche les poids de devenir trop grands.

## 8. Les grands modèles de langage et le RAG

Les grands modèles de langage (LLM) sont des réseaux de neurones entraînés sur d'énormes quantités de texte ; ils savent résumer, traduire et répondre à des questions. Leur limite est qu'ils ne connaissent pas les documents privés d'un établissement et qu'ils peuvent inventer des réponses, ce qu'on appelle des hallucinations. La génération augmentée par récupération (RAG, Retrieval-Augmented Generation) corrige ce problème : on découpe d'abord le document en passages, on recherche les passages les plus proches de la question, puis on les fournit au modèle de langage, qui rédige une réponse appuyée sur ces sources.

## 9. Éthique et responsabilité

Un modèle d'IA peut reproduire les biais présents dans ses données d'entraînement. Il faut donc vérifier ses résultats, expliquer ses décisions et protéger les données personnelles, conformément à la loi 09-08 au Maroc ou au RGPD en Europe. Une prédiction n'est qu'une aide à la décision : la décision finale concernant un étudiant revient toujours à un humain, par exemple au conseil de classe.
