# Agent-Lab — Agent autonome local

**Agent-Lab** est un projet expérimental visant à construire un agent généraliste autonome, exécuté localement avec [llama.cpp](https://github.com/ggml-org/llama.cpp).

L'agent reçoit un objectif sous forme de **mission**, analyse son environnement, planifie des actions, utilise des outils, observe leurs résultats et adapte sa stratégie.

L'objectif à long terme est de développer un système capable de rechercher, expérimenter, apprendre et réutiliser ses connaissances sans dépendre d'un service d'IA distant.

## Objectifs du projet

Agent-Lab cherche à réunir plusieurs capacités :

- **Autonomie décisionnelle** : transformer un objectif en actions successives.
- **Planification** : décomposer les missions en étapes cohérentes.
- **Exécution** : utiliser des outils pour agir sur l'environnement.
- **Perception** : observer et interpréter les résultats des actions.
- **Évaluation** : vérifier si une action produit réellement l'effet attendu.
- **Mémoire** : conserver les observations et les expériences utiles.
- **Apprentissage** : transformer les solutions validées en compétences réutilisables (*skills*).

Chaque problème est une mission. Les solutions validées peuvent devenir des fichiers dans `skills/`.

## Architecture

Le projet évolue vers une architecture multi-agent organisée autour de plusieurs composants.

| Composant | Responsabilité |
|---|---|
| Planner | Choisit la prochaine action en fonction de la mission. |
| Executor | Exécute les actions via les outils disponibles. |
| Critic | Évalue les résultats et vérifie l'atteinte de l'objectif. |
| Orchestrator | Coordonne les agents et contrôle la boucle d'exécution. |
| ToolRegistry | Centralise les outils accessibles à l'agent. |
| Environment Adapter | Connecte l'agent à un environnement externe. |
| MissionState | Conserve l'état et l'historique de la mission. |

### Boucle décisionnelle

1. Le Planner propose une action.
2. L'Executor exécute cette action.
3. L'environnement retourne une observation.
4. Le Critic évalue le résultat.
5. L'Orchestrator met à jour l'état de la mission.
6. Le cycle recommence jusqu'à la réussite, un blocage ou la limite d'étapes.

Une action exécutée ne signifie pas nécessairement que son objectif est atteint. L'agent doit s'appuyer sur des observations pour valider ses décisions.

## Installation

Environnement recommandé : Debian / Linux Mint.

Prérequis : Python 3.11 ou supérieur.

### Dépendances système

```bash
sudo apt update
sudo apt install python3-venv bubblewrap git xdotool x11-utils tesseract-ocr
```

### Environnement Python

```bash
git clone <URL_DU_DEPOT>
cd agent-lab

python3 -m venv .venv
source .venv/bin/activate

pip install pytest pillow mss numpy
```

### Vérification

```bash
pytest
```

## Configuration du modèle local

Agent-Lab utilise un serveur compatible llama.cpp.

Démarrer le serveur :

```bash
./scripts/serveur_coder.sh
```

Le serveur est lancé dans un terminal séparé. Le modèle et son URL doivent correspondre à la configuration du projet.

Aucun service d'IA distant n'est nécessaire pour le fonctionnement local.

## Utilisation

### Lancer l'agent orchestrateur

Dans un second terminal :

```bash
source .venv/bin/activate
python -m jouer_agent
```

L'agent lance alors une mission configurée dans le projet et utilise les outils enregistrés dans son registre.

### Commandes historiques et outils

Agent-Lab conserve également ses modules de recherche, de perception et de contrôle.

```bash
# Exécuter une mission
python -m agent run exemple_romain

# Afficher l'historique
python -m agent historique

# Générer une solution de cartographie
python -m agent auto carte "Cartographier des cases hexagonales : voisins, distance, plus court chemin avec obstacles"

# Analyser une capture et apprendre une valeur
python -m agent.perception apprendre data/captures/avant.png 029 007

# Contrôler la souris
python -m agent.controle clic 320 200
python -m agent.controle curseur 320 200

# Envoyer une touche
python -m agent.controle touche i
python -m agent.controle touche Escape

# Observer l'écran
python -m agent.controle voir

# Lancer l'exploration
python -m agent.jouer --pas 8

# Faire évoluer les stratégies
python -m agent.evoluer --generations 3 --pas 8

# Faire avancer les dialogues et ranger arme
python -m agent.arme                                        # range l'arme
python -m agent.parler Katrina && python -m agent.dialogue  # serveur lancé
python -m agent.dialogue
python -m agent.dialogue --auto

```

Certaines commandes historiques peuvent nécessiter une configuration ou un environnement spécifique.

## Expérimentation : Fallout 1

Fallout 1 constitue un premier environnement expérimental pour développer et tester l'autonomie de l'agent.

L'intégration utilise un adaptateur qui réutilise les modules existants :

- `controle.py` : interaction avec la fenêtre du jeu.
- `perception.py` : capture et interprétation de l'écran.
- `jouer.py` : exécution des actions.
- `adapter.py` : interface entre Fallout et le moteur autonome.

### Actions disponibles

L'agent peut notamment :

- observer l'environnement ;
- cliquer dans les huit directions ;
- ouvrir l'inventaire ;
- fermer certains écrans secondaires.

Les déplacements sont actuellement limités au mode exploration.

### Supervision et fiabilité

Le système distingue plusieurs niveaux de résultat :

- `action_executed` : l'action a été exécutée.
- `screen_changed` : l'écran a changé.
- `movement_confirmed` : le déplacement a été confirmé ou reste indéterminé.

Un changement d'écran ne constitue pas une preuve suffisante de déplacement.

L'Orchestrator dispose également d'une protection contre les répétitions d'actions sans effet.

## Création d'une mission

Chaque mission possède son propre répertoire :

```text
missions/
└── nom_de_la_mission/
    ├── mission.md
    └── test_solution.py
```

- `mission.md` décrit l'objectif et les contraintes.
- `test_solution.py` vérifie la validité de la solution.
- Le test importe le module `solution`.

Le nom de la mission sert également de nom de fichier dans `skills/`.

Les compétences validées ont vocation à être réutilisées entre les missions.

## Sécurité

La sécurité est un élément important de l'architecture.

Le mécanisme d'exécution isolée utilise notamment :

- `bubblewrap` pour isoler l'exécution du code généré ;
- une désactivation de l'accès réseau dans cet environnement ;
- des tests fournis par l'utilisateur, montés en lecture seule.

Les interactions avec les applications graphiques sont effectuées via des outils dédiés et doivent respecter les contrôles de fenêtre et de contexte.

L'isolation du code généré et le contrôle des actions graphiques constituent deux périmètres de sécurité distincts.

## Journalisation

Les événements de l'agent peuvent être suivis dans la console et dans :

```text
logs/agent.log
```

Les journaux permettent notamment de suivre :

- les propositions du Planner ;
- les actions exécutées ;
- les observations de l'environnement ;
- les évaluations du Critic ;
- les erreurs et les arrêts de sécurité.

Ils sont essentiels pour analyser les décisions et améliorer progressivement l'autonomie.

## Feuille de route

### Fondations — recherche et expérimentation

- [x] Boucle de génération, test et correction.
- [x] Exécution locale avec llama.cpp.
- [x] Premiers outils de contrôle et de perception.
- [x] Intégration expérimentale de Fallout 1.

### Phase 1 — Autonomie décisionnelle

- [x] Architecture Planner / Executor / Critic.
- [x] Orchestrator et registre d'outils.
- [x] Évaluation des résultats.
- [x] Gestion des réponses JSON invalides.
- [x] Détection des répétitions d'actions sans effet.
- [ ] Améliorer la sélection des actions selon leur efficacité.
- [ ] Mieux exploiter les retours du Critic dans la planification.

### Phase 2 — Perception et mémoire

- [ ] Améliorer la reconnaissance des éléments visuels.
- [ ] Identifier les changements significatifs de l'environnement.
- [ ] Construire une mémoire des observations.
- [ ] Détecter les déplacements réellement confirmés.
- [ ] Éviter les explorations répétitives.
- [ ] Construire une représentation spatiale de l'environnement.

### Phase 3 — Apprentissage et compétences

- [ ] Réutiliser les skills entre les missions.
- [ ] Évaluer la fiabilité des compétences apprises.
- [ ] Capitaliser sur les expériences précédentes.
- [ ] Améliorer la décomposition des objectifs complexes.

### Phase 4 — Agent généraliste

- [ ] Lecture et analyse de documents.
- [ ] Recherche d'informations avec conservation des sources.
- [ ] Utilisation d'outils externes.
- [ ] Planification de missions longues.
- [ ] Gestion des erreurs et reprise autonome.
- [ ] Amélioration continue des stratégies.

## Philosophie du projet

Agent-Lab ne cherche pas simplement à produire du texte ou à enchaîner des appels à un modèle de langage.

Il cherche à construire un agent capable de :

1. Comprendre un objectif.
2. Observer son environnement.
3. Choisir une action.
4. Exécuter cette action.
5. Vérifier son résultat.
6. Apprendre de ses erreurs.
7. Réutiliser ses expériences.

**Une action n'est pas une réussite. Une réussite doit être observée et vérifiée.**

C'est sur ce principe que repose le développement d'Agent-Lab.

### Stratégie Fallout (`agent.strategie`)

Le module `agent.strategie` applique des règles Python déterministes à la boucle
`jouer_agent.py` :

- trois échecs consécutifs de progression suspendent l'objectif concerné ;
- le repli en mode exploration consiste à explorer une autre zone, en laissant
  `agent.orientation` et la carte privilégier les directions moins visitées ;
- les pannes techniques (curseur absent, mesure visuelle non fiable) sont
  comptabilisées séparément et ne consomment pas le seuil d'échecs de l'objectif ;
- une progression confirmée remet le compteur de l'objectif à zéro ;
- l'état est conservé dans `data/strategie.json` entre les lancements.

Le modèle continue à proposer les actions ordinaires. En revanche, lorsqu'un
objectif est suspendu, la règle Python impose le repli vers une autre zone en
mode exploration.
