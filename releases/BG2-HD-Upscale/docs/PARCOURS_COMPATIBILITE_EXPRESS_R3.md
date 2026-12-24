# Parcours express de compatibilité · BG2 HD 1.0.0 r3

État : circuit témoin, six modules (109 s) et 15 branches destructives automatisés le 2026-12-23 ; suite complète 350,9 s. [Reprise du développement](REPRISE_AUTOMATISATION_COMPAT_R3.md) · [Résultats](RESULTATS_REFERENCE_COMPAT_R3.md) · [Suivi des 31 mods](PLAN_COMPATIBILITE_MODS.md) · [Parcours complet](PARCOURS_COMPATIBILITE_MODS_R3.md), référence des commandes, checkpoints et scénarios détaillés.

> Un cycle complet au premier essai d'un mod, puis essais ciblés. Choix des scènes, budget et règles de rejeu : [méthode de test](PILOTE_MODS_R3.md#méthode-de-test), qui prime sur ce document. Ci-dessous : catalogue des scènes disponibles.

## 1. Principe

- Un seul circuit continu par configuration, cible **45–60 s automatisé** hors installation et première préparation des sauvegardes. Ajouter 1–3 min pour une scène propre au mod si nécessaire ; estimations à chronométrer.
- Calibrer une fois le témoin r3 ; pour chaque mod, vérifier une configuration principale et sa fonction caractéristique. Ne pas rejouer le témoin ; ordre inverse ou mod seul uniquement si un écart ne se tranche pas par les fichiers.
- Point de départ : `Q-PROM-2` du clone courant, chapitre 1, cirque intact, deux personnages (assassin + Imoen). Équipement du test préparé ; cartes encore inédites dans le SAV quand modifiées.
- Une seule observation par domaine, intégrée à un passage réel. Réutiliser la scène de Kalah pour les menus/dialogues, les sprites et la reprise de contrôle ; le combat pour les équipements, effets et projectiles ; la transition vers une autre carte pour le chargement, l'eau et les décors.

## 2. Circuit commun

| ID | Station et action | Domaines contrôlés | Cible |
|---|---|---|---|
| X01 | Lancer, charger Q-PROM-2 (`AR0700`), ouvrir Échap → Options BG2 HD, inventaire et carte locale/monde, revenir au jeu. | Installation/lancement, HUD, atlas, options EEex, navigation et carte | 1 min |
| X02 | `C:MoveToArea("AR0300")` ; centrer sur quais/eau, zoom et déplacement, jour/nuit ; un état pluie si activable. | Cartes HD, éclairage, eau, décor animé, occlusion, chargement | 1 min |
| X03 | `C:MoveToArea("AR1100")` ; dans un espace libre, équiper l'arme et le bouclier, invoquer une cible, observer combat et lancer une protection + un projectile. | Composition sprites, cadence, silhouettes, équipement, icônes, sorts/projectiles, IA, objets au sol | 2 min |
| X04 | `C:MoveToArea("AR0606")` (ou transfert précis ci-dessous), attendre Kalah et le dialogue initial ; lancer sa défaite, attendre `AR0607`, recruter Aerie, TP groupé `AR0700` (3000,1614), dialogue soldat. | Script, vidéo HD, fondus, son, transition native, dialogue, état de quête, HUD et contrôle | 2–3 min |
| X05 | Sauver dans un nouveau slot, recharger ; vérifier zone, portraits, équipement, quête et réactivité. | Persistance, sortie de cinématique, stabilité finale | 1 min |

### Commandes express

