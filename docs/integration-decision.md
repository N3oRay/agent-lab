# Intégration de l'arbitre décisionnel

`python -m jouer_agent` démarre désormais `agent.pilote.jouer`.

À chaque cycle :
1. capture et analyse l'état du jeu ;
2. transmet mode, PV/CA, messages, notes du journal et historique à `agent.decision` ;
3. demande au modèle une décision structurée ;
4. exécute l'action par le module spécialisé ;
5. ajoute le résultat à l'historique avant le cycle suivant.

Actions exécutées :
- `observe` : observation de l'environnement ou fermeture prudente d'un écran secondaire ;
- `explore` : un pas d'exploration ;
- `move` : directions reconnues (nord, sud, est, ouest et diagonales) ;
- `talk` : rangement de l'arme via `agent.parler`, approche, puis dialogue automatique via `agent.dialogue`.

Limite connue : `attack` n'est pas proposé au modèle car le projet ne contient pas encore
d'exécuteur de combat dédié. Le pilote ne simule pas une attaque avec un clic générique.
Les actions non exécutées sont signalées et aucun succès n'est annoncé.

L'environnement réel Fallout/X11 et le serveur LLM doivent être lancés pour valider
la boucle de bout en bout.
