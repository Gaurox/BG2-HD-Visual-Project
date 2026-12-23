# Reprise agent · pilote de compatibilité r3

État 2026-12-23 : X01–X05 + six modules automatisés et rejoués sur la r3 sans mod tiers. Dernier passage intégral `extended-all-01`, 109,0 s, OK. Qualification tiers 0/31. [Résultats détaillés](RESULTATS_REFERENCE_COMPAT_R3.md) · [express](PARCOURS_COMPATIBILITE_EXPRESS_R3.md) · [matrice et branches détaillées](PARCOURS_COMPATIBILITE_MODS_R3.md) · [suivi](PLAN_COMPATIBILITE_MODS.md).

## Rejouer le témoin

- Windows, Python 3 + Pillow ; copie isolée `backups/compat-tests/2026-12-23-r3-express/game/` (~67 Go), BG2EE 2.7.3.0 + EEex 1.2.0 + BG2 HD 1.0.0 r3 décor ×2. Profil FR `C:\Users\Adrien\Documents\BG2EE - BG2HD r3 Express QA`. Titre `BG2EE - BG2HD r3 Express QA` dans `engine.lua` ; Debug Mode actif. `WeiDU.log` du run = configuration effective.
- Seed `Q-PROM-2`, slot `000000040-Q-PROM-2` ; copie conservée sous `backups/compat-tests/2026-12-23-r3-express/Q-PROM-2/`. AR0700 (1272,978), assassin + Imoen, chapitre 1, TELEKA=0, CIRCUSENDED=0. Rechargement par nom avant chaque run ; conserver le seed. Préparer un nouveau seed pour les configurations qui changent les ressources de quête ou les ARE.
- Fermer uniquement le jeu QA et son InfinityLoader avant remplacement de la sonde. Le lanceur copie automatiquement la source dans `override/M_QAEXP.lua` au démarrage ; jeu déjà ouvert : vérification d'identité des octets, puis rechargement du seed. La fenêtre QA doit être au premier plan ; la garde d'entrée interrompt si Windows refuse le focus.

```powershell
# Depuis la racine du dépôt
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --modules ui maps events combat equipment protections
# Exemple ciblé ; choisir des noms inédits à chaque run
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --modules equipment protections --evidence backups/compat-tests/2026-12-23-r3-express/eqp-next-01 --save-name Q-EXPRESS-R3-EQP-NEXT01
```

`--modules` facultatif, ordre canonique indépendant de l'ordre des arguments. `--stage full` par défaut ; `route/recruit/exit/save/reload` pour diagnostic intermédiaire. `--game-root` accepte un autre clone explicitement titré QA ; éviter deux instances portant ce titre. Dossiers et slots par défaut horodatés. Les copies de jeu, preuves brutes et slots restent locaux sous `backups/compat-tests/`.

## Architecture et points d'extension

| Source | Responsabilité | Repères |
|---|---|---|
| [compat-express-r3.lua](../tools/compat-express-r3.lua) | Sonde EEex, actions moteur et menus natifs | `tick`, `travel`, `allArrived`, `configureModules`, `BG2HDQA_Run`, `BG2HDQA_UI`, `uiTick`, `dialogue` |
| [compat_express_run.py](../tools/compat_express_run.py) | Orchestration, sélection modules, assertions, captures et collecte | `Route`, `hotkey_command`, `expect`, `renderer_expect`, `checked_report`, `run_stage`, `main`, `MODULES`, `REPORT_STEPS` |
| [compat_express_input.py](../tools/compat_express_input.py) | Fenêtre QA unique, focus, clavier Windows, capture Pillow | `game_window`, `activate`, `tap`, `type_text` ; `PostMessageW` sur le HWND QA ; clic uniquement pour récupération du focus sur sa barre de titre |

**Transport :** F9 charge le seed, F10 avance l'automate UI, F11 exécute la prochaine commande du circuit, F12 rapporte l'état, F8 force une interrogation moteur. La console (`Ctrl+Espace`) sert au paramétrage initial `BG2HDQA_UI("inspect", nom_slot, modules_csv)` et à une récupération exceptionnelle de sélection d'arme. Détection console par pixels calibrés sur la fenêtre actuelle ; recalibrage possible pour une UI modée.

**Synchronisation :** `BG2HD_EXPRESS` dans `InfinityLoader-startup.log` : `command`, `queued <token> <commande>`, `done <token>`, `arrived <token> <ARE>`, rapports, `ui`, erreurs. `hotkey_command` vérifie le nom de commande dans le delta du log, puis attend son jeton. `tick()` est appelé par le listener EEex et F8 ; poll interne 100 ms, marge Python 180 ms. Une action mise en file reçoit un marqueur `BG2HDQA_DONE` en LOCALS ; `pending.area` + `allArrived` pour TP groupé ; `pending.global` pour mort ; `pending.check` pour résultat effectif différé. Pour toute animation HD, `renderer_offset` avant déclenchement puis `renderer_expect` sur le delta frais. Certains diagnostics renderer sont dédupliqués.

**Ajouter un module :**

