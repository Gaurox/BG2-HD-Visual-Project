# Pilote de compatibilité r3 · quatre mods

Banc d'essai de la campagne : cloner, installer, auditer, jouer, comparer. Suivi global : [PLAN_COMPATIBILITE_MODS.md](PLAN_COMPATIBILITE_MODS.md). Moteur de test : [REPRISE_AUTOMATISATION_COMPAT_R3.md](REPRISE_AUTOMATISATION_COMPAT_R3.md).

| Mod | Version | Archive | État |
|---|---|---|---|
| Enhanced Edition Fixpack | Beta 2, composant 0, langue 3 (FR) | Sur disque, SHA-256 vérifié | Joué dans les deux ordres, 3 écarts, [détail](#fixpack-beta-2) |
| BGGO | 3.6 | À télécharger (accord utilisateur) | [Préparé](#préparation-des-trois-suivants) |
| LeUI | 4.9.1, composant 0 | Sur disque, SHA-256 vérifié | Joué dans les deux ordres ; **r3 → LeUI propre**, [détail](#leui-491) |
| Southern Edge | 6.0 | À télécharger (accord utilisateur) | [Préparé](#préparation-des-trois-suivants) |

## Procédure par mod

[compat_clone.py](../tools/compat_clone.py), depuis la racine du dépôt, jeu QA fermé :

```powershell
$t = 'releases/BG2-HD-Upscale/tools'
python -B $t/compat_clone.py create <Nom>
python -B $t/compat_clone.py install <Nom> --archive <zip> --tp2 <mod/mod.tp2> --language <n> --components <ids>
python -B $t/compat_clone.py audit <Nom>
python -B $t/compat_express_run.py --game-root backups/compat-tests/r3-mods/<Nom>/game --modules ui maps events combat equipment protections --branches all
python -B $t/compat_express_compare.py <run> --reference backups/compat-tests/2026-12-23-r3-express/suite-all-03 backups/compat-tests/2026-12-23-r3-express/suite-all-02
```

- `install` : r3 → mod. `rebase`, mêmes options, sur un clone neuf : mod → EEex → r3, l'ordre d'un nouvel utilisateur. Jouer les deux : les écarts diffèrent.
- `create` : ~80 s, 9,7 Go copiés. Liens durs pour les fichiers ≥ 64 Kio de `bg2hd/payload`, `iee-assets`, `data`, `movies`, `music` ; copies réelles pour tout le reste, `override` compris. Titre de fenêtre et profil Documents `BG2EE - BG2HD r3 QA <Nom>`, seed `Q-PROM-2` inclus.
- `rebase` : ~6 min 30 (retrait r3 121 s, retour vanilla, mod, EEex, r3 238 s). Suit le chemin du désinstallateur r3 : `--uninstall` global puis `bg2hd-steam.ps1 -Action RestoreVanilla`.
- `verify` (automatique après chaque installation) : taille et date des fichiers liés du témoin. Un écart = témoin touché, arrêter.
- `audit` : ressources r3 réécrites, tuiles étrangères à la grille ×4, cellules de carte changées, sprites HD supplantés. À lire **avant** de jouer : il indique les zones à ajouter au parcours.
- Zone signalée par l'audit : branche dédiée dans [compat-branches-r3.lua](../tools/compat-branches-r3.lua), nom dans `MOD_BRANCHES`, jouée aussi sur le témoin. Hors de `--branches all`.
- Mod d'interface : ajouter `--stage title` (jeu fermé avant, ~15 s) : écran-titre, trois campagnes, création de personnage ; référence `2026-12-23-r3-express/title-ref-02`.
- Lire les planches. Une branche `OK` prouve l'état moteur, pas l'image : OH5000 entièrement brouillée est passée `OK`.
- Avertissement nouveau : rejouer le module deux fois sur témoin et clone avant de l'attribuer au mod.

## Fixpack Beta 2

`lin-eefixpack-Beta_2.zip`, SHA-256 `8EDC6CF401FF9BCF6200A35EE84EB7B8AF35DE99CAC44E6F50074864E791842A`. BG2EE 2.7.3.0 FR, EEex 1.2.0, r3 complète (627 composants). Clones `Fixpack` (r3 → Fixpack) et `Fixpack-first` (Fixpack → EEex → r3) sous `backups/compat-tests/r3-mods/`.

**Parcours :** X01–X05, six modules, 15 branches : OK dans les deux ordres (`Fixpack/r3-then-mod-02` 370,6 s, `Fixpack-first/mod-then-r3-01` 358,8 s), aucun événement HD perdu, sauvegarde et rechargement compris. Installations WeiDU code 0. Témoin intact.

| Écart | r3 → Fixpack | Fixpack → EEex → r3 | Gravité |
|---|---|---|---|
| AR1401, gemme du temple des Ombres (porte `CRYSTAL` fermée) | Mosaïque répétée, 46 tuiles | Correct | Visuel, local |
| OH5000, Cœur Radieux du mariage | Vue de jeu correcte ; **carte locale brouillée** | **Carte entière brouillée** ; corrigé par le [lot OH5000](PROCHAINE_RELEASE.md#oh5000-et-ee-fixpack) | Bloquant visuel, une zone |
| Sprites HD de dragons, ogres, démons, vampires, vouivres | Rendu natif | Rendu natif | Perte de HD, pas de corruption |

Avec la r3 livrée, aucun ordre n'est propre ; moins mauvais : r3 → Fixpack. **Avec le lot OH5000 : Fixpack → EEex → r3**, AR1401, AR0903 et OH5000 corrects (`Fixpack-first/oh5000-fix-01`), reste la perte de HD des sprites.

- **AR1401** : `bg2_ar1401_lightgem.tph` écrit les 46 tuiles secondaires avec des coordonnées ×64 px vers une page ajoutée (`a140123.pvrz`). La carte r3 lit des tuiles de 256 px. r3 installée après réécrit son TIS.
- **OH5000** : `bg2_radiant_heart.tph` remplace `OH5000.WED` par un index aligné sur `AR0903.TIS`. r3 ne livre pas de WED pour cette carte et repose son `OH5000.TIS`, d'ordre différent : 327 cellules sur 1073 correctes.
- **Correction OH5000** : [lot prêt](PROCHAINE_RELEASE.md#oh5000-et-ee-fixpack), installée par WeiDU sur les deux clones (composant 2340 seul remplacé). `oh5000-candidate-01` était l'essai manuel préalable.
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
- **Lot prêt** : [interface LeUI](PROCHAINE_RELEASE.md#interface-leui), les deux ordres deviennent équivalents. Il répare aussi la relance de l'installateur r3, qui échoue sur le composant 120 dès que LeUI est posé après.

## Préparation des trois suivants

| | BGGO 3.6 | LeUI 4.9.1 | Southern Edge 6.0 |
|---|---|---|---|
| Source | [Dépôt actuel](https://github.com/Spellhold-Studios/Baldurs-Gate-Graphical-Overhaul/releases/tag/v3.6) ; `SpellholdStudios/BGGOEET` est abandonné | `backups/compat-tests/2026-12-05-leui-v491/` | [Weasel Mods](https://downloads.weaselmods.net/download/southern-edge/) |
| Fichier | `baldurs-gate-graphical-overhaul-v3.6.zip`, 1 459 899 654 octets | `lefreuts-enhanced-ui-bg2ee-skin-4.9.1.zip`, 22 085 252 octets | 37,77 Mo annoncés |
| SHA-256 | `59e01a3dcf48b141fe2e24dc5df1906c5031cedf22662b697d13756609d3d635` (publié) | `65228C300280C194D3AB0540A0A7F380A0A2EAA1ECAD4D6C41A27317D2009676` (vérifié) | À relever |
| TP2, composants | `bggo/bggo.tp2`, `0` (Core) | `LeUI/LeUI.tp2`, `0` ; langue 0 | À lire dans l'archive |
| Risque | WED/TIS/PVRZ/ARE massifs : l'audit décidera des zones à jouer | `UI.MENU`, navigation du pilote, détection de console | Nouvelles ARE et entrées WMP |
| Parcours | Suite + zones signalées, jour/nuit | Module `ui`, station X01, dialogues ; calibrer le pilote | Suite + `s.worldmap("L#ND01")`, retour AR0700 |
| Ordres | Les deux | Les deux | Les deux |
