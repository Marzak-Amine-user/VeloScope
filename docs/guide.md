# Installer VeloScope et reproduire les résultats
## Lancement local

Sous Windows, décompresser puis lancer Demarrer.cmd avec Python 3.12 installé, ou utiliser PowerShell depuis la racine du dossier.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe -m uvicorn app.api:app --port 8000

Ouvrir http://127.0.0.1:8000 puis /docs pour Swagger. Sous Linux ou macOS, utiliser python3.12 puis .venv/bin/python. Le lanceur Windows installe uniquement les dépendances d’exploitation. Installer requirements-dev.txt pour les tests et l’apprentissage.

Dans un deuxième terminal à la même racine, lancer une collecte unique ou une boucle toutes les dix minutes.

    .\.venv\Scripts\python.exe -m app.store
    .\.venv\Scripts\python.exe -m app.store --loop

Choisir « Collecte locale » dans le menu en haut à droite. Recharger la page et sélectionner à nouveau la source pour lire un nouveau lot. Ctrl+C arrête le processus. Un lot ancien peut rendre toutes les stations inéligibles. La boucle ne garantit pas de nouvelles observations à chaque passage. Surveiller la taille de local/stations.db, sans purge automatique.

Alternative Docker Compose, avec collecte optionnelle via le profil live

    docker compose up --build
    docker compose --profile live up --build

## Reproduire les chiffres

Les commandes suivantes utilisent le Python de l’environnement virtuel avec les dépendances de développement. Le panel réduit est fourni. Le téléchargement des onze fichiers d’origine est facultatif via python -m app.archive (environ 190 Mo, révision et empreintes dans le dépôt).

    python -m app.train
    python -m app.build
    python -m unittest -v

Pour rendre les essais comparables, conserver le panel fourni et les dates de séparation. Les tests de non-régression contiennent les résultats de cette version. Après changement du modèle, réévaluer les références avant de les modifier.

| Module | Décision technique |
|---|---|
| app/store.py et schema.sql | conservation gzip des lots uniques, transactions SQLite WAL, clé station + relevé UTC, vue horaire brute |
| app/archive.py | contrôle SHA-256, dédoublonnage par station et heure publiée, délai de collecte de 0 à 15 minutes, vérification des statuts |
| app/train.py | paires espacées de 55 à 65 min dans la même journée UTC, apprentissage 14–20, validation 21–22, test 23–24 décembre 2026 |
| app/core.py | contrôles du flux Paris Data et affectation avec plafonds de trajets |
| app/inference.py et app/evaluation.py | prédictions portables, calibration et incertitude par station |
| app/api.py | GET /health, /api/network?live=false, /api/history/48010?limit=48 |
| web/ et app/build.py | interface Canvas accessible par liste, export CSV et compilation HTML hors ligne |

La table observations conserve la première version d’une mesure corrigée au même horodatage. Le lot brut conserve la correction. La vue horaire sert à l’audit des stocks déclarés, fermetures incluses. Le tableau de bord recalcule les statuts à partir du dernier lot distinct. Les prévisions sont relatives à la date du relevé. L’historique de formation et le flux d’affichage viennent de deux canaux différents.

## Décisions et limites

L’arbre a pour cible un stock de 0 ou 1 vélo. Il reçoit uniquement le nombre de vélos, les places libres, les vélos électriques, l’heure locale et le week-end. Profondeurs testées 4, 6, 8 et 10 avec 300 exemples minimum par feuille. Les erreurs sont mesurées sur le stock publié. La demande perdue, les trajets et la météo sont inconnus.

Les donneuses doivent avoir au moins dix vélos, au moins 60 % de remplissage et un risque inférieur à 10 %. Les cibles ont au plus un vélo et trois places libres ou plus. Une station intervient une fois. Le coût d’un non-appariement dépasse la somme maximale des distances admissibles. L’algorithme privilégie ainsi le nombre de cibles servies, puis la distance totale. Les simulations ne prévoient ni temps de chargement ni circulation.

## Vérifications

La commande `python -m app.build` reconstruit le fichier autonome et le graphique du README. Redémarrer le serveur après un nouvel entraînement pour recharger les modèles et renouveler le cache de l’archive.

Les tests navigateur utilisent Google Chrome et Playwright dans un environnement de développement. Installer Chrome puis exécuter `python -m pip install playwright==1.51.0` et `python scripts/browser_test.py`. Les captures sont enregistrées dans `local/screens`. Les contrôles portent sur deux largeurs, 375 et 1 440 pixels. Le fichier autonome sert de point d’entrée pour éviter toute dépendance à un serveur ou à un flux externe.

Le [dossier PDF](VeloScope.pdf) et les captures [réseau](reseau.png) et [transferts](plan.png) documentent la première version. Pour la version courante, consulter le [protocole d’évaluation et la référence API](methods.md).

[Sources et licences](../SOURCES.md) · [Retour à la présentation](../README.md)
