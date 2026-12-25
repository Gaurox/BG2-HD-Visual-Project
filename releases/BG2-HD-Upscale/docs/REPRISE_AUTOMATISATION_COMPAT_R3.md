# Reprise agent · pilote de compatibilité r3

État 2026-12-23 : X01–X05 + six modules + 15 branches destructives automatisés et rejoués sur la r3 sans mod tiers. Dernier passage intégral `suite-all-03`, 350,9 s, OK. Mods tiers joués (2026-12-24) : 30/31, [pilote](PILOTE_MODS_R3.md), [suivi](PLAN_COMPATIBILITE_MODS.md#reste-à-faire). [Résultats détaillés](RESULTATS_REFERENCE_COMPAT_R3.md) · [express](PARCOURS_COMPATIBILITE_EXPRESS_R3.md) · [matrice et branches détaillées](PARCOURS_COMPATIBILITE_MODS_R3.md) · [suivi](PLAN_COMPATIBILITE_MODS.md).

## Rejouer le témoin

- Windows, Python 3 + Pillow ; copie isolée `backups/compat-tests/2026-12-23-r3-express/game/` (**supprimée le 2026-12-24**, [à refaire](PLAN_COMPATIBILITE_MODS.md#ménage-de-fin-de-campagne)), BG2EE 2.7.3.0 + EEex 1.2.0 + BG2 HD 1.0.0 r3 décor ×2. Profil FR `C:\Users\Adrien\Documents\BG2EE - BG2HD r3 Express QA`. Titre `BG2EE - BG2HD r3 Express QA` dans `engine.lua` ; Debug Mode actif. `WeiDU.log` du run = configuration effective.
- Seed `Q-PROM-2`, slot `000000040-Q-PROM-2` ; copie conservée sous `backups/compat-tests/2026-12-23-r3-express/Q-PROM-2/`. AR0700 (1272,978), assassin + Imoen, chapitre 1, TELEKA=0, CIRCUSENDED=0. Rechargement par nom avant chaque run ; conserver le seed. Préparer un nouveau seed pour les configurations qui changent les ressources de quête ou les ARE.
- Fermer uniquement le jeu QA et son InfinityLoader avant remplacement de la sonde. Le lanceur copie automatiquement les deux sondes dans `override/M_QAEXP.lua` et `override/M_QAEXT.lua` au démarrage ; jeu déjà ouvert : vérification d'identité des octets, puis rechargement du seed. La fenêtre QA doit être au premier plan ; la garde d'entrée interrompt si Windows refuse le focus.

```powershell
# Depuis la racine du dépôt
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --modules ui maps events combat equipment protections
# Exemple ciblé ; choisir des noms inédits à chaque run
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --modules equipment protections --evidence backups/compat-tests/2026-12-23-r3-express/eqp-next-01 --save-name Q-EXPRESS-R3-EQP-NEXT01
```

Branches destructives (chapitres, quêtes, extension, guerrier), chacune depuis le seed :

```powershell
# Toutes les branches seules, ou après X05 du circuit complet
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --stage branches
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --modules ui maps events combat equipment protections --branches all
# Sélection
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --stage branches --branches gate dungeon
```

Comparer ensuite un passage avec mod au témoin (hors jeu, quelques secondes) :

```powershell
$qa = 'backups/compat-tests/2026-12-23-r3-express'
python -B releases/BG2-HD-Upscale/tools/compat_express_compare.py <dossier-du-run> --reference $qa/suite-all-03 $qa/suite-all-02
```

`<run>/compare/report.md` : étapes en échec, avertissements renderer et erreurs moteur/Lua absents des témoins, événements HD du témoin non observés, composants WeiDU ajoutés, captures classées par écart ; `sheet-NN.jpg` : témoin | run côte à côte. Code retour 1 si étape en échec, signature nouvelle ou événement perdu à couverture égale ; `PARTIEL` si le run joue moins d'étapes que le témoin. Signature à surveiller : `native BAM rendering remains` avec un nouvel identifiant = sprite HD retombé sur le rendu natif. L'écart d'image n'est qu'un ordre de lecture : combats et fondus varient entre deux témoins (jusqu'à 31).

`--modules` facultatif, ordre canonique indépendant de l'ordre des arguments. `--branches` : ordre canonique de `BRANCHES`, un échec n'interrompt pas les suivantes, code retour 1 et `error` si une branche échoue. `--stage full` par défaut ; `route/recruit/exit/save/reload` pour diagnostic intermédiaire. `--game-root` : clone créé par [compat_clone.py](../tools/compat_clone.py) (titre et profil propres, preuves dans le dossier du clone) ; [procédure par mod](PILOTE_MODS_R3.md#procédure-par-mod). Une seule instance QA à la fois. Branches propres à un mod (`MOD_BRANCHES`, ex. `fixpack-maps`) : seulement par leur nom, jamais via `all`. Dossiers et slots par défaut horodatés. Les copies de jeu, preuves brutes et slots restent locaux sous `backups/compat-tests/`.

## Architecture et points d'extension

| Source | Responsabilité | Repères |
|---|---|---|
| [compat-express-r3.lua](../tools/compat-express-r3.lua) | Sonde EEex, actions moteur et menus natifs | `tick`, `travel`, `allArrived`, `configureModules`, `BG2HDQA_Run`, `BG2HDQA_UI`, `uiTick`, `dialogue` |
| [compat-branches-r3.lua](../tools/compat-branches-r3.lua) | Moteur de branches déclaratives + 15 branches | `S` (étapes), `BG2HDQA_Branches` (`B`), `pump`, `dialogue`, `projectorActive`, `BG2HDQA_RunBranches` |
| [compat_express_run.py](../tools/compat_express_run.py) | Orchestration, sélection modules, assertions, captures et collecte | `Route`, `hotkey_command`, `expect`, `renderer_expect`, `checked_report`, `run_stage`, `main`, `MODULES`, `REPORT_STEPS` ; branches : `BRANCHES`, `Route.seed`, `Route.branches`, `branch_screenshot` |
| [compat_express_compare.py](../tools/compat_express_compare.py) | Comparaison d'un run au témoin, rapport et planches | `signatures`, `HD_EVENT`, `outcomes`, `sheets` |
| [compat_express_input.py](../tools/compat_express_input.py) | Fenêtre QA unique, focus, clavier Windows, capture Pillow | `game_window`, `activate`, `tap`, `type_text` ; `PostMessageW` sur le HWND QA ; clic uniquement pour récupération du focus sur sa barre de titre |

**Transport :** F9 charge le seed, F10 avance l'automate UI, F11 exécute la prochaine commande du circuit, F12 rapporte l'état, F8 force une interrogation moteur. La console (`Ctrl+Espace`) sert au paramétrage initial `BG2HDQA_UI("inspect", nom_slot, modules_csv)` et à une récupération exceptionnelle de sélection d'arme. Détection console par pixels calibrés sur la fenêtre actuelle ; recalibrage possible pour une UI modée.

**Synchronisation :** `BG2HD_EXPRESS` dans `InfinityLoader-startup.log` : `command`, `queued <token> <commande>`, `done <token>`, `arrived <token> <ARE>`, rapports, `ui`, erreurs. `hotkey_command` vérifie le nom de commande dans le delta du log, puis attend son jeton. `tick()` est appelé par le listener EEex et F8 ; poll interne 100 ms, marge Python 180 ms. Une action mise en file reçoit un marqueur `BG2HDQA_DONE` en LOCALS ; `pending.area` + `allArrived` pour TP groupé ; `pending.global` pour mort ; `pending.check` pour résultat effectif différé. Pour toute animation HD, `renderer_offset` avant déclenchement puis `renderer_expect` sur le delta frais. Certains diagnostics renderer sont dédupliqués.

**Ajouter un module :**

1. Choisir la ressource et le checkpoint dans le [parcours détaillé](PARCOURS_COMPATIBILITE_MODS_R3.md). Vérifier KEY/override effectifs, conditions de quête, acteurs, compatibilité du personnage. Définir résultat natif mesurable et éventuelle trace renderer ; distinguer diagnostic de rendu et événement de quête.
2. Dans Lua, ajouter les branches de commande dans `tick`, avec garde ARE/globals et commandes `EEex_Action_QueueResponseStringOnAIBase` / `EEex_Trigger_EvalConditionalStringAsAIBase`. Utiliser `travel` pour déplacer tous les portraits ; attendre `pending` adapté. Les étapes de lecture seule doivent appartenir aux rapports côté Lua/Python, sans attendre un marqueur d'action inexistant.
3. Ajouter le module dans `configureModules` et `MODULES`, puis la même séquence côté `Route` (ordre strict vérifié par `hotkey_command`). Suivre le modèle `map_module`, `equipment_module`, `protection_module` : attentes par token, rapport le plus récent, assertions spécifiques, captures `M-<MODULE>-*`. Les menus utilisent l'automate F10.
4. Rejouer le module isolé avec `--modules`, puis la sélection complète pertinente. Comparer les journaux et le témoin. En cas de timeout, conserver le dossier et relancer depuis le seed dans un dossier inédit. Corriger la cause et éviter les pauses arbitraires. La progression dépend des actions et états réellement atteints.

## Moteur de branches

`BG2HDQA_RunBranches("a,b")` : pour chaque branche, rechargement du seed (`BG2HDQA.seed/uiTick/seedReady`), puis liste plate d'étapes. L'hôte poste F6 (pompe, 60 ms) et lit `BG2HD_BRANCH <événement>` ; F5 confirme une trace renderer trouvée ; Échap passe les films. `PostMessageW` : aucune de ces touches n'exige le focus. Seules la console initiale et les captures le demandent (capture ignorée si focus refusé, la branche continue).

| Étape `s.*` | Attente |
|---|---|
| `travel(ARE,x,y)` / `arrive(ARE)` | TP groupé / transition native ; zone visible et tous les portraits arrivés |
| `calm()` | HUD présent, aucun dialogue, `m_gameSave.m_cutScene == 0` |
| `act(nom,actions,portrait)` | Actions + marqueur LOCALS : file entièrement consommée |
| `fire(nom,actions,portrait)` | Sans attente : action qui ouvre dialogue, scène ou transition |
| `var(nom,scope,valeur)` / `wait(nom,fonction,limite)` | État réel ; la limite est un échec, jamais un délai |
| `check(nom,fonction)` | Assertion immédiate |
| `mark()` puis `media(texte)` | Nouvelle trace dans `InfinityEngine-Enhancer.log` depuis `mark` |
| `worldmap(ARE)` | Carte du monde native, clic sur l'icône trouvée par resref, `TravelToSelected` |
| `chapter()`, `view(x,y)`, `jump(x,y)`, `center()`, `shot(nom)` | Texte de chapitre passé, caméra, déplacement local, recentrage, capture `B-<branche>-<nom>.png` (étape retenue jusqu'à l'acquittement F5) |

Ajouter une branche : fonction `B.<nom>(s)` + nom dans `BRANCHES`, ou dans `MOD_BRANCHES` pour une scène propre à un mod (hors de `--branches all`). Dialogues automatiques : première réponse (6 fois), dernière réponse (jusqu'à 16), puis rotation ; plus de 60 réponses = échec ; `steps.reply` remplace cette politique. Temps de dialogue et de film non imputé à la limite de l'étape.

Cinématiques : film plein écran (projecteur) et scène déclarée interruptible par le jeu (`BD_CUTSCENE_BREAKABLE>0`) passés par Échap, sauf pendant une étape `media`. Les vidéos au sol BG2 HD sont rendues par le moteur monde : jamais passées.

### Difficultés résolues

| Symptôme | Cause et solution |
|---|---|
| AR2900 : fermeture d'un œil jamais lancée | Le renderer exige que la tuile ait d'abord été dessinée ouverte. EYE03 est à y=117 : cadrer (2010,330). Les cinq yeux répondent, EYE05 compris |
| `QA window is not foreground` | Fenêtre passée en arrière-plan. Fermer le jeu QA, reprendre aux modules non joués, sans refaire le cycle |
| `travel` expire alors que la zone est affichée | Une scène native isole le héros (`DW#TETH`), `allArrived` reste faux : `fire` + `wait` sur `area()` |
| `clear` expire, ennemi vivant | Son script vide sa file, `Kill(Myself)` jamais exécuté : opcode 13 après 60 essais, intégré à `S.clear` |
| Avertissement `could not decode 10 consecutive tile resources` | Carte de mod au format palette, dessinée par le moteur : normal, pas un écart |
| Étape `act` jamais acquittée après un combat | `ClearActions` efface aussi le marqueur placé derrière lui : étape `fire` séparée. `Attack` et `AttackOneRound` cessent après la passe : relancer quand `m_curAction.m_actionID==0` |
| Coup porté par le mauvais personnage, ou jamais porté | L'IA de groupe fait agir Imoen ; le script de Minsc interrompt chaque passe par `StartDialogNoSet` (action 198). `ChangeAIScript("",...)` sur les trois, puis `AttackReevaluate` |
| File vidée juste après `calm` | Scène native déclenchée au tour de script suivant (`ClearAllActions`) : attendre sa variable finale, ex. `Movie01@AR0311=4`, avant `calm` |
| Capture de la scène suivante | L'étape `shot` attend F5 de l'hôte |
| Seed absent de la liste après `MoveToExpansion` | Liste filtrée par campagne ; `startEngine:OnSoAButtonClick(false)` avant `optionsScreen:LoadGame()`. `LoadGame(nom)` hors liste charge une autre partie |
| Panneau de dialogue conservé après rechargement | `Infinity_PopMenu("WORLD_DIALOG")` + `Infinity_PushMenu("WORLD_ACTIONBAR")` |
| Caméra renvoyée en 0,0 | `LeaveAreaLUA` vers la zone courante : utiliser `JumpToPoint` |
| `InitFPrint failed (9)` au lancement par un agent | Sorties redirigées : `CREATE_NEW_CONSOLE` |
| Longues attentes natives | Armer le timer du script : `DreamSolarTimer`, `IllaseraSpawnTimer`, `GithTimer1`, `BodhiHunts` |
| `capsuleopen` en timeout, une capsule jamais ouverte | Le groupe se tenait devant EGG02 : un corps dans le passage bloque `OpenDoor`. Arrivée AR3021 déplacée à (420,1085). Revu deux fois ensuite, cause non établie : `OpenDoor` est redemandé toutes les 2 s (`capsule retry` au journal) ; relance jamais déclenchée depuis, donc non éprouvée |
| `demoncast` en timeout | Ogre en fuite, le lanceur le poursuit : l'ogre est tué avant l'arrivée du Balor |
| Jeu fermé sans trace à la sauvegarde sous LeUI | LeUI place « nouvelle sauvegarde » en tête de `gameSaves.files` : `#gameSaves.files` sort des emplacements valides et le moteur quitte. Utiliser `files[1].slotIndex` quand `eetState` existe |
| Page de sexe jamais vue sous LeUI | LeUI la ferme seule et ouvre `CHARACTER_PORTRAIT` |
| Étape `view` perdue en OH5000 | La scène de mariage vide la file : `fire` sans acquittement |
| Vue qui dérive vers un coin, porte ou œil hors cadre, `media` en timeout | Souris posée au bord de la fenêtre. `still_camera` met `Mouse Scroll Speed` à 0 dans le profil QA avant le lancement |
| Dialogue fermé avant que l'étape le voie | Drapeau `list.reply` levé par la pompe de dialogues |
| `DayNight` juste avant un voyage sépare le groupe | Laisser `calm` entre les deux |
| Retrait WeiDU interminable | `--force-uninstall-list` dans l'ordre d'installation retire et repose tout à chaque composant : `--uninstall` global, ou liste décroissante |
| Chemins Steam dans un clone | `bg2hd/state/*.json` garde le dossier d'installation d'origine : `compat_clone.py` les réécrit, sinon le retrait refuse ou vise un autre jeu |
| Jeu fermé à l'écran-titre sous Infinity UI++ | Échap y quitte le jeu. L'hôte n'envoie Échap que sur un rapport `ui intro` émis par l'appui F10 courant |
| `Debug entry did not open` sous Infinity UI++ | Console reskinnée : second jeu de repères dans `console_visible` |
| `OnDialogReplyClick`, argument nil | Infinity UI++ insère `''` en tête de `worldPlayerDialogChoices` : filtré |
| Plantage à l'ouverture de la carte du monde | `worldMapScreen:StartWorldMap(0)` avant `SelectEngine` |
| Voyage ignoré après l'embuscade AR0602 avec SCS | Groupe immobilisé : `s.clear(x, y)` tue les ennemis et lève l'immobilisation (effet 162) |
| Mod qui pose des questions (`ACTION_READLN`) | `compat_clone.py install … --answers 1 1 1` ; sans réponses, WeiDU boucle |
| Icônes décalées sur la carte du monde d'un mod | La sauvegarde garde l'ancienne WMP : `compat_save_worldmap.py <dossier de sauvegarde> <jeu>` convertit le seed |
| `look`/carte du monde en timeout après capture | Fermer la carte du monde ramène à la carte locale : la fermer aussi |
| `strip` refuse : `Fichier requis absent : steam_appid.txt` | Fichier retiré pour isoler le Cloud Steam. Le remettre pendant `strip`/`restore`, puis le retirer avant de lancer le jeu. Sinon le retrait WeiDU se dit réussi, mais l'étape `Uninstall` de `bg2hd-steam.ps1` a échoué |
| `wmp-trip` en timeout en AR0043 | Embuscade de voyage aléatoire du jeu |
| Variable de script jamais vue | Dans un BCS compilé, `"AR0602MoveScreen"` = zone (6 caractères) + nom : `Global("MoveScreen","AR0602",1)` |

Contraintes EEex : Lua 5.2 sans `io` ni `coroutine` ; `Infinity_DoFile` met la ressource en cache ; une erreur non capturée ouvre une boîte modale. Les scripts natifs créent dans le profil QA leurs sauvegardes automatiques et de début de chapitre. WeiDU : ne jamais appeler `setup-bg2hd.exe` pour extraire (lance l'installateur, réécrit `SETUP-BG2HD.DEBUG`) ; utiliser une copie renommée hors du jeu avec `--log`.

## Circuit et pièges connus

| Étape | Séquence / assertion | Limite connue |
|---|---|---|
| X01 + `ui` | Options BG2 HD, inventaire, carte ; module fiche/livre Imoen/journal ; retour HUD | Menus propres aux mods à adapter |
| X02 + `maps` | AR0300 jour/nuit ; AR1300 Explore, caméra, Bridge01 ouverture/inversion ; AR0413 huile | Pluie des quais non isolée ; pont intégral à approfondir |
| `events` | AR1504 timer `CrushingTrap@AR1504=1`, fermeture/réouverture ; AR3017 Glass01, image 16 ; AR3021 EGG01/02 unlock/open | Diagnostic de rendu ; libération complète de Carston dans la branche `carston` |
| X03 + `combat` | AR1100 (1900,1300) ; katana/bouclier, ogre, sort ; DEMBAL02, SPWI211/SPWI304, FIREBAT, mort `SPRITE_IS_DEADdembal01` | Attendre le vrai global de mort avant départ |
| `equipment` | LEAT01/CLCK01 ; bâton STAF01 slot36, SW1H51/DAGG01 slot35, BOW05/AROW04 slot11, tir `AttackOneRound`, `NumItemsLT`, restauration SHLD08 | Main secondaire peut rester en slot mais masquée. `ARARROW` renderer non observé ; tir prouvé par munition consommée. Armure lourde : autre classe |
| `protections` | SPWI406 + SPWI112 + SPWI321 ; SPWI618 + SPWI112 + SPWI704 ; stat116 et charge opcode201 source SPWI618 = 10→9→0 | Contrôler absence de baisse nette des PV, soins possibles ; vérifier les opcodes modés |
| X04 | TP groupé AR0606 (440,520) ; attendre dialogue initial réel puis `Kill` Kalah ; attendre global mort et vidéo HD 158/158, AR0607, recrutement Aerie, CIRCUSENDED>0 ; TP AR0700 (3000,1614) | Respecter le clip HD cible (~7 s) ; passer les autres intros/chapitres. Attendre apparition puis fermeture du dialogue tardif du soldat avant sauvegarde |
| X05 | `saveScreen:SaveGame` et `loadScreen:LoadGame` par nom ; AR0700, party=3, chapter=1, teleka=1, circus>0 | Slot unique de sortie ; faire de nouvelles sauvegardes pour chaque run |

Dialogues r3 natifs : `worldScreen:StepDialog` / `OnDialogReplyClick` ; réponses Kalah 3/4, recrutement 1/2, Quayle 2/2, soldat 3/3 selon la scène. Si un mod change l'arbre, contrôler acteur et choix effectifs avant adaptation. F8 appelle aussi `chapterScreen:OnDoneButtonClick()` lorsque disponible ; ce chemin reste à qualifier indépendamment.

## Priorités de continuation

- Dépend des mods installés : UI modée (navigation propre), SCS/Tactics (difficulté, comportement), WMP ou zones ajoutées (`s.worldmap` avec leur resref), quêtes D01–D09, items et sorts modifiés. Écrire la branche sur le clone du mod, avec ses ressources réelles.
- Non couvert sur r3 seule : pluie des quais, trace renderer `ARARROW`, son, piège à sorts et renvoi de projectile, A08 Balthazar.
- Pour les mods restants, suivre la [méthode de test](PILOTE_MODS_R3.md#méthode-de-test) : programme écrit, un seul cycle complet au premier essai, puis scènes ciblées, aucun rejeu d'un acquis. Installer en clone dédié, relever composants et version, comparer au même mod sans HD si ambiguïté ; créer des profils compatibles en cas de ressources de quête changées. Actualiser le suivi sur les configurations réellement jouées.

## Références de preuve locales

| Dossier sous `backups/compat-tests/2026-12-23-r3-express/` | Résultat |
|---|---|
| `full-09`, `full-10` | Baseline X01–X05, 44,8 / 43,8 s, démarrage fermé puis jeu ouvert |
| `express-regression-01` | Baseline après extensions, 47,7 s |
| `extended-05` | UI, maps, combat, 72,7 s |
| `equipment-protection-05` | Équipement et protections, 83,4 s |
| `suite-all-03` | 350,9 s, X01–X05 + six modules + 15 branches, démarrage fermé |
| `branches-all-02` | 246,8 s, 15 branches, jeu ouvert |
| `extended-all-01` | 109,0 s, six modules + circuit, slot `Q-EXPRESS-R3-ALL01`, état final party=3/chapter=1/teleka=1/circus=271288 |

Chaque run complet conserve `result.json` (statut, modules, seed, slot, durée, erreur), `full.log`, `renderer.log` (delta), `WeiDU.log`, `X*.png`, `M-*.png`. Les captures nécessitent lecture visuelle pour qualifier l'apparence. Les durées incluent le parcours après création de la fenêtre QA ; démarrage initial du processus en plus.
