# VALORANT Agent Ready

Assistant de bureau Windows **purement informatif**. Quand l'écran de sélection des agents apparaît, il te rappelle ton agent préféré : notification Windows, petite fiche discrète et son facultatif.
**Tu fais tout toi-même dans VALORANT** : l'application ne clique pas, n'appuie sur aucune touche, n'accepte pas de partie et ne verrouille aucun agent.

> Projet non officiel. VALORANT Agent Ready n'est ni approuvé ni soutenu par Riot Games. Riot Games, VALORANT et tous les éléments associés sont des marques ou marques déposées de Riot Games, Inc.
> Aucun visuel officiel n'est inclus dans l'application. Les portraits des agents se téléchargent à ta demande (voir plus bas).

---

## Télécharger (Windows 10 / 11)

Dans la page **[Releases](https://github.com/goldenarabesque/valorant-agent-ready/releases/latest)** :

- **`VALORANT-Agent-Ready-Setup.exe`** (recommandé) : installe l'application pour ton compte Windows, sans droits administrateur, avec un raccourci dans le menu Démarrer et une désinstallation propre (*Paramètres > Applications*).
- **`VALORANT-Agent-Ready-Portable.zip`** : la même application sans installation. Dézippe le dossier et lance `VALORANT Agent Ready.exe` ; garde le dossier `_internal` à côté.

L'exécutable n'est pas encore signé : Windows SmartScreen peut afficher « Windows a protégé votre ordinateur ». Clique sur **Informations complémentaires**, puis **Exécuter quand même**.

### Vérifier le téléchargement
Chaque fichier est construit par GitHub Actions à partir du code de la release (`.github/workflows/release.yml`).
- Compare son SHA-256 avec `SHA256SUMS.txt` : `Get-FileHash .\VALORANT-Agent-Ready-Setup.exe` dans PowerShell.
- Ou vérifie l'attestation : `gh attestation verify VALORANT-Agent-Ready-Setup.exe --repo goldenarabesque/valorant-agent-ready`.

## Installation depuis le code source

1. **Installe Python 3.12** depuis <https://www.python.org/downloads/windows/>.
   Pendant l'installation, coche **« Add python.exe to PATH »**. Python 3.11 et 3.13 fonctionnent aussi.
2. **Décompresse** l'archive où tu veux, par exemple `Documents\VALORANT Agent Ready`.
3. Double-clique sur **`installer.bat`**. Le script crée un environnement isolé `.venv` et télécharge environ 200 Mo de dépendances. C'est la seule étape qui utilise Internet.
4. Double-clique sur **`lancer.bat`** pour démarrer l'application, sans console.

**Facultatif : créer un `.exe` toi-même.** Double-clique sur `construire_exe.bat`. Le résultat se trouve dans `dist\VALORANT Agent Ready\`, et tu peux copier ce dossier où tu veux.

### Réglage conseillé dans VALORANT
*Paramètres > Vidéo > Général > Mode d'affichage* : **Plein écran fenêtré**.
En plein écran exclusif, Windows peut renvoyer une capture noire. L'application te le signale si ça arrive.

## Première utilisation

1. Choisis ton **agent préféré** dans la grille (recherche et filtres par rôle).
2. Active **Détection d'écran**. Une fenêtre explique exactement ce qui est analysé, et la détection ne démarre qu'après ton accord.
3. Clique sur **Tester l'alerte** pour voir la notification, la fiche et le son.
4. Lance une partie. L'état passe par **En attente**, puis **Match trouvé**, puis **Sélection détectée**.

| Réglage | Effet |
|---|---|
| Seulement si VALORANT est au premier plan | Rien n'est capturé si tu es sur une autre fenêtre. Désactive-le si le jeu est sur un 2e écran. |
| Veille après la sélection | La détection se met en pause pendant la partie pour laisser le processeur au jeu. Le bouton « Reprendre maintenant » relance tout de suite. |
| Notifications | Notification Windows, fiche à l'écran (coin au choix) et son discret, chacun activable. |
| Comportement de la fenêtre | **Ouverte normalement** : ✕ ferme l'appli. **Réduite dans la barre des tâches** : démarre réduite, ✕ la réduit et la détection continue. |
| Quitter complètement | Arrête la détection et retire l'icône près de l'horloge. |

## Comment fonctionne la détection

1. Toutes les secondes environ (toutes les 0,5 s juste après « Match trouvé »), l'application **capture la zone de la fenêtre VALORANT**. Elle la repère par son titre via l'API Windows standard, sans jamais ouvrir le processus du jeu.
2. L'image est réduite à 960 px puis lue par un **OCR local** (RapidOCR / ONNX, modèles inclus). Elle est ensuite **effacée de la mémoire**.
3. Les mots-clés doivent apparaître **au bon endroit** : « MATCH FOUND / PARTIE TROUVÉE » au centre, « LOCK IN / VERROUILLER » au-dessus de la grille. Plusieurs noms d'agents lisibles donnent un indice faible.
4. Si tu l'as calibrée, l'application compare aussi la structure de l'écran avec une empreinte apprise.
5. Les indices donnent un score entre 0 et 1. **La sélection n'est confirmée qu'à 0,75 ou plus, sur 2 analyses de suite.** Entre 0,40 et 0,75, l'état affiché est **« Écran de sélection non confirmé »** et **aucune alerte** n'est envoyée.
6. Il y a une seule alerte par sélection, et au moins 90 s entre deux alertes.

### Calibration (si la détection hésite)
*Outils avancés > Calibration* : clique sur **Apprendre**, retourne dans VALORANT sur l'écran voulu, et 5 s plus tard une empreinte est enregistrée. C'est une suite de **256 bits** qui indique où se trouvent les contours, **pas une image**. Recommence sur 2 ou 3 cartes. Cette calibration permet aussi de détecter sans OCR.

### Diagnostic
*Outils avancés > Test et diagnostic* affiche, en direct, les scores et les **textes lus** (jamais d'image). Tu peux aussi analyser une de tes captures d'écran : elle est lue sur place, sans être copiée ni conservée.

### Portraits des agents
Les portraits ne sont pas inclus dans l'application : elle les **télécharge toute seule au premier lancement** (quelques secondes), puis vérifie les nouveautés **une fois par semaine au plus**. En attendant, ou sans connexion, chaque agent garde une icône à ses initiales.

- C'est le **seul accès réseau** de l'application. Tu peux le couper : *Outils avancés > Portraits des agents automatiques*. Le bouton *Mettre à jour les portraits* le relance à la main.
- Les images publiques des agents sont récupérées sur **valorant-api.com**, une API communautaire qui sert les visuels de Riot Games, puis rangées dans `%APPDATA%\VALORANT Agent Ready\portraits\`.
- Pendant le téléchargement, seuls `valorant-api.com` et `media.valorant-api.com` sont autorisés. Aucune donnée te concernant n'est envoyée.
- Si un agent sorti après cette version apparaît dans la liste de l'API, il est ajouté automatiquement (visible au prochain lancement).
- Une image à toi placée dans le dossier « icones » reste prioritaire sur le portrait téléchargé.

### Personnalisation
- **Mots-clés** (autre langue du client, nouvel intitulé) : *Outils avancés > Modifier les mots-clés*.
- **Nouveaux agents** : *Ajouter des agents*. Le fichier `agents.json` se trouve dans le dossier des réglages.
- **Icônes** : place `jett.png`, `kayo.png`… dans *Dossier des icônes*.

Les modifications de mots-clés et d'agents sont prises en compte au prochain lancement.

## Confidentialité

- Captures traitées **uniquement en mémoire vive, sur ton PC**. Aucune image n'est enregistrée, envoyée ou partagée.
- **Garde réseau** : au démarrage, toute connexion réseau faite depuis le code Python de l'application est bloquée. Seule exception : le téléchargement des portraits (premier lancement, puis une fois par semaine au plus), limité à valorant-api.com et désactivable.
- Rien n'est capturé si la détection est coupée, si VALORANT est fermé ou réduit, ou s'il n'est pas au premier plan (réglage par défaut).
- Aucun identifiant Riot, mot de passe ni donnée de compte n'est lu ou enregistré.
- Seuls ces éléments sont enregistrés, dans `%APPDATA%\VALORANT Agent Ready\` : `reglages.json` (agent préféré, options, empreintes de 256 bits), `alerte.wav` (le carillon généré) et, si tu les as téléchargés, les portraits.

## Sécurité vis-à-vis du jeu

L'application **ne lit ni ne modifie la mémoire du jeu**, **n'injecte aucun code**, **ne communique pas avec Vanguard** ni avec l'API locale du client Riot, et **n'envoie aucune entrée clavier ou souris**. Elle se contente de copier les pixels affichés, comme une capture d'écran, et lit le titre de la fenêtre.

## Limites connues

- **Pas encore testé sur le vrai jeu.** Les règles reposent sur la disposition connue des écrans, et le moteur a été validé sur des écrans de test qui imitent cette disposition. Les intitulés **traduits** (français, espagnol…) sont des suppositions. Au premier essai, regarde le diagnostic. Si ça hésite, ajoute le mot lu dans les mots-clés ou utilise la calibration.
- **Le jeu doit être visible à l'écran.** Si VALORANT est réduit, caché ou en arrière-plan, rien n'est analysé, donc il n'y a pas d'alerte pendant un alt-tab.
- **Plein écran exclusif** : la capture peut être noire et la fiche peut ne pas s'afficher par-dessus le jeu. Utilise le plein écran fenêtré.
- L'**Assistant de concentration** de Windows (« Ne pas déranger » en jeu) peut masquer les notifications Windows. Dans ce cas, la fiche et le son restent disponibles.
- **Délai** d'environ 1 à 2 s entre l'apparition de l'écran et l'alerte, à cause de la double confirmation.
- **Processeur** : environ 100 à 400 ms d'OCR par analyse, sur 2 cœurs, en priorité basse, avec mise en veille pendant la partie.
- L'écran de chargement (noms d'agents visibles) peut afficher « non confirmé ». C'est voulu, et cet état n'envoie jamais d'alerte.
- Le garde réseau agit au niveau Python : aucune bibliothèque utilisée ne fait d'accès réseau natif.
- Outil tiers : il n'agit pas sur le jeu, mais la position de Riot sur ce type d'outil peut évoluer. Tu restes responsable de son usage.

## Tests (développeurs)

```bat
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m tests.bout_en_bout
```

La première commande installe les outils de test. `pytest` lance 23 tests : OCR sur des écrans synthétiques positifs, négatifs et ambigus, empreintes, machine à états, réglages et garde réseau et téléchargement des portraits (sur un faux serveur local).
`bout_en_bout` affiche une série d'écrans de test en plein écran pendant environ 20 s. Il vérifie la vraie capture, la séquence Match trouvé → Sélection détectée, l'alerte unique et l'absence de fichier écrit.

## Publier une nouvelle version

Sur GitHub : *Releases > Draft a new release*, crée un tag comme `v1.3.0`, puis *Publish*. Le workflow `release.yml` lance les tests, construit l'installateur et la version portable, puis les attache à la release avec `SHA256SUMS.txt` et l'attestation de build. À chaque envoi sur `main`, le workflow `ci.yml` fait la même construction et la met à disposition 7 jours dans l'onglet *Actions*, pour tester avant de publier.

## Structure

```
agent_ready/
  app.py            démarrage, instance unique, garde réseau, priorité basse
  capture.py        recherche de la fenêtre (titre) + capture locale (mss)
  ocr.py            lecture de texte locale (RapidOCR / ONNX)
  empreintes.py     calibration : empreintes de 256 bits
  detecteur.py      scores, règles de mots-clés, machine à états
  service.py        thread de détection
  config.py         réglages JSON
  agents.py         liste configurable des agents
  son.py            carillon généré localement
  portraits.py      téléchargement facultatif des portraits (seul accès réseau)
  donnees/          agents.json, mots_cles.json
  ui/               interface « Protocole » (fenêtre, fiche, dialogues, icônes, thème)
tests/              tests unitaires et test de bout en bout
installeur/         script Inno Setup de l'installateur
.github/workflows/  construction automatique (CI et Release)
```

## Licence

Code sous licence MIT (voir `LICENSE`). VALORANT Agent Ready n'est ni approuvé ni soutenu par Riot Games ; Riot Games, VALORANT et tous les éléments associés sont des marques ou marques déposées de Riot Games, Inc.
