# Pilote de compatibilité r3 · trente mods

Banc d'essai de la campagne : cloner, installer, auditer, jouer, comparer. Suivi global : [PLAN_COMPATIBILITE_MODS.md](PLAN_COMPATIBILITE_MODS.md). Moteur de test : [REPRISE_AUTOMATISATION_COMPAT_R3.md](REPRISE_AUTOMATISATION_COMPAT_R3.md).

| Mod | Version | Archive | État |
|---|---|---|---|
| Enhanced Edition Fixpack | Beta 2, composant 0, langue 3 (FR) | Sur disque, SHA-256 vérifié | Joué dans les deux ordres, 3 écarts, [détail](#fixpack-beta-2) |
| BGGO | 3.6, composant 0 | Sur disque, SHA-256 conforme au publié | Joué dans les deux ordres ; **BGGO → r3 plante**, r3 → BGGO jouable avec pertes de HD, [détail](#bggo-36) |
| LeUI | 4.9.1, composant 0 | Sur disque, SHA-256 vérifié | Joué dans les deux ordres ; **r3 → LeUI propre**, [détail](#leui-491) |
| Southern Edge | 6.0, composants 0 et 1, langue 4 (FR) | Sur disque, SHA-256 relevé | **Compatible**, ordre indifférent, [détail](#southern-edge-60) |
| Infinity UI++ | 1.41, composant 0, langue 1 | `2026-12-05-infinity-ui-v141/` | r3 → mod **propre** ; inverse non joué, [détail](#infinity-ui-141) |
| UB, Ascension, Tweaks, SCS, Dungeon Be Gone | 28, 2.1.0, 18, 35.21, 1.7 | `2026-12-05-*`, `2026-12-06-tweaks-v18/` | Clone commun `Content`, mods → EEex → r3 **propre** ; Ascension refuse l'autre ordre, [détail](#mods-de-contenu-groupés) |
| Spell Revisions, Better Spell Visual, Bubb's Spell Menu | 4.21, v1, 5.2 | `2026-12-23-spell-revisions-v421/`, `-better-spell-visuals-v1/`, `-bubb-spell-menu-v52/` | Clone commun `Spells`, r3 → mods **propre**, [détail](#sorts-et-visuels) |
| IWDification, Talents of Faerûn | 11, bêta 15 | `2026-12-23-iwdification-v11/`, `-talents-beta15/` | Clone commun `Classes`, r3 → mods **propre**, [détail](#classes-et-sorts-dicewind-dale) |
| Kelsey, Dark Tidings, Trials of the Luremaster, Quest Pack, Wheels of Prophecy, Rogue Rebalancing, aTweaks, Hidden Gameplay Options | V6, 3.4, 4.4, 3.5, 8.5, 4.92, 4.53, 5.3 | `2026-12-23-<mod>-v*/` | Clone commun `Quests`, r3 → mods **propre**, [détail](#quêtes-monstres-et-options) |
| Tales of the Deep Gardens | 12.97 | `2026-12-23-deep-gardens-v1297/` | Ajouté à `Quests`, r3 → mod **propre**, [détail](#tales-of-the-deep-gardens-1297) |
| Item Revisions, Cosmetic Enhancements, Tactics Remix | v4b10, 1.0.2, 10.0 | `2026-12-23-item-revisions-v4b10/`, `-cosmetic-v102/`, `-tactics-remix-v100/` | Clone commun `Items`, r3 → mods jouable, **un écart BG2 HD** : boucliers d'Item Revisions, [détail](#objets-apparences-et-combats-tactiques) |
| BP-BGT Worldmap | 13.1.1, composants 0, 1, 4 | `2026-12-24-worldmap-v1311/` | r3 → mod **propre** ; **mod → r3 casse la carte du monde**, corrigé pour la r7, [détail](#bp-bgt-worldmap-1311) |
| AI Denoised Areas | v220506, composant 0 | `2026-12-24-ai-denoised-v220506/` | r3 → mod jouable, cartes `AR*` sans HD ; mod → r3 : mod sans effet, [détail](#ai-denoised-areas-v220506) |
| Check the Bodies | 3.0, composants 0 à 3 | `2026-12-24-check-the-bodies-v30/` | r3 → mod **propre**, [détail](#check-the-bodies-30) |

## Méthode de test

Décision utilisateur du 2026-12-23. Notice de référence de la campagne : elle prime sur les autres documents. Principe : **un cycle complet, une seule fois, au premier essai du mod ; ensuite, uniquement des essais ciblés.** Constat sur dix mods : chaque écart portait sur une ressource modifiée par le mod, alors que les 15 branches génériques ont tourné 10 à 14 fois chacune sur les clones.

### 1. Programmer avant de jouer

Installer, lancer `audit`, lire le TP2 et la notice du mod, puis écrire le programme dans la section du mod **avant** d'ouvrir le jeu :

```markdown
**Programme** · <mod version, composants> · ordre <r3 → mod | mod → r3> · clone <Nom>
Cycle complet : <à jouer | fait, run>
| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
**Non joué :** <scène ou domaine> — <raison : non touché | déjà acquis (run) | réglé par les fichiers>
```

- Chaque ligne cite une ressource réellement touchée. Aucune → supprimer la ligne.
- Deux scènes pour la même question → garder la plus courte. Une scène qui répond à plusieurs questions → une seule ligne.
- Question réglée par les fichiers (hash identique, zone absente du mod, plan de carte inchangé) → pas de jeu.
- Le tableau ne liste que ce que le cycle complet ne couvre pas : cartes signalées par l'audit, interaction propre au mod.
- Budget : cycle complet ~6 min, une fois ; puis 1 à 4 scènes ciblées, **3 min au plus** par reprise. Au-delà, écrire pourquoi dans le programme.

### 2. Choisir les scènes

**Premier passage : cycle complet, une fois par clone** (clone groupé : une fois pour tous ses mods). Circuit X01–X05, six modules, 15 branches et scènes du programme, en une commande :

```powershell
python -B releases/BG2-HD-Upscale/tools/compat_express_run.py --game-root <clone>/game --modules ui maps events combat equipment protections --branches all <branches du mod> --evidence <clone>/<run>
```

Cycle interrompu : reprendre à la branche en échec avec les branches restantes (`--stage branches --branches …`), jamais depuis le début. Le cycle est acquis quand chaque scène a réussi une fois, même en plusieurs runs.

**Reprises : ciblées.** Correction, nouvelle version, composant ajouté : jouer seulement ce qui est touché. `--stage title` s'ajoute au premier passage d'un mod d'interface.

| La reprise touche | Jouer | Durée |
|---|---|---|
| `UI.MENU`, images d'interface | `--modules ui`, `--stage title` | ~20 s + 15 s |
| Carte r3 (`WED`, `TIS`, `PVRZ`) | Les cartes signalées par l'audit, jour, nuit et carte locale ; branche dédiée | ~5 s par carte |
| Porte ou pont animé HD (AR1300, AR2800, AR0204, AR2100) | La scène de cette carte : `maps`, `gate`, `lakebridge`, `pit` | 5–17 s |
| Script ou dialogue d'une scène à vidéo ou décor HD | Celle-là seule : `basin`, `adalon`, `shipwreck`, `spellhold`, `carston`, `vines`, `eyes`, `dungeon` | 9–49 s |
| Carte du monde, nouvelles zones | `worldmap` vers la zone du mod, un intérieur | ~20 s |
| Sprites, objets équipés | Un objet ou une créature du mod ; `warrior` ou `equipment` si armure, casque ou arme standard | 7–25 s |
| Sorts, protections, effets visuels | Un sort du mod ; `wards` ou `protections` si ces sorts changent | ≤ 33 s |
| IA, rencontres | Une seule rencontre modifiée | 10–50 s |
| Throne of Bhaal | `tob` | 40 s |
| Quête ou compagnon | Une interaction propre au mod | ≤ 60 s |

**Jamais deux cycles complets sur le même clone.** Nouvelle version de BG2 HD : un cycle complet sur BG2 HD seule ; pour les mods déjà jugés, seulement les scènes que le delta touche.

### 3. Ne pas rejouer

| Acquis | Rejouer seulement si |
|---|---|
| Témoin r3 : `suite-all-03`, `suite-all-02`, `title-ref-02` | Version de BG2 HD, d'EEex ou du jeu changée ; sonde ou scène commune modifiée (cette scène seule) |
| Cycle complet d'un clone | Jamais ; scènes ciblées seulement |
| Couple mod + BG2 HD déjà jugé | Version, composant ou ordre changé ; pour une nouvelle version de BG2 HD, seulement les scènes que son delta touche |
| Scène `OK`, captures lues | Jamais dans le même clone sans modification entre-temps |
| Autre ordre d'installation | L'audit montre une ressource commune **et** les fichiers ne suffisent pas à conclure |
| Combinaison déjà jouée | Ajout d'un mod touchant une ressource commune : jouer cette ressource seule |

- Mods sans ressource commune : un clone partagé, un cycle complet, une scène propre par mod. Séparer seulement en cas d'écart.
- Verdict public : dire « joué groupé » ou « ordre non essayé » quand c'est le cas. Une scène non jouée n'est pas une scène validée.

### 4. En cas d'échec

1. Lire capture, journal et étape bloquée avant de relancer. Classer : script de test, mod, BG2 HD.
2. Corriger, puis rejouer **la seule branche en échec** (`--stage branches --branches <nom>`). Ne pas relancer à l'identique ; seule exception, une fenêtre QA qui a perdu le premier plan.
3. Deux échecs sur la même scène : arrêter de jouer, établir la cause par les fichiers, scripts et variables avant un troisième essai.
4. Vrai écart : un contrôle décisif au plus (témoin déjà acquis, sinon mod sans HD ou autre ordre). Plantage : deux occurrences suffisent.
5. Avertissement de journal sans effet visible : le noter, sans rejouer pour l'attribuer.

### 5. Installations

- Coût dominant : clone ~5 min à deux en parallèle, SCS 902 s, r3 273 s. En arrière-plan ; écrire programmes et branches pendant ce temps.
- r3 → mod : installation seule, sans `rebase`. Mod → r3 seulement si c'est l'ordre à conseiller ou si l'autre est refusé.
- Plusieurs mods avant r3 : `compat_clone.py strip <Nom>`, un `install` par mod, puis `restore <Nom>`. `rebase` = les trois pour un seul mod.
- `--archive` exige un ZIP avec le dossier du mod à la racine : réempaqueter les `.tar.gz` et les archives de source GitHub, noter les deux empreintes.
- Après chaque mod francisé : compter les chaînes hors UTF-8 de `dialog.tlk`. Déjà vu : Dungeon Be Gone, Wheels of Prophecy. Convertir dans le clone, le signaler comme défaut du mod.
- Composant demandé et non proposé par le mod : `components=BAD`, les autres restent installés. Consigner la liste réelle de `WeiDU.log`.
- Après le jeu : lire chaque capture une fois, remplir `Résultat` sous le programme, passer au mod suivant.

## Procédure par mod

[compat_clone.py](../tools/compat_clone.py), depuis la racine du dépôt, jeu QA fermé.

Clones et témoin supprimés le 2026-12-24 : [refaire un témoin](PLAN_COMPATIBILITE_MODS.md#ménage-de-fin-de-campagne) avant `create`.

```powershell
$t = 'releases/BG2-HD-Upscale/tools'
python -B $t/compat_clone.py create <Nom>
python -B $t/compat_clone.py install <Nom> --archive <zip> --tp2 <mod/mod.tp2> --language <n> --components <ids>
python -B $t/compat_clone.py audit <Nom>
python -B $t/compat_express_run.py --game-root backups/compat-tests/r3-mods/<Nom>/game <modules et branches du programme>
python -B $t/compat_express_compare.py <run> --reference backups/compat-tests/2026-12-23-r3-express/suite-all-03 backups/compat-tests/2026-12-23-r3-express/suite-all-02
```

- `install` : r3 → mod. `rebase`, mêmes options, sur un clone neuf : mod → EEex → r3, l'ordre d'un nouvel utilisateur. En choisir un seul, [méthode](#méthode-de-test).
- `create` : ~80 s, 9,7 Go copiés. Liens durs pour les fichiers ≥ 64 Kio de `bg2hd/payload`, `iee-assets`, `data`, `movies`, `music` ; copies réelles pour tout le reste, `override` compris. Titre de fenêtre et profil Documents `BG2EE - BG2HD r3 QA <Nom>`, seed `Q-PROM-2` inclus.
- `rebase` : ~6 min 30 (retrait r3 121 s, retour vanilla, mod, EEex, r3 238 s). Suit le chemin du désinstallateur r3 : `--uninstall` global puis `bg2hd-steam.ps1 -Action RestoreVanilla`.
- `verify` (automatique après chaque installation) : taille et date des fichiers liés du témoin. Un écart = témoin touché, arrêter.
- `audit` : ressources r3 réécrites, tuiles étrangères à la grille ×4, cellules de carte changées, sprites HD supplantés, cartes r3 sorties d'`override` au profit d'un BIF du mod (`LEFT OVERRIDE`). `HD EFFECT` : effet HD dont le BAM vient du mod, avec le nombre d'images de mêmes dimensions que la r3 ; risque à regarder, pas un écart (pixels non comparés). À lire **avant** de jouer : base du [programme](#1-programmer-avant-de-jouer).
- Zone signalée par l'audit : branche dédiée dans [compat-branches-r3.lua](../tools/compat-branches-r3.lua), nom dans `MOD_BRANCHES`. Jouée sur le témoin seulement si la capture laisse un doute. Hors de `--branches all`.
- Mod d'interface : ajouter `--stage title` (jeu fermé avant, ~15 s) : écran-titre, trois campagnes, création de personnage ; référence `2026-12-23-r3-express/title-ref-02`.
- Lire les planches. Une branche `OK` prouve l'état moteur, pas l'image : OH5000 entièrement brouillée est passée `OK`.
- Avertissement nouveau sans effet visible : le noter comme non attribué, sans rejouer.

## Fixpack Beta 2

`lin-eefixpack-Beta_2.zip`, SHA-256 `8EDC6CF401FF9BCF6200A35EE84EB7B8AF35DE99CAC44E6F50074864E791842A`. BG2EE 2.7.3.0 FR, EEex 1.2.0, r3 complète (627 composants). Clones `Fixpack` (r3 → Fixpack) et `Fixpack-first` (Fixpack → EEex → r3) sous `backups/compat-tests/r3-mods/`.

**Parcours :** X01–X05, six modules, 15 branches : OK dans les deux ordres (`Fixpack/r3-then-mod-02` 370,6 s, `Fixpack-first/mod-then-r3-01` 358,8 s), aucun événement HD perdu, sauvegarde et rechargement compris. Installations WeiDU code 0. Témoin intact.

| Écart | r3 → Fixpack | Fixpack → EEex → r3 | Gravité |
|---|---|---|---|
| AR1401, gemme du temple des Ombres (porte `CRYSTAL` fermée) | Mosaïque répétée, 46 tuiles | Correct | Visuel, local |
| OH5000, Cœur Radieux du mariage | Vue de jeu correcte ; **carte locale brouillée** | **Carte entière brouillée** ; corrigé par le [lot OH5000](historique/RELEASES_1.0.0.md#oh5000-et-ee-fixpack) | Bloquant visuel, une zone |
| Sprites HD de dragons, ogres, démons, vampires, vouivres | Rendu natif | Rendu natif | Perte de HD, pas de corruption |

Avec la r3 livrée, aucun ordre n'est propre ; moins mauvais : r3 → Fixpack. **Avec le lot OH5000 : Fixpack → EEex → r3**, AR1401, AR0903 et OH5000 corrects (`Fixpack-first/oh5000-fix-01`), reste la perte de HD des sprites.

- **AR1401** : `bg2_ar1401_lightgem.tph` écrit les 46 tuiles secondaires avec des coordonnées ×64 px vers une page ajoutée (`a140123.pvrz`). La carte r3 lit des tuiles de 256 px. r3 installée après réécrit son TIS.
- **OH5000** : `bg2_radiant_heart.tph` remplace `OH5000.WED` par un index aligné sur `AR0903.TIS`. r3 ne livre pas de WED pour cette carte et repose son `OH5000.TIS`, d'ordre différent : 327 cellules sur 1073 correctes.
- **Correction OH5000** : [lot prêt](historique/RELEASES_1.0.0.md#oh5000-et-ee-fixpack), installée par WeiDU sur les deux clones (composant 2340 seul remplacé). `oh5000-candidate-01` était l'essai manuel préalable.
- **Sprites** : 1838 des 9484 BAM couverts par la HD sont remplacés, 1834 avec un autre découpage de trames (4 `MDKN` identiques). Le renderer refuse la texture (`HD frame texture bind failed`) et garde le BAM du Fixpack. Animations `0x1000/1003/1004`, `0x1100/1102–1104`, `0x1200–1208`, `0x1300`, `0x7F12/7F22/7F30`, `0xA000/A200`. Rendu vu : ogre, dragons rouge et argent, vouivre majeure, vampire ; entiers.
- **Ouverture rapide de la carte locale** : si Fixpack est déjà là, r3 l'écarte d'elle-même pour AR0903 et OH5000 (`keeps its HD map`), cartes locales correctes. Fixpack installé après : AR0903 correcte ; OH5000 garde l'alias `XV5000.TIS` dans l'ordre d'origine alors que Fixpack a renuméroté le plan, **carte locale brouillée** (`localmap-03`, `branches-01`, `oh5000-fix-01`). Rectification du 2026-12-23 : notée correcte à tort auparavant. Non corrigeable à l'installation de r3, qui passe avant.

**Écarts examinés puis écartés** (présents aussi sur le témoin) : teinte bleue de l'héroïne après le combat, liseré bleu du pont AR0204, fuite et poursuite de l'ogre. Avertissement `0x7F09` vu une seule fois, non attribué.

**Non couvert :** composants 1 (bêta) et 2 (textes), autres zones parmi les 91 ARE ajoutés, son, mod seul sans r3, vérification image par image des sprites non cités.

**Reste ouvert :** sprites, nouvelle production HD sur les BAM du Fixpack, chantier séparé. Ordre r3 → Fixpack : AR1401 et carte locale OH5000 non corrigés.

## LeUI 4.9.1

`LeUI/LeUI.tp2`, langue 0 (seule), composant 0, installation 2 s. BG2EE 2.7.3.0 FR, EEex 1.2.0, r3 complète. Clones `LeUI` (r3 → LeUI) et `LeUI-first` (LeUI → EEex → r3).

**Ordre à recommander avec la r3 livrée : BG2 HD, puis LeUI.** Indifférent avec le lot LeUI. Dans les deux ordres, six modules et 15 branches OK, aucun événement HD perdu (`LeUI/r3-then-mod-03`, `LeUI-first/mod-then-r3-01`). Options BG2 HD, inventaire, fiche, livre, journal, cartes, sauvegarde et rechargement utilisables sous LeUI.

| Élément | r3 → LeUI | LeUI → EEex → r3 |
|---|---|---|
| Médaillons de l'écran-titre (`T02`–`T05`) | Corrects | **Décalés** : SoA montre Black Pits, ToB montre SoA, Black Pits montre ToB |
| Boutons du HUD, bas gauche et bas droite | Corrects | **Icônes fausses** : sauvegarde rapide = sélection, sélection = groupe |
| Reste de l'interface | Skin LeUI | Mélange : cases, listes, curseurs et fonds r3 dans LeUI |

- Cause : LeUI et le composant 120 partagent 65 BAM/MOS de mêmes noms, le dernier installé gagne. Le nombre et l'ordre des images diffèrent : `BIGLOGO` 3 → 10 images, `GUILS10` 17 → 18 cycles, `GUIOSW` 3 → 5, `GUICHLNG` 4 → 1, `ROUNDBUT` 3 → 1.
- `UI.MENU` effectif : celui de LeUI, identique dans les deux ordres (SHA-256 `7AB3A04A…`). `PauseClock-Component.tpa` et `MenuBackground-Component.tpa` n'y trouvent pas leurs motifs et ne font rien : horloge de pause 48 images et fond de menu r3 absents sous LeUI, horloge d'origine conservée.
- Avertissement `0x7F09` (`no compatible owner-scoped palette/texture`) : vu avec Fixpack et avec LeUI, sans ressource commune ; intermittent, non attribué à un mod.
- Non couvert : composants 1 (BAM de sorts) et 2 (polices), autres résolutions, création de personnage au-delà du portrait, magasins, EET.
- **Lot prêt** : [interface LeUI](historique/RELEASES_1.0.0.md#interface-leui), les deux ordres deviennent équivalents. Il répare aussi la relance de l'installateur r3, qui échoue sur le composant 120 dès que LeUI est posé après.

## Southern Edge 6.0

`SouthernEdge-v6.0.zip` ([Weasel Mods](https://downloads.weaselmods.net/download/southern-edge/)), 39 934 282 octets, SHA-256 `9FE060ABAD6CCC92C004E1DA7E2D8AAB6170350F3441479A99079D8FBFAB71A8` (relevé, aucun publié). Langue 4 (FR). Composant 0 = quartier ; composant 1 = quartier + correction des sauvegardes existantes. Clones `SouthernEdge` (r3 → mod, composant 1) et `SouthernEdge-first` (mod → EEex → r3, composant 0).

**Compatible, ordre indifférent.** Audit : 335 fichiers nouveaux, 0 ressource r3 réécrite ou manquante. Six modules et 15 branches OK, aucun événement HD perdu (`SouthernEdge/r3-then-mod-01`, `SouthernEdge-first/mod-then-r3-01`). Branche `southernedge` OK dans les deux ordres : Taudis → carte du monde → `L#ND01` jour et nuit, dialogue de Mairo, huit intérieurs et leurs cartes locales, retour AR0700.

- Cartes propres au quartier en résolution d'origine ; intérieurs empruntés au jeu (AR0512, AR2014, AR2015) en HD.
- `L#ND01` ne se choisit pas depuis AR0700 : liens depuis les Taudis et quelques zones voisines.
- Sauvegarde antérieure au mod : la carte du monde est embarquée dans la partie, le composant 1 est nécessaire. Passer de 0 à 1 : retirer 0, puis installer 1.
- Non couvert : quêtes entières, combat final et sa scène, `L#ND11`–`L#ND13`, clic réel sur les portes.

## BGGO 3.6

`baldurs-gate-graphical-overhaul-v3.6.zip` ([dépôt actuel](https://github.com/Spellhold-Studios/Baldurs-Gate-Graphical-Overhaul/releases/tag/v3.6)), 1 459 899 654 octets, SHA-256 `59E01A3DCF48B141FE2E24DC5DF1906C5031CEDF22662B697D13756609D3D635` (conforme au publié). `bggo/bggo.tp2`, langue 0, composant 0. Clones `BGGO` (r3 → BGGO) et `BGGO-first` (BGGO → EEex → r3).

**Ordre à imposer avec la r3 livrée : BG2 HD, puis BGGO.** L'ordre inverse **plante le jeu**. Six modules et 15 branches OK dans les deux ordres (`BGGO/r3-then-mod-03`, `BGGO-first/mod-then-r3-02`) : le parcours commun ne traverse pas les zones fautives, seules les branches `bggo-*` les révèlent.

| Écart | r3 → BGGO | BGGO → EEex → r3 | Gravité |
|---|---|---|---|
| AR6100, OH5400 | Cartes BGGO, stables | **Plantage `0xC0000005` à l'arrivée** : AR6100 3/3, OH5400 1/1 ; témoin OK | Bloquant |
| AR1900N, AR2800N | Cartes BGGO | 987 et 19 cellules renvoient à une tuile absente du TIS r3 ; carrés noirs visibles en AR2800 de nuit | Visuel ; pas de plantage aux vues jouées |
| AR1102, AR1700, AR1900, AR1900N, AR2800N, AR5000, AR5200, AR6100, OH5400 | Remplacées par BGGO, résolution d'origine | HD hors zones ci-dessus | Perte de HD |
| 27 zones, la nuit | Jour HD, nuit BGGO en résolution d'origine | Idem | Perte de HD la nuit |
| AR1300 pont-levis, AR2800 grille, de nuit | Bascule sans animation HD | Idem | Perte de HD |
| AR2806 de nuit, plante parasite | Rectangle clair, non assombri | Idem | Visuel, local |
| AR1102, carte locale | Aspect r3, sol BGGO en jeu | Cohérente | Cosmétique |

- Cause du plantage : BGGO range ses cartes dans ses propres BIF (`data/goAR*.bif`, `goMAIN.bif`) avec des tuiles secondaires d'eau et de porte ajoutées en fin de TIS. La r3 posée ensuite n'écrit que TIS et PVRZ quand sa carte garde le WED d'origine : le WED de BGGO lit alors au-delà du TIS HD (AR6100 35 cellules, OH5400 22). Même famille que OH5000 avec Fixpack.
- Cause des pertes de nuit : BGGO active de vraies cartes de nuit (`AR1300N`…). Le renderer reconnaît une porte par le nom du TIS (`observe_rendered_tile`, `bridge_transition.cpp`) : `AR1300N` ≠ `AR1300`.
- r3 → BGGO : 465 fichiers r3 quittent `override`, déplacés par BGGO, sans réécriture. Relancer l'installateur r3 ensuite n'a pas été essayé : il pourrait recréer l'ordre fautif.
- Carte locale d'OH5400 noire de nuit : identique sur le témoin, non attribuée à BGGO.
- Grille de Suldanessellar (AR2800, `Gate02`) : s'ouvre et se ferme dans les deux ordres. De nuit, animation HD absente (`gate-02`) ; le témoin la joue (`bggo-ref-02`).
- Arrêts dus au test, non à BGGO : vue dérivée par la souris (`eyes`), capsule AR3021 restée fermée une fois dans chaque ordre (`r3-then-mod-02`, `mod-then-r3-01`), passée ensuite.
- Non couvert : autres animations HD de nuit dans les zones à carte de nuit BGGO, BG1 et SoD, EET.

## Infinity UI++ 1.41

`InfinityUI-v1.41.zip` réemballé sans dossier racine, SHA-256 `B1720FDA6D9F6D29F14E825DDA8A3ADE41440DAC268B21888C1CB7888951E43F`. Clone `InfinityUI` (r3 → mod), installation 15 s. Audit : 2163 fichiers nouveaux, 3 réécrits (`GUIBTACT.BAM`, `GUIWDBUT.BAM`, `UI.MENU`).

**Propre dans l'ordre r3 → mod.** Module `ui`, circuit X01–X05, branches `worldmap` et `gate` OK (`r3-then-mod-09`), écran-titre et création de personnage (`title-03`). Ordre inverse non joué ; les deux BAM communs passeraient à la r3.

- `UI.MENU` du mod : aucun ajout r3 (0 occurrence contre 12 sur le témoin), donc ni horloge de pause ni fond de menu r3. Options BG2 HD accessibles.
- Erreurs Lua du mod, sans blocage : `onopen` de `WORLD_DIALOG` (`attempt to index field '?'`), `my__RDR.lua` (touche radar non définie).
- Page Throne of Bhaal de l'écran-titre : visuel de Shadows of Amn dans la capture ; mise en page du mod, non comparée sans r3.
- Plantage `0xC0000005` de `r3-then-mod-06` : dû au test (`SelectEngine(worldMapScreen)` sans `StartWorldMap(0)`), corrigé.

## Mods de contenu groupés

Clone `Content` : UB 28 (2, 3) → Ascension 2.1.0 (0, 1300, 1400) → Tweaks 18 (10, 20, 60, 170, 1210, 2020) → SCS 35.21 (2010, 5900, 6000, 6010, 6030, 6040, 6800, 6810, 8000) → Dungeon Be Gone (0) → EEex → r3. Installations WeiDU code 0, témoin intact.

**Propre.** Audit : 7227 fichiers nouveaux, 0 manquant, 4 communs (`ACTION.IDS`, `OBJECT.IDS`, `AR1504.BCS`, `UI.MENU`). Six modules et 15 branches OK, plus `ub-myara` et `dbg-jasper` ; aucun événement HD perdu sur l'ensemble des passages.

| Passage | Contenu |
|---|---|
| `mod-then-r3-01` | Circuit, six modules, dix branches ; arrêt sur `spellhold` |
| `mod-then-r3-02` | `tob`, `warrior`, `wards`, `ub-myara` |
| `mod-then-r3-03` | `spellhold`, `dungeon` |
| `mod-then-r3-09` | `dbg-jasper` |

- **Ascension après r3 : composant 0 refusé.** `make_blank_bam_copy` (`ascension/lib/sfo_lite.tph:1029`) ne définit `compressed` que si le BAM est `BAMC` ; la r3 livre `SPSUMGTE.bam` en `BAM V1`. Message : `cannot convert compressed or %compressed% to an integer`. 1300 et 1400 s'installent. **Corrigé pour la suite**, [lot SPSUMGTE](historique/RELEASES_1.0.0.md#spsumgte-et-ascension) ; joué r3 corrigée → Ascension sur le clone `InfinityUI` (`r3-then-ascension-01` : `tob`, `summon-gate`). Ce clone contient donc aussi Ascension et le BAM corrigé.
- UB 3 remplace la chasse de Bodhi par trois combats : `AsylumPlot` reste à 41, `J#BodhiHunts` compte. Premier combat joué.
- SCS 8000 renforce l'embuscade d'AR0602 et immobilise le groupe.
- Dungeon Be Gone : archive QA sans exécutable, script audio ni sons, `.tra` français convertis en UTF-8. Déclenché par le test, la réponse du mod pose `FWWheresJassy` sans créer Jasper ; sa propre action `CreateCreatureDoor` est rejouée. Apparition naturelle vue en bêta seulement. Raccourci joué jusqu'à AR0603, effondrement AR0700 par `dungeon`.
- Avertissements `0x6200`, `0x7F09`, `0x7F30` (rendu natif conservé) : non attribués, non rejoués sur témoin.
- Non couvert : chaque mod isolé, r3 → UB/Tweaks/SCS/DBG, Gromnir, Melissan, autres composants.

## Sorts et visuels

Clone `Spells` : r3 → Spell Revisions 4.21 (0, français) → Better Spell Visual v1 (10, dépôt subtledoctor, commit `baf47390`, anglais) → Bubb's Spell Menu Extended 5.2 (0, français). Better Spell Visual exige le marqueur `dvsrv4here.mrk` de Spell Revisions 4 : jamais installable seul. Les deux derniers n'ont pas d'archive publiée : source GitHub réemballée sans son dossier racine. WeiDU code 0, témoin intact.

**Programme** · ordre r3 → mods · clone `Spells`
Cycle complet : fait, runs `r3-then-mod-01` (cartes, événements, interface), `-03` (combat, équipement, globe), `-04` (circuit, 14 branches, `spell-visuals`). `wards` remplacé par `spell-visuals` (Spell Revisions change les opcodes 200/259 en 201)

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Globe mineur : images du mod ou HD d'origine ? | `MINORGLB.BAM`, 9 images sur 12 aux dimensions r3 | `spell-visuals`, 6 captures | Aspect constant | 10 s |
| Protections redessinées visibles ? | `DK*.VVC`, `SPMAGGLO`, `SPSHIELD`, `SPTURNI2` vidés par le mod | `spell-visuals` | Visuels du mod, sans reste HD | 40 s |
| Menu des sorts sur l'interface r3 ? | `B3Spell.menu` | `spell-visuals` | Icônes et cadres corrects | 5 s |

**Non joué :** autre ordre — réglé par les fichiers, la r3 réécrirait les 7 images des mods ; orbe chromatique (`SPCHRORB`, 2 images sur 16 aux dimensions r3) — même mécanisme que le globe ; composants 10 à 70 de Spell Revisions.

**Résultat** · aucun écart BG2 HD. Captures conformes au témoin hors effets redessinés, aucun événement HD perdu sur l'ensemble des runs.

- Globe mineur : image grise du mod sur les 6 captures, pas d'alternance. Le moteur choisit un effet HD par nom, cycle, image et dimensions, sans contrôler le contenu (`effect_animation_x4_registry.cpp`, `resolve_frame`) : 9 images sur 12 risquaient l'image HD d'origine. `MINORGLB` n'apparaît au journal HD ni ici ni sur le témoin : le globe ne passe pas par ce rendu. Le risque reste ouvert pour les autres effets, `SPCHRORB` compris.
- Protections redessinées, charges et retrait (`SPWI701`, `SPWI902` par `SPWI903`) : corrects, sans reste HD.
- Boule de feu : le mod emploie `Y31N053`, présent en HD, au lieu de `FIREBAT`. Attente de `combat` élargie. Le journal n'écrit chaque effet qu'une fois par lancement : reprendre `combat` sur un jeu relancé.
- Module `protections` : non terminé, scène inadaptée. Le Contresort (`SPWI321`) passe par `dvsplthr.pro`, zone `0x50`, « ennemis seulement » ; la scène vise Imoen. Deux échecs (`-03`, `-05`), cause établie par les fichiers. Déviation (`SPWI618`, même opcode 201) non vue.
- Menu de Bubb : ouverture, cadre et fermeture corrects ; vu **sans icône de sort**, Imoen n'ayant rien de mémorisé.

## Classes et sorts d'Icewind Dale

Clone `Classes` : r3 → IWDification 11 (10, 30, 40, 70, 130, français) → Talents of Faerûn bêta 15 (2500, 2510, 20000, 50000, 60200, anglais seulement). Packs IWD posés par IWDification seule : les TP2 s'excluent. WeiDU code 0, témoin intact.

**Programme** · ordre r3 → mods · clone `Classes`
Cycle complet : fait, run `r3-then-mod-01` (six modules, 15 branches) ; `iwd-spells` repris en `-02` et `-03` ; `--stage title` : `title-01`

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Lueurs d'incantation IWD à la place des HD ? | 8 `CG*.BAM`, aucune image aux dimensions r3 | `iwd-spells` | Lueur du mod, taille correcte | 20 s |
| Sorts ajoutés, impact de froid | `SPWI323`, `SPWI128`, `SPWI225`, `COLDH` (pixels identiques au jeu) | `iwd-spells` | Projectile et impact visibles | 20 s |
| Nouvelles formes de druide | `0x7300`, `0x7310`, `0x7201`, `0xE220` | `iwd-spells` | Forme visible, retour naturel | 15 s |
| Menus réécrits | `UI.MENU` | `--stage title` | Pages lisibles | 15 s |

**Non joué :** écran des capacités de haut niveau et choix de sous-race — aucun fichier r3 ; autre ordre — la r3 réécrirait les 8 lueurs.

**Résultat** · aucun écart BG2 HD. Captures conformes au témoin, aucun événement HD perdu, écran-titre et création de personnage identiques.

- Lueurs d'incantation, impacts de froid, trois sorts offensifs, cercle d'os : visibles, dégâts constatés. Les 8 lueurs s'affichent en résolution d'origine du mod.
- Cinq formes puis retour naturel : corrects. Formes prises par un ogre neutre : le groupe de test est immunisé à l'opcode 135 (`IMOENHP1`, mode Histoire).
- Échecs dus à la scène, pas aux mods : `ClearActions` placé avant le sort (`-01`), immunité ci-dessus (`-02`), lame de lune sans effet temporisé (`-03`, lame visible sur `failed.png`). Critère de la lame corrigé, non rejoué.
- `[warning]` `0x7F09` nouveau dans les deux clones : une image, composition HD 30 ms après, sans effet visible.

## Quêtes, monstres et options

Clone `Quests` : r3 → Kelsey V6 (0) → Dark Tidings 3.4 (0, anglais) → Trials of the Luremaster 4.4 (0, 40) → Quest Pack 3.5 (1, 8, 19) → Wheels of Prophecy 8.5 (0) → Rogue Rebalancing 4.92 (0-8, 11, 12) → aTweaks 4.53 (100, 150, 155, 156, 160, 180, 190, 300-302, 310, 315) → Hidden Gameplay Options 5.3 (0). Français quand le mod le propose.

- Textes français de Wheels : 638 chaînes hors UTF-8 (110309–111082), son convertisseur n'agit pas sur ce clone. Converties dans `dialog.tlk` et `dialogf.tlk` du clone (copie `.avant-utf8`). Défaut propre au mod.
- Composants demandés mais refusés par le mod (« does not have a component ») : Quest Pack 22, 25, 26, 29, 30 ; aTweaks 303, 304. Non joués.
- `RR#001` réutilise la carte `AR0020`, `DW#TETH` la carte `AR4000`.

**Programme** · ordre r3 → mods · clone `Quests`
Cycle complet : fait, runs `r3-then-mods-01` (`ui`, `maps`) puis `-02` (reste, 23 branches) ; `dungeon` et `wheels` repris en `-03` ; `--stage title` : `title-01`

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Compagnon ajouté | `AR1000.BCS`, `J#KLSY*` | `kelsey` | Apparition, recrutement, sort | 20 s |
| Île ajoutée, jour et nuit | `AR0314.BCS`, `ACDT01(N)` | `tidings` | Mage présent, carte du mod sans trou | 25 s |
| Château ajouté, effet de même nom que la r3 | `AR1105`, `ID9700`, `MAGICSTN.BAM` | `luremaster` | Hobart présent, carte et effet du mod | 25 s |
| Rencontre et donjon ajoutés | `AR0406.BCS`, `D0AR01` | `questpack` | Prêteur présent, donjon lisible | 20 s |
| Carte r3 reprise par une zone de mod | `DW#TETH`, `AR5500.BCS` | `wheels` | Carte HD, aucun trou | 20 s |
| Carte r3 reprise par une zone de mod | `RR#001` | `rogue` | Carte HD, aucun trou | 10 s |
| Monstres recolorés, porte dimensionnelle | `DEMGLA01`, `SKELWA01`, `DEMBAL02`, `SPDIMNDR.BAM` (audit : cycle 0/20 aux dimensions r3) | `atweaks` | Couleurs du mod sur sprites HD, effet complet | 25 s |
| Menus réécrits | `UI.MENU` | `hidden-options`, `--stage title` | Options ajoutées, pages lisibles | 25 s |

`AR2100.BCS` réécrit : couvert par `pit` du cycle complet.

**Non joué :** déroulement des quêtes, rencontre des Élus de Cyric, capacités de haut niveau — aucun fichier r3 ; autre ordre — un seul ordre par mod.

**Résultat** · aucun écart BG2 HD. Témoin intact (30434 fichiers liés), écran-titre, création de personnage et options lisibles.

- Compagnon, PNJ de quête, `ACDT01` jour et nuit, `ID9700`, `D0AR01`, `RR#001`, `DW#TETH` : affichés sans trou. Sprites HD présents sur ces cartes.
- `ACDT01` et `D0AR01` : tuiles au format palette, dessinées par le moteur en résolution d'origine (avertissement « could not decode 10 », déjà vu avec BGGO).
- aTweaks : glabrezu, combattant squelette, balor et porte dimensionnelle du mod visibles.
- `MAGICSTN` : non visible sur la capture, non rejoué. L'audit ne signale aucune image r3 aux mêmes dimensions.
- `[warning]` `xBR2x composite transient replacement failed` : une ligne, à l'entrée de `D0AR01`, vue seulement dans `-02`. Le code ne l'écrit qu'une fois par lancement ; sprites nets sur les captures suivantes. Cause non établie.
- Échecs dus au banc : fenêtre passée en arrière-plan (`-01`) ; `clear` sans effet sur un duergar en combat, `Kill(Myself)` complété par l'opcode 13 après 60 essais ; l'épilogue `DW#TETH` isole le héros, le critère « groupe arrivé » n'est jamais vrai (`-02`).

### Tales of the Deep Gardens 12.97

Composant 0, français, ajouté en dernier dans `Quests`. Archive : Weasel Mods, 29 941 297 octets, SHA-256 `a9f6c31e…5e23db5a`, aucune empreinte publiée.

**Programme** · ordre r3 → mods · clone `Quests`
Cycle complet : fait pour le clone (`r3-then-mods-01` à `-03`)

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Mage ajouté, jardins et grottes | `AR1000.BCS`, `ARLDV1`, `ARLDV2`, `ARLDV7` | `deepgardens` | Mage présent, cartes du mod sans trou, nuit comprise | 25 s |
| Entrée ajoutée à la carte du monde | `WORLDMAP.WMP` | `worldmap` | Carte HD et voyage inchangés | 20 s |

**Non joué :** collecte et fin de quête, autres zones `ARLDV*` — aucun fichier r3.

**Résultat** · run `deep-gardens-01`, aucun écart BG2 HD, témoin intact, textes français en UTF-8.

- Mage, jardins de jour et de nuit, deux grottes : affichés sans trou.
- Carte du monde HD et voyage corrects. Entrée `ARLDV1` non affichée : la sauvegarde de test, antérieure au mod, garde son ancienne carte (composant 0).

## Objets, apparences et combats tactiques

Clone `Items` : r3 → Item Revisions v4b10 (0, 1030, 1040, 3, 1101, 10, 17, 11, 19, 12, 1091, français) → Cosmetic Enhancements 1.0.2 (0, 3, 5, 14, 17, 18, 20, 21, 22, anglais) → Tactics Remix 10.0 (97, 871, 8, 17, 35, 84, 85, 86, 46, 48, 7001, 7003, 7005, 7013, 7015, 7029, 7025, 101, 103, anglais).

- Item Revisions : l'archive Linux ne contient pas `iconv.exe`, le composant principal s'arrête (« iconv could not be found »). Outil repris de l'archive de Wheels, `item_rev-repack-iconv.zip`. Première tentative désinstallée, audit revenu à 0 fichier changé, puis reprise dans l'ordre ci-dessus.
- 15 textes de magasins et d'armes hors UTF-8 (103604–103635), convertis dans le clone. Défaut du mod.
- Audit : 429 BAM de sprites couverts par la HD fournis par les mods. **314 identiques aux originaux, HD conservée** ; 115 différents, tous d'Item Revisions : boucliers `WQ?D1`–`D3`, `WQ?C5`, silhouettes `WPM*INV`. Planétaires, déva, Terreur sombre : octets identiques.
- Tactics Remix et Cosmetic déplacent des créatures vers de nouveaux numéros d'animation (`0xE002`–`0xE015`, `0xE0D0`, `0xEB10`, `0xE320`) : images du mod, hors HD par construction.

**Programme** · ordre r3 → mods · clone `Items`
Cycle complet : fait, runs `r3-then-mods-01` à `-04` (reprises à la scène en échec)

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Bouclier du mod sur un corps HD | `WQLD1`–`D3`, `WQLC5` | `ir-shields` (+ `equipment`, `warrior` du cycle) | Bouclier à la bonne place, corps entier | 20 s |
| Créatures déplacées vers une animation du mod | `DRAGRED`, `DEMBAL02`, `GOLIRO01`, `SKELWA01`, `UMBHUL01`, `DEMSUC01`, `ELEMEP01`, `JELGRE01` | `tr-creatures` | Créature entière, aucun mélange avec la HD | 40 s |
| Céleste resté HD | `DEVAGOOD` `0x7F3C` | `tr-creatures` | Sprite HD | inclus |

**Non joué :** rencontres tactiques complètes, icônes une par une, écran-titre et création de personnage, autre ordre.

**Résultat** · runs `r3-then-mods-01` à `-04`, `ir-shields-01` à `-03`. Cartes, interface, événements, combat, équipement, protections et 15 branches corrects. **Un écart BG2 HD.**

- **Boucliers d'Item Revisions : le personnage alterne entre HD et rendu d'origine, avec deux dessins de bouclier.** Vu sur Minsc, `SHLD08`, de dos-profil (`ir-shields-03/burst/`). Cause : la composition HD contrôle seulement l'encombrement total du personnage (`creature_sprite_x2.cpp`, `logicalWidth != bounds.logical_width()`), pas chaque couche. Bouclier du mod contenu dans la silhouette → notre bouclier d'origine est dessiné ; sinon → personnage entier en natif, `layered composite skipped`. Exemple : `WQLD2G1` image 199, 20×17 composé, 27×40 dans le mod.
- Fréquence calculée corps + bouclier, sans l'arme (`CHMF4`, `CHFT1`) : 0 à 3,5 % des images de `G1`, 3 à 38 % de `A1`. Petit bouclier le plus touché, grand bouclier le moins. Suivi : [SPRITE-OVERLAY-MOD-001](../../../pipeline/PROBLEMES_A_RESOUDRE.md#sprite-overlay-mod-001--couche-dun-mod-remplacée-par-la-nôtre).
- Créatures déplacées : entières, sans mélange. Le balor, le dragon rouge et le golem de fer perdent donc notre HD au profit des images du mod. Déva : affiché correctement.
- Sphère magenta des projectiles magiques et boule de feu `DTKFIRB` : images de Cosmetic Enhancements, pas un défaut. Scène `combat` : attente de `FIREBAT` remplacée par la capture quand ce mod est là.
- Arrêts dus au banc, pas aux mods : IA du groupe qui poursuit l'ogre (neutralisée) ; Glabrezu invoqué par le balor, resté pendant `protections` (rejoué sans `combat`) ; script de Minsc (neutralisé).

## BP-BGT Worldmap 13.1.1

Composants 0, 1, 4, français (langue 5), grande carte (réponse 1). Clone `Worldmap`. Archive : release GitHub officielle, 292 616 082 octets, SHA-256 `727cc44ecda959f7194db5702b120284369edf10aaa84178b6b20b08b66b2825`, aucune empreinte publiée relevée.

- Audit r3 → mod : 45 fichiers nouveaux, 2 réécrits, `UI.MENU` et `WORLDMAP.MOS` (notre image 1470 × 700 remplacée par celle du mod, 4900 × 3500). Carte du monde HD perdue par construction.
- Audit mod → EEex → r3 : notre `WORLDMAP.MOS` recouvre celle du mod ; `WORLDMAP.WMP` reste celle du mod.
- Une sauvegarde contient sa propre copie de la carte. Le mod ne propose pas son convertisseur sur Enhanced Edition. Seed du banc converti avec [compat_save_worldmap.py](../tools/compat_save_worldmap.py) (45 zones, 33 états gardés) ; original gardé dans `Worldmap/seed-original/`.

**Programme** · r3 → mod, puis mod → r3 · cycle complet : fait, `r3-then-mod-01`

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Image et positions de la carte | `WORLDMAP.MOS`, `.WMP` | `wmp-look`, `worldmap` | Icônes sur leurs lieux | 21 s |
| Voyages hors d'Athkatla | `WORLDMAP.WMP` | `wmp-trip` | Umar puis Trademeet | 5 s |
| Carte de Throne of Bhaal | `WORLDM25.WMP` | `wmp-tob` | Saradush sur la carte du mod | 5 s |
| Partie commencée avant le mod | WMP de `BALDUR.SAV` | `worldmap`, `wmp-look`, seed original | À constater | 21 s |
| Écran-titre | `UI.MENU` | `--stage title` | Inchangé | 15 s |

**Résultat** · un ordre jouable, un ordre à interdire, témoin intact.

- **r3 → mod : propre.** Circuit, six modules, 15 branches, écran-titre et création de personnage corrects. Grande carte du mod nette, icônes en place, voyages Athkatla, Umar, Trademeet et carte ToB corrects. `wmp-look` et `wmp-tob` d'abord en échec : ma scène fermait mal la carte ; corrigée, rejouée OK (`look-01`).
- **mod → r3 : carte du monde cassée.** Notre petite image occupe le coin haut gauche, le reste est vide, les icônes sont hors de l'image (`mod-then-r3-01`). Voyage Promenade ↔ Taudis encore possible. `wmp-trip` : départ correct, arrivée non observée, embuscade aléatoire AR0043 deux fois sur deux.
- **Partie commencée avant le mod** (r3 → mod, `old-save-01`) : image du mod, anciennes positions. Les quartiers d'Athkatla s'affichent au nord-ouest, sur l'encart du Val de Bise. Voyages corrects. Cause dans le mod, présente sans BG2 HD d'après les fichiers, non rejoué sans BG2 HD.
- **Corrigé pour la r7** : `WORLDMAP.MOS` n'est pas posée si la WMP en place n'est pas en 1470 × 700. Composant 120 corrigé réinstallé sur ce clone : `wmp-look`, `worldmap`, `wmp-tob` OK (`mod-then-r7fix-01`). Le clone garde ce TP2 modifié. [Suivi](../../../pipeline/PROBLEMES_A_RESOUDRE.md#worldmap-mod-001--image-hd-posée-sur-la-carte-dun-mod).

## AI Denoised Areas v220506

Composant 0, anglais (langue 0). Clone `Denoised`. Archive : release GitHub officielle (WillScarlettOhara), 455 461 386 octets, SHA-256 `136c97d3e1d7297e68611a79fd1fb6db81b37bc0122ea3f1e70c76978a80f195`, aucune empreinte publiée relevée.

- Audit r3 → mod : 0 fichier nouveau, 2 166 réécrits, soit nos 353 `AR*.TIS` et 1 813 `PVRZ`. Les cartes `OH*` ne sont pas touchées, elles restent en HD.
- Le mod garde nos `WED`. Contrôle des fichiers : aucune case hors du `TIS` du mod, aucune page absente. Nos couches d'eau HD restent posées sur ses cartes ×1.
- Audit mod → EEex → r3 : **0 fichier différent** de r3 seule. BG2 HD recouvre tout le mod.

**Programme** · r3 → mod, puis mod → r3 · cycle complet : fait, `r3-then-mod-01`

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Eau HD sur carte ×1 | `AR*.TIS`, couches d'eau r3 | `denoised-water1` à `-3` (60 cartes) | Eau à sa place, contour propre | 156 s |
| Autres cartes | `AR*.TIS` | `denoised-dry` (26 cartes) | Aucune tuile étrangère | 67 s |
| Nuit et carte locale | `AR*N.TIS` | `bggo-city`, `-wild`, `-elves`, `-tob` | Idem | 112 s |

Plus de 3 min : le mod remplace toutes les cartes `AR*`.

**Résultat** · aucun plantage, aucune tuile brouillée, témoin intact.

- **r3 → mod : jouable, mais toutes les cartes `AR*` perdent la HD** au profit du ×1 débruité. Restent en HD : eau, décors animés, vidéos au sol, créatures, effets, interface. Cycle complet et 86 cartes corrects ; eau vérifiée à taille réelle sur sept cartes.
- `bggo-elves` : attente dépassée sur la carte locale d'AR3000 (`maps-01`), rejouée OK (`maps-02`). Déjà vu sur le clone BGGO : banc, pas mod.
- **mod → r3 : le mod n'a aucun effet.** Fichiers identiques à r3 seule ; module `maps` rejoué (`mod-then-r3-01`) : OK, 46,8 s.
- Conclusion : les deux mods font le même travail. Conseiller BG2 HD seule.
- Non visité : 353 cartes moins celles des scènes ci-dessus ; portes hors scènes communes.

## Check the Bodies 3.0

Composants 0, 1, 2, 3, français (langue 2). Clone `Bodies`. Archive : release GitHub officielle (SpellholdStudios), 306 188 678 octets, SHA-256 `51185f272cc594b82469b1694f8c02a99a091c6cf920da3379c261a0fb36ac59`, aucune empreinte publiée relevée.

- Audit : 4 639 fichiers nouveaux, **0 fichier r3 réécrit**. Aucun sprite ni effet HD remplacé. L'ordre ne change donc rien à nos fichiers ; ordre inverse non joué.
- Zones sur la carte du monde seulement si BP-BGT Worldmap est installé **après** Check the Bodies. Ajouté au clone, puis seed converti (57 zones, carte 8500 × 6300).

**Programme** · r3 → mod · cycle complet : fait, `r3-then-mod-01`

| Question ouverte | Ressource touchée (audit, TP2) | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| 122 zones ajoutées, dont dix sur un décor HD | `AR35*`, `AR36*`, `CB366*` | `ctb-candlekeep`, `-quests`, `-isles`, `-hlondeth`, `-dungeon` | Zone affichée, HD si décor du jeu | 290 s |
| Nuit et carte locale | `AR3530`, `AR3588`, `AR3610` | `ctb-night` | Correct | 21 s |
| Début des corvées de Château-Suif | `AR0602`, variable `ImoenLibrary` | `ctb-chores` | Arrivée AR3501, groupe libre | 17 s |
| Voyage vers une zone du mod | WMP de Worldmap | `ctb-worldmap`, `worldmap`, `wmp-look` | AR3597 atteinte | 24 s |

Plus de 3 min : 122 zones nouvelles.

**Résultat** · aucun écart BG2 HD, témoin intact.

- Cycle complet comparé au témoin : aucune erreur nouvelle, aucun événement HD perdu.
- 122 zones ouvertes sur 122, une vue par zone. Décors du jeu repris (AR3521, 3530, 3531, 3532, 3565, 3566, 3576, 3595, 3596, 3631) en HD ; les autres dans la résolution du mod.
- Corvées : arrivée correcte, groupe libre. Avec Worldmap, carte et voyage vers le ranch (AR3597) corrects.
- **Défauts du mod, pas de BG2 HD :** 486 textes français aux accents cassés (« Ours EnragÃ© ») : `wsetup.tra`, déjà en UTF-8, est converti une seconde fois. Cases sombres dans la caverne AR3582 : identiques avec notre rendu retiré (`native-01`).
- Avertissement `could not decode 10 consecutive tile resources` : cartes au format palette, normal.

**Non joué :** quêtes jusqu'au bout, corvées complètes, combats du mod, nuit des autres zones, partie neuve.

## ZIP r7 · essais avant publication

Demande utilisateur du 2026-12-24. Parcours d'un joueur : jeu vierge (`vanilla.tar`), mods, ZIP r7 extrait, installeur complet appelé comme par la fenêtre, EEex 1.2.0 officiel posé par lui. Outil : [compat_zip_clone.py](../tools/compat_zip_clone.py). Rien n'est lié au jeu Steam.

**Programme** · clone `R7Mixte` · Fixpack (0) → UB (2, 3) → Ascension (0, 1300, 1400) → Tweaks (10, 20, 60, 170, 1210, 2020) → SCS (neuf composants du clone `Content`) → EEex + r7 → Spell Revisions (0) → LeUI (0)
Cycle complet : fait, runs `mixte-01` à `mixte-04`, sans `protections` ni `wards` (scènes inadaptées à Spell Revisions, `spell-visuals` à la place)

| Question ouverte | Ressource touchée | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| Mods avant et après ensemble | `UI.MENU`, sorts, scripts | cycle complet | Aucun événement HD perdu | 6 min |
| Cartes de Fixpack sur la r7 | `AR1401`, `OH5000` | `fixpack-maps` | Cartes entières | 20 s |
| Spell Revisions sur SCS et la r7 | sorts, `*.VVC` | `spell-visuals` | Protections visibles | 40 s |
| UB sous Fixpack | `AR1512`… | `ub-myara` | Myara présente | 20 s |
| LeUI après l'installeur complet | 65 BAM/MOS | `--stage title` | Médaillons corrects | 15 s |

**Programme** · clone `R7Avant` · LeUI (0) → BP-BGT Worldmap (0, 1) → EEex + r7 → Ascension (0, 1300, 1400)
Cycle complet : non, couples déjà jugés ; scènes des correctifs r4 et r7 seulement

| Question ouverte | Ressource touchée | Scène unique | Attendu | Durée |
|---|---|---|---|---|
| LeUI avant : images gardées ? | 65 BAM/MOS | circuit avec `ui`, `--stage title` | HUD et médaillons corrects | 60 s |
| Worldmap avant : carte gardée ? | `WORLDMAP.MOS` | `wmp-look`, `worldmap`, `wmp-tob` | Grande carte, icônes en place | 30 s |
| Ascension après | `SPSUMGTE.BAM` | installation, `tob`, `summon-gate` | Composant 0 installé | 60 s |

**Retrait** · `R7Mixte` en gardant EEex, `R7Avant` en retour vanilla complet · attendu : mods toujours dans `WeiDU.log`, aucun fichier BG2 HD restant, jeu qui démarre.

**Résultat** (2026-12-24) · installation et jeu : **propre**. Retrait : **un défaut bloquant**.

| Essai | Résultat |
|---|---|
| `R7Mixte`, installeur complet | Code 0, EEex compris, 206 s ; Spell Revisions et LeUI posés ensuite, code 0 |
| `R7Mixte`, jeu | Circuit, cinq modules, 13 branches, `fixpack-maps`, `ub-myara`, écran-titre OK (`mixte-01`, `-02`, `-03`, `mixte-title`). `eyes` passe au second essai : le premier tournait pendant une installation WeiDU. `spell-visuals` : captures correctes, arrêt attendu sur le menu de Bubb, absent |
| `R7Mixte`, `tob` | **Bloque sur écran noir** avant le rêve du Solaire : 2 échecs sur 2 avec BG2 HD, 3 sur 4 **sans** BG2 HD (`sans-bg2hd-2` à `-5`). Scripts `AR4000` et `CUT205A` identiques sur les copies où la scène passe. Vient du mélange de mods ou de la scène forcée ; mod non identifié |
| `R7Avant`, LeUI puis r7 | 65 images identiques à l'ordre r7 → LeUI ; circuit avec `ui`, écran-titre OK (`avant-circuit`, `avant-title`) |
| `R7Avant`, Worldmap puis r7 | Grande carte gardée ; `worldmap`, `wmp-look`, `wmp-tob` OK (`avant-branches`, `-2`). Composant 4 non installé, il réécrit l'interface comme LeUI |
| `R7Avant`, Ascension après r7 | Composants 0, 1300, 1400 installés ; `tob`, `summon-gate` OK |
| Installeur relancé par-dessus LeUI | Code 0, 8 s, rien à refaire |
| Retrait `keep-eeex` sur `R7Mixte` | Code 0, 243 s. 114 dialogues intacts, tous les composants des mods présents, aucun fichier dans `iee-assets` ; jeu relancé, sauvegarde rechargée |
| Retrait sur `R7Avant` (Ascension après BG2 HD) | **Échec**, [UNINSTALL-MOD-001](../../../pipeline/PROBLEMES_A_RESOUDRE.md#uninstall-mod-001--retrait-de-bg2-hd-sous-un-mod-installé-après) |

Piège du banc : `tob` avant une autre scène laisse un dialogue de Sarevok ouvert, qui fait échouer `wmp-look` et `wmp-tob`. `Baldur.exe` de `G:\AI\BG2_Vanilla_23534562` n'est plus d'origine (mod Autoroll) : partir de `vanilla.tar`.

**Correctif du retrait rejoué** (2026-12-24, `R7Avant`, [candidat](../manifests/uninstall-later-mods-20261224-v1.json), journaux `r8-rejeu/`)

| Cas | Résultat |
|---|---|
| Blocage provoqué par la r7, puis retrait corrigé | Code 0, 2 s, `Baldur.exe` d'origine |
| Même blocage, puis réinstallation complète | Code 0, 181 s |
| Composant principal perdu, script EEex remis à l'original | `keep-eeex` puis `full-vanilla` : code 0 |
| Ascension retiré puis remis après BG2 HD, retrait `keep-eeex` puis `full-vanilla` | Code 0, 139 s et 36 s ; 15 dialogues intacts, LeUI et Ascension présents, `iee-assets` vide |

Les deux premiers cas : version antérieure du lot. Avec les fichiers du ZIP r8 : blocage → réinstallation (312 s) → Ascension après → `full-vanilla` (189 s), code 0, dialogues intacts ; blocage → retrait seulement sur mini copie du jeu (`test_uninstall_later_mods.py`). Jeu non lancé après ces retraits.