1. Choisir la ressource et le checkpoint dans le [parcours détaillé](PARCOURS_COMPATIBILITE_MODS_R3.md). Vérifier KEY/override effectifs, conditions de quête, acteurs, compatibilité du personnage. Définir résultat natif mesurable et éventuelle trace renderer ; distinguer diagnostic de rendu et événement de quête.
2. Dans Lua, ajouter les branches de commande dans `tick`, avec garde ARE/globals et commandes `EEex_Action_QueueResponseStringOnAIBase` / `EEex_Trigger_EvalConditionalStringAsAIBase`. Utiliser `travel` pour déplacer tous les portraits ; attendre `pending` adapté. Les étapes de lecture seule doivent appartenir aux rapports côté Lua/Python, sans attendre un marqueur d'action inexistant.
3. Ajouter le module dans `configureModules` et `MODULES`, puis la même séquence côté `Route` (ordre strict vérifié par `hotkey_command`). Suivre le modèle `map_module`, `equipment_module`, `protection_module` : attentes par token, rapport le plus récent, assertions spécifiques, captures `M-<MODULE>-*`. Les menus utilisent l'automate F10.
4. Rejouer le module isolé avec `--modules`, puis la sélection complète pertinente. Comparer les journaux et le témoin. En cas de timeout, conserver le dossier et relancer depuis le seed dans un dossier inédit. Corriger la cause et éviter les pauses arbitraires. La progression dépend des actions et états réellement atteints.

## Circuit et pièges connus

| Étape | Séquence / assertion | Limite connue |
|---|---|---|
| X01 + `ui` | Options BG2 HD, inventaire, carte ; module fiche/livre Imoen/journal ; retour HUD | Menus propres aux mods à adapter |
| X02 + `maps` | AR0300 jour/nuit ; AR1300 Explore, caméra, Bridge01 ouverture/inversion ; AR0413 huile | Pluie des quais non isolée ; pont intégral à approfondir |
| `events` | AR1504 timer `CrushingTrap@AR1504=1`, fermeture/réouverture ; AR3017 Glass01, image 16 ; AR3021 EGG01/02 unlock/open | Carston/capsules : diagnostic de rendu ; quête complète encore à concevoir |
| X03 + `combat` | AR1100 (1900,1300) ; katana/bouclier, ogre, sort ; DEMBAL02, SPWI211/SPWI304, FIREBAT, mort `SPRITE_IS_DEADdembal01` | Attendre le vrai global de mort avant départ |
| `equipment` | LEAT01/CLCK01 ; bâton STAF01 slot36, SW1H51/DAGG01 slot35, BOW05/AROW04 slot11, tir `AttackOneRound`, `NumItemsLT`, restauration SHLD08 | Main secondaire peut rester en slot mais masquée. `ARARROW` renderer non observé ; tir prouvé par munition consommée. Armure lourde : autre classe |
| `protections` | SPWI406 + SPWI112 + SPWI321 ; SPWI618 + SPWI112 + SPWI704 ; stat116 et charge opcode201 source SPWI618 = 10→9→0 | Contrôler absence de baisse nette des PV, soins possibles ; vérifier les opcodes modés |
| X04 | TP groupé AR0606 (440,520) ; attendre dialogue initial réel puis `Kill` Kalah ; attendre global mort et vidéo HD 158/158, AR0607, recrutement Aerie, CIRCUSENDED>0 ; TP AR0700 (3000,1614) | Respecter le clip HD cible (~7 s) ; passer les autres intros/chapitres. Attendre apparition puis fermeture du dialogue tardif du soldat avant sauvegarde |
| X05 | `saveScreen:SaveGame` et `loadScreen:LoadGame` par nom ; AR0700, party=3, chapter=1, teleka=1, circus>0 | Slot unique de sortie ; faire de nouvelles sauvegardes pour chaque run |

Dialogues r3 natifs : `worldScreen:StepDialog` / `OnDialogReplyClick` ; réponses Kalah 3/4, recrutement 1/2, Quayle 2/2, soldat 3/3 selon la scène. Si un mod change l'arbre, contrôler acteur et choix effectifs avant adaptation. F8 appelle aussi `chapterScreen:OnDoneButtonClick()` lorsque disponible ; ce chemin reste à qualifier indépendamment.

## Priorités de continuation

- `gate` AR2800, GATE02 : l'essai `events-01` depuis le seed a déclenché chapitre/cutscene et altéré la progression. Créer un checkpoint après introduction de Suldanessellar, tester la grille dans une branche dédiée.
- Équipement lourd et grandes armes : checkpoint guerrier ; protections et projectiles supplémentaires selon le composant (voir [extensions](PARCOURS_COMPATIBILITE_EXPRESS_R3.md#conception-des-prochaines-extensions)).
- Worldmap : trajet natif et retour, mod WMP/extension de zone ; quêtes : checkpoints A/D du parcours détaillé et transitions réelles. UI modée : navigation propre au mod. SCS/Tactics : difficulté, comportement et rencontre effectifs.
- Pour les 31 candidats, sélectionner seulement les modules pertinents et une interaction caractéristique. Installer en clone dédié, relever composants et version, comparer au même mod sans HD si ambiguïté ; créer des profils compatibles en cas de ressources de quête changées. Actualiser le suivi sur les configurations réellement jouées.

## Références de preuve locales

| Dossier sous `backups/compat-tests/2026-12-23-r3-express/` | Résultat |
|---|---|
| `full-09`, `full-10` | Baseline X01–X05, 44,8 / 43,8 s, démarrage fermé puis jeu ouvert |
| `express-regression-01` | Baseline après extensions, 47,7 s |
| `extended-05` | UI, maps, combat, 72,7 s |
| `equipment-protection-05` | Équipement et protections, 83,4 s |
| `extended-all-01` | 109,0 s, six modules + circuit, slot `Q-EXPRESS-R3-ALL01`, état final party=3/chapter=1/teleka=1/circus=271288 |

Chaque run complet conserve `result.json` (statut, modules, seed, slot, durée, erreur), `full.log`, `renderer.log` (delta), `WeiDU.log`, `X*.png`, `M-*.png`. Les captures nécessitent lecture visuelle pour qualifier l'apparence. Les durées incluent le parcours après création de la fenêtre QA ; démarrage initial du processus en plus.
