# Témoin de compatibilité express r3 · 2026-12-23

[Reprise du développement et architecture du pilote](REPRISE_AUTOMATISATION_COMPAT_R3.md). Les sections ci-dessous conservent les essais successifs, du plus récent au plus ancien.

## Non-régression après le pilote Fixpack · 2026-12-23

- `modules-regression-01` : r3 seule, X01–X05 + six modules, 109,2 s, OK, aucun avertissement nouveau. Sondes modifiées : position AR3021, ogre tué avant le Balor.
- `fixpack-branches-ref-01` : branches `fixpack-maps` et `fixpack-sprites` sur r3 seule, 5,0 s et 6,0 s, OK ; référence visuelle du [pilote](PILOTE_MODS_R3.md#fixpack-beta-2).
- Seed `Q-PROM-2` identique à sa copie, fichiers liés du témoin inchangés.

## Branches destructives · 13:14–13:52

Code final, r3 sans mod tiers, deux passages consécutifs :

| Rejeu | Départ | Contenu | Durée | Résultat |
|---|---|---|---:|---|
| `suite-all-03` | Jeu fermé | X01–X05 + six modules + 15 branches | 350,9 s | OK, code retour 0, sauvegarde `Q-EXPRESS-R3-SUITE03` rechargée |
| `branches-all-02` | Jeu ouvert | 15 branches | 246,8 s | OK, code retour 0 |

| Branche | `suite-all-03` (s) | `branches-all-02` (s) |
|---|---:|---:|
| `gate` | 16,9 | 17,1 |
| `worldmap` | 17,7 | 17,8 |
| `basin` | 14,2 | 14,2 |
| `adalon` | 13,5 | 13,5 |
| `shipwreck` | 13,5 | 13,5 |
| `lakebridge` | 4,9 | 5,0 |
| `pit` | 4,6 | 4,6 |
| `vines` | 12,7 | 12,7 |
| `eyes` | 16,2 | 16,2 |
| `carston` | 11,3 | 9,5 |
| `spellhold` | 8,9 | 8,5 |
| `dungeon` | 31,1 | 30,2 |
| `tob` | 40,3 | 39,3 |
| `warrior` | 6,9 | 6,9 |
| `wards` | 32,8 | 32,8 |

- Durées de branche : rechargement du seed compris. Étapes horodatées, réponses de dialogue et films passés dans `result.json` → `branches.<nom>.steps`. [Couverture](PARCOURS_COMPATIBILITE_EXPRESS_R3.md#branches-destructives).
- Vidéos HD jouées jusqu'à leur dernière image : AR2804, AR2102, AR1607, effondrement AR0700. Amorce seule vérifiée : GATE02, pont AR0204, fosse AR2100, VINE 3, parasites, yeux AR2900, mur AR1504 (deux sens). Carston : tuiles brisées natives libérées, puis quête terminée.
- Captures relues sur planche réduite, sans qualification fine du rendu ni du son. Peu exploitables : `B-shipwreck-arrived` (fondu en cours), `B-worldmap-arrived` (carte du monde encore affichée) ; ces arrivées sont prouvées par l'état moteur.
- Comparateur : `suite-all-03` contre `suite-all-02` = aucune régression, 76 captures appariées ; sens inverse = échec `worldmap` retrouvé. Essai sur copie altérée : avertissement de sprite, erreur Lua et deux événements HD retirés tous signalés.
- `express-regression-02` : 44,0 s, OK, sans module ni branche ; passage antérieur à la dernière correction de `worldmap`, qui ne touche pas l'express.
- Échecs intermédiaires corrigés, dossiers conservés : `suite-all-01` (capsules AR3021 lues avant l'ouverture des deux portes : `capsuleopen` attend maintenant les deux `OpenState`), `branches-fix-01` (`warrior`), `suite-all-02` (`worldmap`, scène native d'AR0311). [Causes et solutions](REPRISE_AUTOMATISATION_COMPAT_R3.md#difficultés-résolues).
- Copie QA : `SETUP-BG2HD.DEBUG` écrasé par des extractions WeiDU pendant la conception ; `WeiDU.log`, `override/` et `bg2hd/` inchangés, hors sondes. Qualification des mods tiers : 0/31.

## Équipements, protections et événements supplémentaires · 12:31–12:40

| Rejeu | Modules | Durée | Résultat |
|---|---|---:|---|
| `equipment-protection-05` | `equipment protections` | 83,4 s | OK X01–X05 + modules, sauvegarde `Q-EXPRESS-R3-EQP05` rechargée. |
| `extended-all-01` | `ui maps events combat equipment protections` | 109,0 s | OK X01–X05 + six modules, sauvegarde `Q-EXPRESS-R3-ALL01` rechargée, AR0700 (3000,1614), party=3, chapter=1, teleka=1, circus=271288. |

- Équipement : LEAT01 + CLCK01 actifs ; STAF01 slot36, SW1H51 + DAGG01 slot35, BOW05 + AROW04 sélection munition slot11, `arrows_used=false→true` après tir sur RETHUG02 ; restauration katana + SHLD08. Bâton/arc visibles, main secondaire conservée dans son slot quand rangée. Trace spécifique `ARARROW` non observée, tir prouvé par consommation réelle de munition.
- Protections : globe mineur actif (`ImmuneToSpellLevel` niveau 1), projectile magique, absence de baisse nette de PV, retrait SPWI321. Déviation SPWI618, opcode 201 source SPWI618 `charges=10→9` au projectile SPWI112 puis `charges=0` et stat116=0 après SPWI704. Imoen 57 PV avant/après dans le témoin final.
- Événements : timer natif `CrushingTrap@AR1504=1`, vidéo fermeture 12:38:26.056 puis ouverture 12:38:28.107 ; `CloseDoor("Glass01")`, tuiles brisées AR3017 libérées à l'image16 à 12:38:30.276 ; `Unlock` + `OpenDoor` EGG01/02, renderer AR3021 ouverture 12:38:31.984 et `capsules first=true second=true`. Carston et capsules : diagnostics de l'événement de rendu, quêtes complètes sur checkpoints dédiés. Kalah 158/158 à 12:39:42.026.
- Essai intermédiaire AR2800 depuis Q-PROM-2 : chapitre et cutscene natifs bloquent le parcours court. Grille GATE02 reportée à un checkpoint après introduction de Suldanessellar. F8 inclut la fermeture native d'un menu `CHAPTER` quand le bouton Terminer est disponible ; ce chemin reste à qualifier dans la branche dédiée.
- Preuves : `backups/compat-tests/2026-12-23-r3-express/equipment-protection-05/` et `extended-all-01/` (`result.json`, `full.log`, `renderer.log`, `WeiDU.log`, `M-EQUIPMENT-*`, `M-PROTECTIONS-*`, `M-EVENTS-*`, captures X01–X05), slots `Q-EXPRESS-R3-EQP05/`, `Q-EXPRESS-R3-ALL01/`. Aucun mod tiers testé. Jeu laissé ouvert dans la copie QA.

## Modules étendus · 11:48–11:54

Commande `python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --modules ui maps combat`. Modules indépendants, ordre déterministe, aucun clic de jeu.

| Rejeu | Durée | Résultat |
|---|---:|---|
| `extended-03` | 56,6 s | OK circuit complet + 3 modules. Sauvegarde `Q-EXPRESS-R3-EXT03` rechargée (`circus=270514`). |
| `extended-05` | 72,7 s | OK circuit complet + 3 modules, cadrage et attente de mort corrigés. Sauvegarde `Q-EXPRESS-R3-EXT05` rechargée (`circus=270763`). |

- `ui` : fiche, livre de sorts d'Imoen et journal ouverts puis retour HUD. Captures `M-UI-*`.
- `maps` : AR1300 x3350 y2460, `Explore()` + caméra x3104 y2240. Renderer ouverture de `BRIDGE01` à 11:53:02.020, fermeture en inversion depuis frame 10 à 11:53:02.611. AR0413 x968 y1122, huile et décor visibles. Les déclenchements/inversions sont vérifiés, lecture intégrale du pont réservée au module détaillé. Captures `M-MAPS-*`.
- `combat` : Balor DEMBAL02, sort SPWI211 + SPWI304, renderer FIREBAT, attente du global `SPRITE_IS_DEADdembal01` avant confirmation `demon dead=true`. Capture `M-COMBAT-*` ; rendu pluie visible pendant la scène arène du premier essai. Rendu pluie des quais non isolé.
- Preuves : `backups/compat-tests/2026-12-23-r3-express/extended-03/`, `extended-05/` et sauvegardes correspondantes. Qualification des mods tiers toujours 0/31. [Extensions et branches à concevoir](PARCOURS_COMPATIBILITE_EXPRESS_R3.md#modules-optionnels-exécutables).
- Non-régression `express-regression-01` après les modules : 47,7 s, code retour 0, `modules=[]`, seed de nouveau chargé, TP et état final `circus=270459`, sauvegarde `Q-EXPRESS-R3-REG01` rechargée. Le lanceur écrit automatiquement `result.json`, `WeiDU.log`, `renderer.log` (delta du run), `full.log` et captures. Jeu laissé ouvert dans la copie QA.

## Lanceur intégral à commandes natives · 11:39–11:41

| Rejeu | Départ | Durée pilote | Résultat |
|---|---|---:|---|
| `full-09` | Jeu fermé, démarrage automatique | 44,8 s | OK X01–X05, Kalah 158/158 à 11:39:50, TP AR0607→AR0700, garde 3/3, sauvegarde `Q-EXPRESS-R3-FULL09` rechargée (`circus=270384`). |
| `full-10` | Jeu ouvert, rechargement du seed par nom | 43,8 s | OK X01–X05, Kalah 158/158 à 11:40:59, même TP, garde 3/3, sauvegarde `Q-EXPRESS-R3-FULL10` rechargée (`circus=270388`). |

- Deux exécutions consécutives du même code, code retour 0 ; état final AR0700 (3000,1614), party=3, chapter=1, teleka=1, circus>0. `gear weapon=true shield=true helmet=true` et aucune erreur de pilotage dans `full.log`.
- Preuves : `backups/compat-tests/2026-12-23-r3-express/full-09/`, `full-10/`, sauvegardes `Q-EXPRESS-R3-FULL09/` et `Q-EXPRESS-R3-FULL10/`. Jeu laissé ouvert dans la copie QA.
- Correctifs des essais intermédiaires : poll moteur F8, entrées natives F11/F12, récupération des menus de démarrage résiduels, attente du dialogue initial de Kalah et du dialogue tardif du soldat. Remplacement de la sortie par porte par TP groupé `LeaveAreaLUA` sur décision utilisateur. Les durées ci-dessus couvrent le parcours après création de la fenêtre QA ; démarrage initial du processus en plus.

## Rejeu 04 · 11:10–11:14

- OK `--stage route` exécuté d'une seule invocation, code retour 0, équipement validé au premier contrôle (`weapon=true shield=true helmet=true`), arrivée AR0606 sans course console.
- OK `--stage recruit`, `exit`, `save`, `reload` exécutés séparément avec succès. Transition Kalah 158/158 à 11:12:16. Sauvegarde `Q-EXPRESS-R3-04` rechargée : AR0700 (3000,1614), party=3, chapter=1, teleka=1, circus=270743.
- Preuves `backups/compat-tests/2026-12-23-r3-express/replay-04/` (captures, `route.log`, `recruit.log`, `exit.log`, `save.log`, `reload.log`, `loader.log`, `renderer.log`) et `Q-EXPRESS-R3-04/`. Navigation initiale, déclenchement de Kalah et ouvertures des écrans Sauvegarder/Charger pilotés séparément. Jeu laissé ouvert dans la copie QA.

- BG2EE Steam 2.7.3.0 FR, BG2 HD 1.0.0 r3 décor ×2 splash, EEex 1.2.0, aucun mod tiers dans `WeiDU.log`. Trois passages ingame terminés. Pilote par commandes acquittées et lots d’entrées UI pour dialogues, sortie, sauvegarde/rechargement. Sélection d’arme corrigée au second passage, récupération automatique vérifiée au troisième.
- Copie QA `backups/compat-tests/2026-12-23-r3-express/game`, profil Documents `BG2EE - BG2HD r3 Express QA`. Sauvegarde initiale `Q-PROM-2`, AR0700 (1272,978), chapitre 1, assassin + Imoen, TELEKA=0, CIRCUSENDED=0. Installation Steam et sauvegardes joueur préservées.

| Station | Résultat et preuve |
|---|---|
| X01 | OK. Options BG2 HD, inventaire, carte locale/monde ouverts, HUD rétabli. `bg2hd-options.png`, `inventory.png`, `map.png`, `worldmap.png`. |
| X02 | OK cartes HD, eau, décor et éclairage jour/nuit AR0300 (4008,2850), caméra (4328,3039). Pluie commandée, rendu pluie non confirmé visuellement. `second-pass-v3/X02-*.png`. |
| X03 | OK AR1100 (1880,1326), katana SW1H51 sélectionné, bouclier SHLD08 équipé, HELM01 déposé puis ramassé, `gear weapon=true shield=true helmet=true`. Ogre hostile, protection SPWI408 et projectile SPWI112 lancés ; renderer SPMAGMIS. `second-pass-v3-cont/X03-*.png`. |
| X04 | OK AR0606 → défaite `KalahIllusion` → AR0607, vidéo HD `CUT86A` intégrale (158/158 à 04:19:13, 04:36:50 et 04:44:18), recrutement d'Aerie, sortie native et dialogue soldat. `second-pass-v3-cont/X04-*.png`. |
| X05 | OK sauvegardes `Q-EXPRESS-R3-01`, `Q-EXPRESS-R3-02`, `Q-EXPRESS-R3-03`, rechargements natifs. Second état après rechargement : AR0700 (3000,1614), party=3, chapter=1, teleka=1, circus=273041. Troisième état identique avec circus=270830. `X05-save.png`, `X05-reloaded.png`. |

## Reprise rapide · lanceur intégral (par défaut)

```powershell
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py
```

- Depuis le dépôt ; Python + Pillow. Lancement de la copie QA si fermée, installation de `M_QAEXP.lua` dans son override, sélection SoA et chargement de `Q-PROM-2` par nom. Si déjà ouverte sur le HUD, même rechargement du seed.
- Dossier de preuves `backups/compat-tests/2026-12-23-r3-express/full-AAAAMMJJ-HHMMSS/`, slot unique `Q-EXPRESS-R3-AAAAMMJJ-HHMMSS`. `--evidence <nouveau-dossier>`, `--save-name Q-EXPRESS-R3-…` pour les nommer explicitement.
- Marge 180 ms ; attente active des zones, actions natives acquittées par marqueur script, ouverture/fermeture des menus et dialogues. F8 : poll, F9 : seed, F10 : pilotage menus/dialogues, F11 : étape, F12 : état. Console uniquement pour paramétrage initial et récupération exceptionnelle de sélection d'arme.
- X04 : attendre dialogue initial, défaite par commande, lecture Kalah 158/158, recrutement par API, **TP groupé AR0607 → AR0700 (3000,1614)**, attendre les 3 membres puis le dialogue du soldat. Aucun clic de déplacement ni sortie par porte. Le test détaillé conserve la sortie native comme contrôle spécifique.
- `--stage route` : reprise intermédiaire depuis HUD du seed ; les lots UI `recruit`, `exit`, `save`, `reload` restent disponibles en diagnostic. `exit` utilise également le TP groupé.

## Correctifs de pilotage et preuves

- Téléportations `LeaveAreaLUA` de tous les membres, attente de présence dans la zone, console détectée avant saisie, jetons d'acquittement. AR1100 (1900,1300) évite le rocher ; SHLD08 compatible assassin. `SelectWeaponAbility(SLOT_WEAPON,0)` sélectionne réellement le katana après FillSlot. Le troisième passage valide la récupération automatique et toutes les transitions. Course détectée à l’arrivée au cirque (dialogue verrouillant la console avant acquittement), corrigée dans le pilote par attente passive du journal. Historique : les lots UI étaient initialement joués séparément ; le lanceur intégral ci-dessus les remplace.
- Journaux complets et captures locales sous `backups/compat-tests/2026-12-23-r3-express/` : `first-pass-loader.log`, `first-pass-renderer.log`, `second-pass-loader.log`, `second-pass-renderer.log`, `reference-Weidu.log`, `second-pass-v3/route.log`, `second-pass-v3-cont/route.log`. Les trois sauvegardes finales et le seed y sont copiés ; `replay-03/` et `third-pass-*.log` pour le dernier passage.
- Contrôles UI/visuels et son à compléter selon besoin du mod. Le témoin suffit à comparer les stations effectivement observées. Qualification des mods tiers r3 : 0/31.
