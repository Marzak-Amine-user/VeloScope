# VeloScope

**Prévision des pénuries de Vélib’ et simulation de transferts dans le Grand Paris.**

À 19 h, la station Karl Marx à Villejuif affiche deux vélos. Quelle est la probabilité qu’il en reste au plus un dans une heure ? Sur le relevé du 25 décembre 2026, le modèle l’estime à **27 %**. La carte permet de comparer cette prévision aux stocks des stations voisines.

[Ouvrir la démo](https://marzak-amine-user.github.io/VeloScope/) · [Télécharger la démo autonome](https://github.com/Marzak-Amine-user/VeloScope/raw/refs/heads/main/VeloScope.html) · [Dossier technique](docs/VeloScope.pdf) · [Méthode et installation](docs/guide.md) · [Données et licences](SOURCES.md)

![Disponibilité des stations et estimation du risque à une heure](docs/reseau.png)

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

Les trajets ne tiennent pas compte de la circulation, des véhicules disponibles ni des temps de chargement. [Voir la carte des transferts](docs/plan.png).

## Que vaut la prévision à une heure ?

L’archive contient 24,2 millions de lignes, dont de nombreuses copies du même relevé. Après déduplication et sélection des paires espacées de 55 à 65 minutes, il reste **158 332 exemples**. L’entraînement couvre le 14 au 20 décembre, la validation les 21 et 22, et le test les 23 et 24.

| Méthode | Brier ↓ | Précision moyenne (AP) ↑ | Précision à 50 % | Rappel à 50 % |
|---|---:|---:|---:|---:|
| Reconduire l’état actuel | 0,03840 | 0,541 | 72,5 % | 71,9 % |
| Fréquence historique par stock | 0,02999 | 0,684 | 72,5 % | 71,9 % |
| Arbre de décision | 0,02850 | 0,766 | 75,4 % | 64,0 % |

L’arbre estime mieux les probabilités sur les 29 091 observations de test. Au seuil de 50 %, il laisse toutefois passer 727 pénuries sur 2 018. Abaisser le seuil à 30 % en détecte 363 de plus, au prix de 541 fausses alertes supplémentaires. Ces résultats portent sur deux jours proches de Noël. Une validation sur plusieurs saisons reste nécessaire.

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

Le [test d’affectation](tests/test_assignment.py) confronte le solveur SciPy à une recherche exhaustive sur 100 petits problèmes. La [suite de régression](tests/test_pipeline.py) contrôle notamment les doublons SQL, les stations indisponibles et la fidélité du modèle exporté.

---

Mohammed Amine Marzak · EFREI Paris · Projet indépendant. Données Vélib’ Métropole, Smovengo / SAVM, Paris Data et Alexperiments, sous [ODbL 1.0](SOURCES.md).