Console `Ctrl+Espace` (Debug Mode actif) ; sélectionner tout le groupe pour les téléportations ; fermer la console et dépauser entre actions. Coordonnées et commandes de référence dans le [parcours complet](PARCOURS_COMPATIBILITE_MODS_R3.md#2-commandes-et-convention-de-preuve).

X02 — quais, attendre la transition de lumière et météo ; une capture par état utile.

```lua
C:MoveToArea("AR0300")
C:Eval('MoveViewPoint([4328.3039],INSTANT)',0)
C:Eval('DayNight(NIGHT)',0)
C:Eval('Weather(RAIN)',0)
C:Eval('Weather(NOWEATHER)',0)
C:Eval('DayNight(NOON)',0)
```

X03 — aire dégagée ; équiper dans l'inventaire, déposer/ramasser un objet. Cible hostile réelle, observer mouvement et impacts pendant quelques secondes. Lancer les sorts via UI ou CLUA.

```lua
C:MoveToArea("AR1100")
for _,r in ipairs({"SW1H51","SHLD08","HELM01"}) do C:CreateItem(r,1) end
C:Eval('FillSlot(SLOT_WEAPON)',0)
C:Eval('FillSlot(SLOT_SHIELD)',0)
C:Eval('SelectWeaponAbility(SLOT_WEAPON,0)',0)
C:CreateCreature("OGRE01")
C:Eval('ForceSpellRES("SPWI408",Player1)',0)
C:Eval('ForceSpellRES("SPWI112",NearestEnemyOf(Myself))',0)
```

Si nécessaire pour le domaine des grosses créatures : utiliser `DEMBAL02` à la place de l'ogre. Si le mod affecte un équipement, une forme ou un sort précis, substituer son resref dans X03. Garder une cible viable, finir le combat et supprimer les effets persistants via reprise de Q-PROM-2 avant X04 si nécessaire.

X04 — variante rapide de transfert groupé depuis [A03 / §2](PARCOURS_COMPATIBILITE_MODS_R3.md#2-commandes-et-convention-de-preuve) vers `AR0606` aux coordonnées `(440,520)` si le point standard gêne ; après dialogue et apparition de Kalah :

```lua
C:Eval('ActionOverride("KalahIllusion",Kill(Myself))',0)
C:GetGlobal("TELEKA","GLOBAL")
C:GetGlobal("CIRCUSENDED","GLOBAL")
```

Attendre `AR0607`, `TELEKA=1` et reprise des dialogues. Recruter Aerie, `CIRCUSENDED>0`, puis `BG2HDQA_Run("exit-test","exit")` (TP groupé `AR0700` 3000,1614). Attendre présence des 3 membres et dialogue du soldat. Vidéo et son jusqu'à la fin, pas d'action automatique en mode cinématique. Si une autre scène remplace X04, conserver la même assertion de transition et de retour du HUD. X05 rechargement du slot créé après cette scène.

## 3. Substitutions par mod

### Modules optionnels exécutables

```powershell
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --modules ui maps events combat equipment protections
```

Sélection indépendante (`--modules maps`, `--modules equipment protections`, etc.). Ordre canonique UI → quais → cartes/événements facultatifs → arène → combat/équipement/protections facultatifs → cirque → sauvegarde. Sans option, cinq stations de la référence express. Positionnements et actions par commandes, marges de 180 ms, progression sur accusés natifs, variables, effets actifs et événements du renderer. Les captures n'impliquent pas une qualification visuelle automatique.

| Module | Couverture ajoutée | Assertions et ressources | Mods prioritaires |
|---|---|---|---|
| `ui` | Fiche du personnage, sélection Imoen, livre profane, journal et retour HUD | Menus `CHARACTER`, `MAGE`, `JOURNAL` ; captures `M-UI-*` | LeUI, Infinity UI++, Reveal Hidden Gameplay Options, Bubb, ToF |
| `maps` | de'Arnise `AR1300` (3350,2460), caméra (3104,2240), deux bascules du pont ; Sphère planaire `AR0413` (975,1121), huile et machines | `OpenState` → `OpenDoor`/`CloseDoor` ; renderer `BRIDGE01 rendered state acquired`, `bridge transition began` dans les deux sens, inversion live ; `Explore()` pour rendre les cartes observables ; captures `M-MAPS-*`. Diagnostic de transition amorcée et inversée, contrôle intégral du clip dans le parcours détaillé. | BGGO, AI Denoised Areas, Fixpack |
| `combat` | Balor `DEMBAL02` (deathvar `dembal01`), flèche acide et boule de feu réelles, mort accélérée | `CreateCreature`, `ForceSpellRES` SPWI211/SPWI304, renderer `FIREBAT`, `Kill`, attente `SPRITE_IS_DEADdembal01>0`, captures `M-COMBAT-*` | SCS, Tactics Remix, aTweaks, Spell Revisions, BSV |
| `equipment` | Assassin du seed : cuir LEAT01, cape CLCK01, bâton STAF01 à deux mains, katana + DAGG01, arc court BOW05 + AROW04, tir sur RETHUG02, retour katana + SHLD08 | `XEquipItem`, `SelectWeaponAbility`, `AttackOneRound`, `NumItemsLT`. Slots sélectionnés 36/35/11 ; sélection de la munition par le moteur en mode arc. Main secondaire conservée en inventaire équipé lorsque masquée par une arme à deux mains. Munitions réellement consommées ; capture d'attaque (trace renderer `ARARROW` non confirmée). | Item Revisions, Tweaks Anthology, EE Cosmetic Enhancements |
| `protections` | Globe mineur SPWI406, projectile magique SPWI112, suppression SPWI321 ; déviation SPWI618, projectile magique, rayon rubis SPWI704 | `ImmuneToSpellLevel`, `EEex_Sprite_GetStat(...,116)`, charges réelles de l'opcode 201 source SPWI618 (10→9→0), PV sans diminution nette après projectile ; attente réelle des effets actifs/supprimés. | Spell Revisions, Better Spell Visuals, SCS |
| `events` | Piège de Spellhold AR1504 (700,320) ; Carston AR3017 (3284,2036) ; capsules AR3021 (724,1012) | Timer `CrushingTrap@AR1504=1` : cycle natif `Wall01/TRAP01` fermeture puis ouverture. `CloseDoor("Glass01")` : libération des tuiles brisées à l'image 16. `Unlock` + `OpenDoor` EGG01/02 : deux états ouverts, renderer `AR3021 bridge transition began: opening`. Carston/capsules sont des diagnostics de rendu, avec les quêtes complètes réservées aux checkpoints. | Fixpack, UB, BGGO, AI Denoised Areas |

### Branches destructives

`--branches all` ou une sélection ; après X05, ou seules avec `--stage branches`. Chaque branche recharge le seed. [Moteur, étapes et ajout d'une branche](REPRISE_AUTOMATISATION_COMPAT_R3.md#moteur-de-branches).

| Branche | Couverture et assertion | Mods prioritaires |
|---|---|---|
| `gate` | AR2800 : chapitre, Elhan, GATE02 refermée puis ouverte en HD | Fixpack, BGGO, AI Denoised Areas |
| `worldmap` | Trajets natifs AR0700 → AR0400 (Gaelan, AR0311) → AR0700 | BP-BGT Worldmap, Southern Edge |
| `basin`, `adalon`, `shipwreck` | Vidéos HD intégrales AR2804, AR2102, AR1607 jusqu'à la dernière image, puis AR2805, AR2402, AR2300 | Fixpack, UB, Ascension |
| `lakebridge`, `pit` | Pont AR0204, fosse AR2100 par leur script natif | BGGO, AI Denoised Areas |
| `vines`, `eyes` | AR2806 VINE 3 + 3 parasites ; AR2900 cinq yeux | BGGO, Ascension |
| `carston`, `spellhold` | Libération complète AR3017 ; Bodhi puis mur AR1504 (A04), `AsylumPlot` 41 → 42 | UB, Quest Pack |
| `dungeon` | Combat AR0602, sortie native, effondrement AR0700 (A01/A02), départ d'Imoen | SCS, Tactics, Fixpack, Dungeon Be Gone |
| `tob` | AR4000, Illasera, poche planaire AR4500 (A07a) | Ascension, Wheels of Prophecy |
| `warrior` | Minsc : harnois, heaume, épée à deux mains, coup porté, épée + écu | Item Revisions, Tweaks, EE Cosmetic Enhancements |
| `wards` | SPPR613, SPWI602 ; SPWI701 et SPWI902 : charge consommée puis retrait SPWI903 | Spell Revisions, Better Spell Visual, SCS |

Branches propres à un mod (`MOD_BRANCHES`), hors de `--branches all` :

| Branche | Contenu |
|---|---|
| `fixpack-maps`, `fixpack-sprites` | Zones et créatures relevées par l'audit du Fixpack |
| `southernedge` | Taudis → carte du monde → `L#ND01`, dialogue, huit intérieurs ; clones Southern Edge seulement |
| `ub-myara` | Kalah mort, Myara remet `U!KBot1` ; clone avec UB 2 seulement |
| `dbg-jasper` | Jasper AR0602, dialogue, sortie AR0603 ; clone avec Dungeon Be Gone seulement |
| `summon-gate` | Porte `SPSUMGTE` au cirque, puis `FINBLANK` (copie vidée par Ascension) : rien ne doit s'afficher |
| `bggo-city`, `bggo-wild`, `bggo-elves`, `bggo-tob` | 28 cartes : jour, nuit, carte locale de nuit |
| `bggo-ar6100`, `bggo-oh5400`, `bggo-ar2806` | Une carte seule, pour isoler un plantage |
| `wmp-look`, `wmp-trip`, `wmp-tob` | Carte du monde d'un mod : vue, voyages Umar et Trademeet, Throne of Bhaal |
| `denoised-water1` à `-3`, `denoised-dry` | 86 cartes `AR*` : 60 avec eau, 26 sans |
| `ctb-candlekeep`, `ctb-quests`, `ctb-isles`, `ctb-hlondeth`, `ctb-dungeon` | 122 zones de Check the Bodies, une vue chacune (`S.visit` : ne s'arrête pas sur un échec) |
| `ctb-night`, `ctb-chores`, `ctb-worldmap` | Nuit et carte locale ; début des corvées ; voyage vers AR3597, avec BP-BGT Worldmap |
| `bggo-bridge`, `bggo-gate` | Pont-levis AR1300 et grille AR2800 en mouvement, de nuit |

### Conception des prochaines extensions

| Module envisagé | Déclencheur court et assertion | Dépendance |
|---|---|---|
| Équipement spécifique | Aptitudes et objets du composant, sur le modèle de `warrior` | Resrefs et effets du composant modé |
| Protections spécifiques | Renvoi de projectile, piège à sorts et protection modée, sur le modèle de `wards` | Identifiants et opcodes réels du mod installé ; cible et lanceur valides |
| Quêtes modées | Branches D01–D09 sélectionnées par mod ; TP ciblé, attente acteur/dialogue/variables, réponse API, contrôle de l'aire finale | Seed spécifique par quête, définition du dialogue et des globals après installation ; pas de substitution aveugle |
| Worldmap modée | `s.worldmap("ARE")` vers la destination du mod et retour ; identité des zones et carte locale | Mod de WMP/extension de zones installé, checkpoint dédié |

Pour une campagne de mods, sélectionner les modules pertinents et ajouter une seule branche spécifique au mod (table ci-dessous). Toute substitution de ressource doit être vérifiée contre la KEY/override active et son résultat interprété selon la variante réellement installée.

Exécuter le circuit X01–X05 avec la substitution indiquée ; les IDs A/D/U/G/E renvoient aux commandes précises du [parcours complet](PARCOURS_COMPATIBILITE_MODS_R3.md). Une seule entrée spécifique ou événement distinct par mod. Les scènes tardives utilisent un checkpoint dédié et remplacent X04.

| Mods | Substitution ou ajout minimal |
|---|---|
| SCS, Tactics Remix | X03 → A01, combat de duergars/Ilyich dans `AR0602`. Vérifier une attaque, un sort ou renfort et un réglage réel de difficulté. Configurations distinctes. |
| Fixpack | X04 → A02 sortie native du donjon et effondrement `AR0700`. X04 Kalah si le composant prioritaire modifie le cirque. |
| Unfinished Business | X04, Kalah + Myara à la Promenade ; `U!KGIRLSPAWN=1`. Si seul #3 installé, substituer A04 chasse de Bodhi, mur `AR1504`. |
| Dungeon Be Gone | X04 → D09, partir de nouvelle partie, Jasper puis sortie du donjon et effondrement. |
| Ascension | X04 → A07a, Illasera réelle puis poche planaire `AR4500`. |
| Wheels of Prophecy | X04 → A08, accès anticipé à Balthazar et départ du monastère. |
| LeUI, Infinity UI++, Reveal Hidden Gameplay Options | X01 : utiliser leur menu propre et modifier une option réellement ajoutée ; X04 et X05 vérifient le retour du HUD et la persistance. |
| Bubb's Spell Menu Extended | X03 : lancer le projectile via le menu Bubb, recherche puis ciblage. |
| The Tweaks Anthology, Item Revisions, EE Cosmetic Enhancements | X03 → U02, choisir une arme modée + bouclier/casque ; équiper, attaquer, vérifier impact et silhouette. |
| Spell Revisions, Better Spell Visual | X03 → U04, une protection modée (`SPWI618`) et un projectile adverse, observer absorption/renvoi ou dissipation selon mod. |
| IWDification, Talents of Faerûn | X03 → U05, un sort IWD (`WIZARD_ICELANCE`) ou une forme réelle + retour ; pour ToF, ouvrir écran propre de feat/kit au niveau approprié. |
| aTweaks | X03 → U05, démon (`DEMBAL02`) ou invocation si le composant la change, observer animation et attaque/gating. |
| Rogue Rebalancing | X04 → D06, depuis checkpoint chapitre 6 après Bodhi, sortie Cimetière → `RR#001` et dialogue/combat. |
| BGGO, BG2EE AI Denoised Areas | X02 → G01, `AR1300` jour/nuit + porte/pont en mouvement si modifiée, conserver les quais pour un recouvrement eau pertinent. |
| BP-BGT Worldmap | X02 : effectuer le trajet réel depuis la WMP, vérifier entrée, carte locale et retour monde. |
| Southern Edge | X02 → D01, destination native WMP `L#ND01`, entrer dans un bâtiment puis retour. |
| Kelsey | X04 → D02, `AR1000` recrutement natif ; ouvrir fiche, écouter une réplique et lancer un sort. |
| Quest Pack | X04 → D07, `AR0406`, acteur de la Couronne de Cuivre + dialogue ou rencontre du composant choisi. |
| Tales of the Deep Gardens | X04 → D03, mage + objets de quête accélérés, transition native vers jardins, un intérieur. |
| Trials of the Luremaster | X04 → D04, Hobart `AR1105` → `ID9700`, dialogue/porte et première créature importée. |
| Dark Tidings | X04 → D05, Thalass/quais → `ACDT01`, fondu, dialogue et décor de l'île. |
| Check the Bodies | X04 → D08, intro Chores/Fast Forward si installé ; sinon nouvelle zone Hlondeth `AR3610` et rencontre native représentative. |
| EET | Installation dédiée ; X02 visite `BG2300` et `BD3000` dans leurs checkpoints respectifs, X04 transition native SoD→SoA depuis checkpoint EET ; X05 sauvegarde EET. Voir E01–E03. |

Pour les substitutions de X02, X03 ou X04, les contrôles génériques de la station s'appliquent aux ressources réellement présentes. Si la scène substituée n'exerce ni vidéo HD ni transition équivalente, jouer Kalah une fois sur la configuration lorsque le mod touche les scripts de scènes ; autrement le résultat exprime la scène effectivement observée. Le parcours express qualifie le périmètre joué.

## 4. Résultat et escalade ciblée

- Une ligne par X01–X05 : OK / BUG / BLOQUÉ / NON DÉCLENCHÉ, durée, composants/version et anomalie. Relever les variables/aires, journaux runtime et captures pertinentes comme prévu dans le parcours complet.
- Quand les cinq stations réussissent, résultat `Qualifié partiellement` pour la sélection et la route express. Consigner ce qui a été réellement exercé dans le [rapport historique et courant](../../../docs/COMPATIBILITE_MODS.md).
- Si défaut : isoler le seul domaine concerné dans le parcours complet, un seul contrôle décisif : mod sans HD, ordre inverse ou composant HD désactivé. Reprendre le checkpoint de la station affectée.
- Automatisation disponible : [sonde Lua](../tools/compat-express-r3.lua), [pilote Python](../tools/compat_express_run.py), [entrées UI](../tools/compat_express_input.py). Commande unique `python -B releases/BG2-HD-Upscale/tools/compat_express_run.py` depuis le dépôt. Menus natifs, actions EEex/CLUA, dialogues par API, téléportations groupées, sauvegarde/rechargement nommés. Marge 180 ms, attente des acquittements et de l’état réellement atteint. Intro passée automatiquement ; conserver les 158 images de la transition HD Kalah (≈7 s). Le parcours complet reste le référentiel d'approfondissement des 31 mods.
