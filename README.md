# VeloScope

**Prévision des pénuries de Vélib’ et simulation de transferts dans le Grand Paris.**

[![Tests et publication](https://github.com/Marzak-Amine-user/VeloScope/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Marzak-Amine-user/VeloScope/actions/workflows/tests.yml)
[**Explorer la carte**](https://marzak-amine-user.github.io/VeloScope/) · [Simuler les transferts](https://marzak-amine-user.github.io/VeloScope/#transferts) · [Comparer les modèles](https://marzak-amine-user.github.io/VeloScope/#modele) · [Historique](https://marzak-amine-user.github.io/VeloScope/#historique)

À 19 h, il reste deux vélos à la [station Karl Marx à Villejuif](https://marzak-amine-user.github.io/VeloScope/#reseau/48010). Quelle est la probabilité d’en trouver au plus un dans une heure ? Sur le relevé du 25 décembre 2026, l’arbre de décision l’estime à **27 %** et le gradient boosting à **21 %**. La fiche de la station montre comment ces deux estimations évoluent quand on fait varier le stock.

La démo publique fonctionne hors ligne avec une archive fixe de **1 526 stations**. La collecte de nouvelles données est disponible en local. [Télécharger le HTML autonome](https://github.com/Marzak-Amine-user/VeloScope/raw/refs/heads/main/VeloScope.html) · [Installation](docs/guide.md) · [API et méthode](docs/methods.md) · [Sources](SOURCES.md)

![Couverture du plan selon le rayon et erreurs du boosting selon le seuil](docs/results.svg)

## Quel est l’intérêt d’une affectation globale ?

Une station vide peut avoir deux donneuses à proximité, tandis que sa voisine ne peut compter que sur l’une d’elles. Servir la première avec la donneuse la plus proche peut donc priver la seconde de tout transfert.

Sur l’instantané du 25 décembre à 19 h 14, 107 stations ont au plus un vélo et au moins trois places libres. Chaque donneuse peut fournir trois vélos une seule fois. Le solveur maximise le nombre de stations desservies puis minimise la distance cumulée à vol d’oiseau.

| Rayon | Donneuse la plus proche disponible | Affectation globale | Vélos déplacés en simulation |
|---:|---:|---:|---:|
| 500 m | 24 | 25 | 75 |
| 1 km | 56 | 59 | 177 |
| **1,5 km** | **74** | **82** | **246** |
| 2 km | 90 | 97 | 291 |
| 3 km | 104 | 107 | 321 |

Avec un plafond de 25 trajets et un rayon de 1,5 km, le solveur retient 25 destinations pour **9,37 km** au total. Sans plafond, il en dessert 82 pour **67,85 km**. Sur les 25 stations restantes, 8 n’ont aucune donneuse à portée et 17 sont en concurrence pour les mêmes ressources. La démo permet de comparer 40 plans préoptimisés.

**Faut-il parcourir 6,75 km de plus pour aider 18 stations vides supplémentaires ?** À 1,5 km et 25 trajets, le plan le plus court dessert 7 stations vides et 18 stations avec un vélo. Avec la priorité aux stations vides, les 25 destinations sont à sec, pour 16,12 km au total. Les deux plans déplacent 75 vélos. Le sélecteur d’objectif met à jour la carte, le bilan et le CSV.

Les trajets ne tiennent pas compte de la circulation, des véhicules disponibles ni des temps de chargement. [Voir la carte des transferts](docs/plan.png).

## Que vaut la prévision à une heure ?

L’archive contient 24,2 millions de lignes, dont de nombreuses copies du même relevé. Après déduplication et sélection des paires espacées de 55 à 65 minutes, il reste **158 332 exemples**. L’entraînement couvre le 14 au 20 décembre, la validation les 21 et 22, et le test les 23 et 24.

| Méthode | Brier ↓ | Précision moyenne (AP) ↑ | Précision à 50 % | Rappel à 50 % |
|---|---:|---:|---:|---:|
| Reconduire l’état actuel | 0,03840 | 0,541 | 72,5 % | 71,9 % |
| Fréquence historique par stock | 0,02999 | 0,684 | 72,5 % | 71,9 % |
| Arbre de décision | 0,02850 | 0,766 | 75,4 % | 64,0 % |
| Gradient boosting | **0,02837** | **0,780** | 75,6 % | 64,6 % |

Le boosting obtient la meilleure précision moyenne sur les 29 091 observations de test. Son gain de Brier face à l’arbre est faible. L’intervalle à 95 % de la différence contient zéro, de −0,000325 à +0,000070, sur 2 000 rééchantillonnages par station. On conserve donc l’arbre pour les transferts.

L’arbre permet de comprendre le compromis entre les deux types d’erreur. Au seuil de 50 %, il laisse toutefois passer 727 pénuries sur 2 018. Abaisser le seuil à 30 % en détecte 363 de plus, au prix de 541 fausses alertes supplémentaires. Ces résultats portent sur deux jours proches de Noël. Une validation sur plusieurs saisons reste nécessaire.

## Exécuter le projet

La [démo autonome](VeloScope.html) se télécharge et s’ouvre hors ligne. Elle utilise un instantané fixe. Pour explorer l’API FastAPI et activer la collecte locale, depuis la racine du dépôt avec Python 3.12 et un environnement virtuel actif, exécuter

```bash
python -m pip install -r requirements-dev.txt
python -m uvicorn app.api:app --port 8000
```

Ouvrir [la carte locale](http://127.0.0.1:8000) ou [la documentation de l’API](http://127.0.0.1:8000/docs). Dans un autre terminal avec le même environnement, lancer `python -m app.store` puis sélectionner « Collecte locale ».

Pour recalculer les résultats à partir du panel Parquet fourni et vérifier les scénarios

```bash
python -m app.train
python -m app.build
python -m unittest -v
```

La chaîne de validation reconstruit les modèles, le graphique et la démo, compare les fichiers générés, exécute les tests Python et construit l’image Docker. Chrome vérifie aussi les parcours sur ordinateur et mobile, notamment l’équivalence des prédictions Python et JavaScript sur toutes les stations exploitables. La publication sur GitHub Pages dépend de ces contrôles.

Le [test d’affectation](tests/test_assignment.py) confronte le solveur SciPy à une recherche exhaustive sur 100 petits problèmes. [400 comparaisons supplémentaires](tests/test_analytics.py) couvrent les plafonds de trajets. Le mode prioritaire est comparé à 500 autres problèmes résolus par énumération. La [suite de régression](tests/test_pipeline.py) contrôle notamment les doublons SQL, les stations indisponibles et la fidélité du modèle exporté.

---

Mohammed Amine Marzak · EFREI Paris · Projet indépendant. Données Vélib’ Métropole, Smovengo / SAVM, Paris Data et Alexperiments, sous [ODbL 1.0](SOURCES.md).
