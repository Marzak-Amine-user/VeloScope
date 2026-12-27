# Évaluation, affectation et API

[Démo](https://marzak-amine-user.github.io/VeloScope/) · [Installation](guide.md) · [Sources](../SOURCES.md)

## Du relevé à la décision

```mermaid
flowchart TD
  A["Archive horaire vérifiée"] --> B["Paires de relevés Parquet"]
  B --> C["Entraînement et validation temporelle"]
  C --> D["Arbre et boosting exportés en JSON"]
  C --> E["Évaluation sur les 23 et 24 décembre"]
  F["Export Paris Data ou dernier lot SQLite"] --> G["Contrôle des stations"]
  G --> H["Inférence Python"]
  D --> H
  H --> I["Matrice des distances et affectation"]
  I --> J["API locale"]
  I --> K["HTML autonome sur archive fixe"]
  E --> K
  D --> L["Simulation en JavaScript"]
  L --> K
```

Le panel contient des identifiants internes. La carte emploie les codes publics de Paris Data. Le modèle apprend des relations entre stocks et heure, sans identifiant de station. La grille historique agrège les exemples par créneau. Aucun rapprochement entre les deux bases par nom ou numéro n’est effectué.

## Quelle question pose le modèle ?

La cible vaut 1 lorsque le prochain relevé distinct de la même station, distant de 55 à 65 minutes, indique zéro ou un vélo. Une station peut se vider puis se remplir entre deux mesures. La cible décrit uniquement le second relevé. Les paires qui franchissent la limite du jour UTC sont exclues. Les heures de départ affichées sont locales à Paris. Cette règle explique notamment les créneaux absents à minuit.

| Bloc de décembre 2026 | Paires | Usage |
|---|---:|---|
| 14–20 | 98 925 | Ajuster les paramètres |
| 21–22 | 30 316 | Choisir profondeur, nombre d’arbres et seuil |
| 23–24 | 29 091 | Mesurer les performances |
| 25 | Instantané indépendant | Illustrer les décisions, sans vérité terrain à +1 h |

Les variables sont le stock disponible, les places libres, les vélos électriques, l’heure et l’indicateur de week-end. L’arbre utilise au moins 300 exemples par feuille. Les profondeurs candidates sont 4, 6, 8 et 10. Le boosting utilise des arbres de profondeur 3, avec au moins 150 exemples par feuille et un taux d’apprentissage de 0,1. Le Brier de validation sélectionne respectivement la profondeur 6 et 80 étapes parmi 20, 40, 60 et 80. La graine est 42.

Le Brier est la moyenne des erreurs quadratiques entre probabilité et événement binaire. L’AP résume la précision à mesure que le rappel augmente. La calibration compare les probabilités moyennes aux fréquences observées par tranches de dix points. L’écart absolu pondéré vaut 1,14 point pour l’arbre et 1,21 pour le boosting. Une meilleure AP peut coexister avec une calibration moins bonne.

Le bootstrap tire avec remise 1 502 stations, en conservant toutes leurs paires et les deux prédictions associées. Chacun des 2 000 tirages donne une différence de Brier pondérée par le nombre de paires. Les quantiles à 2,5 % et 97,5 % résument sa dispersion. Les stations proches peuvent être dépendantes. La procédure ne reproduit ni un changement de saison ni une autre ville. Une nouvelle période indépendante devra confirmer les résultats, car les performances de l’arbre étaient déjà connues lors de l’ajout du boosting.

## Arbitrer les alertes

Le coût de validation est le nombre de fausses alertes plus le nombre de pénuries manquées multiplié par le coût relatif choisi. Parmi les seuils de 10 % à 90 % par pas de dix points, on retient le plus élevé des minimisateurs. Exemple avec le boosting pour un coût relatif de 5.

| Seuil | Fausses alertes sur le test | Pénuries manquées | Coût simulé |
|---|---:|---:|---:|
| 50 % | 421 | 714 | 3 991 |
| 20 % choisi en validation | 1 597 | 210 | 2 647 |

Ces unités représentent une préférence hypothétique. Elles ne constituent ni un coût en euros ni une estimation de perte évitée.

La collecte automatique exige au moins 1 000 stations distinctes actives après validation. Un lot rejeté laisse la dernière collecte intacte. Ce seuil est propre au périmètre parisien.

## Résoudre un plan sous plafond

Une donneuse dispose d’au moins dix vélos, est remplie à 60 % ou plus et a un risque de référence inférieur à 10 %. Une cible a zéro ou un vélo et au moins trois places. Le stock, les distances et le risque sont figés au départ. Chaque transfert déplace trois vélos. Une station intervient au plus une fois.

Pour n cibles et un plafond k inférieur à n, la matrice ajoute n − k colonnes fictives gratuites. Chaque trajet réel coûte sa distance arrondie en mètres plus un, donc ces colonnes sont utilisées en premier, même si deux stations partagent les mêmes coordonnées. Les autres colonnes fictives coûtent P = (n + 1)(rayon + 2). Une arête hors rayon coûte 2P. Un trajet réalisable supplémentaire économise davantage que toute variation de distance. À nombre de trajets identique, la solution minimise la distance cumulée. Avec `strategy=empty`, une destination ayant encore un vélo coûte W = n × rayon + 1 en plus. Cette somme dépasse toute économie possible en mètres. On porte P à (n + 1)(W + rayon + 2) pour préserver la couverture maximale. À couverture égale, le solveur maximise donc les destinations vides avant de minimiser les mètres. Les distances affichées excluent les pénalités.

La stratégie gloutonne traite les cibles par risque décroissant et prend la donneuse disponible la plus proche.

Le modèle ignore les retours des véhicules, la circulation, la capacité des camions, la météo et la demande non observée. Il ne garantit pas une réduction effective des ruptures. Le simulateur de stock conserve le nombre de places utilisables et ne modifie aucun lot enregistré.

## API locale

Démarrer le serveur comme indiqué dans le [guide](guide.md). Le site statique n’expose aucun service HTTP de calcul.

| Appel | Résultat |
|---|---|
| `GET /health` | Disponibilité du processus |
| `GET /api/network` | Instantané, stations, modèles portables, diagnostics et 20 scénarios |
| `GET /api/network?live=true` | Dernier lot local réévalué, sans cache. Erreur 404 si absent |
| `GET /api/history/48010?limit=48` | Agrégats horaires UTC de la base locale, de 1 à 500 lignes |
| `GET /api/plan?strategy=empty&budget=25` | Prioriser les stations vides à couverture maximale. `strategy=distance` par défaut. |
| `GET /api/plan?radius=1240&budget=12` | Plan sur l’archive, rayon de 1 à 10 000 m et plafond facultatif de 0 à 500 trajets |
| `POST /api/forecast` | Deux risques et chemin de décision de l’arbre pour un relevé hypothétique |

Exemple Python avec les dépendances de développement installées

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000") as client:
    forecast = client.post("/api/forecast", json={
        "bikes": 2, "docks": 14, "electric": 0,
        "reported": "2026-12-25T18:00:08Z"
    }).raise_for_status().json()
    print(round(forecast["tree"], 3), round(forecast["boost"], 3))
    plan = client.get("/api/plan", params={"radius": 1240, "budget": 12})
    print(plan.raise_for_status().json()["metres"])
```

Le premier appel renvoie environ 0,274 et 0,209. Les compteurs doivent être des entiers de 0 à 500 inclus. Les vélos électriques font partie des vélos disponibles. La somme du stock et des places doit être positive. L’heure de mesure doit contenir un décalage UTC. Une entrée invalide produit une erreur 422. Les valeurs extrêmes peuvent sortir du domaine d’apprentissage, même si elles respectent le schéma.
