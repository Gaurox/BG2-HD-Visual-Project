# Pack RIFE 30 fps — créatures non-Character (recette G, cache global par paire)

Producteur : [`produce.py`](produce.py). Inventaire amont :
[`creature-rife-inventory-20261215-v1`](../../../docs/measurements/creature-rife-inventory-20261215-v1/README.md).

## Contrat

- Recette G (`pipeline/scripts/creature_interp_30fps.py`, validée en jeu MGO1/MGLC le 2026-12-14) : RIFE v4.26
  midpoint TensorRT FP16, corps SDF t=0,5, ombre du côté le plus proche en OKLab, couleur = paire `(I, code)` la plus
  proche (KD-tree), recadrage dans la frame native gauche. Fermeture interpolée seulement Icewind WK/SC/SD/TW.
- **Écart unique** : canevas RIFE par paire (carré, union des deux frames + 48 px, multiple de 64, min 128,
  320 → 384), comme le pack Character, au lieu d'un canevas par animation. Clé de cache =
  `style (palette BAM + profil + fraction) + frame HD gauche + frame HD droite` (48 octets).
- Frames identiques : pas d'intercalée (natif), au lieu d'une copie recolorée.
- Cycles pointant hors de la table de frames : laissés natifs.
- Périmètre par défaut : owners 2, 3, 7–15. Refusés : 1 (pack Character), 4/5 (assembler les morceaux d'abord),
  6 (PNJ Character, producteur non décidé), Solar/Deva `0x7F3B/0x7F3C`. Shards déjà en 30 fps ignorés ; shard
  partagé avec une animation exclue ignoré.
- Moteurs TensorRT partagés : `.work/creature-rife-monster-pack-20261215-v1/engines/`, construits à la première
  taille rencontrée (~30–60 s chacun).

## Commandes

```powershell
$env:PYTHONPATH=".work/rife-trt-20261214-deps;pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/produce.py plan      # lecture seule
py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/produce.py pairs     # reprise possible
py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/produce.py sheets
py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/produce.py catalog
py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/produce.py status
```

Options : `--run DIR`, `--catalog FILE`, `--shards DIR`, `--animations 0x..`, `--limit N` (pairs).

## Production complète (nuit du 2026-12-15) — installée sur Steam dev, validé en jeu par l'utilisateur le 2026-12-15

| Étape | Résultat |
|---|---|
| Plan | 2 391 shards (57 sans paire, 33 déjà en 30 fps : MGO1/MGLC), 227 animations, **163 064 paires uniques**, 341 569 slots, 11,39 Gpx |
| Paires | 160 813 intercalées + 2 251 vides (natif gardé), 38,6 min (RTX 5090, 9 moteurs 128→704) |
| Feuilles | 2 363 écrites + 28 sans ajout, 23 min, 0 alerte de taille |
| Catalogue | **`1448BA968BF05D6B8FF72C86EDCBFA29A33344CBE3EC987F4F11C4FE300814EF`**, parent `7A981B13…` |
| Sonde (DLL source `3E13264B…`) | **1 009 356 slots natifs, 336 978 intercalées vérifiés** (sur `probe-assets/` puis sur l'installation). 2 410 slots natifs invalides (cycles vanilla pointant hors table, index 65535) exclus de l'oracle : `probe-oracle-valid.txt` |
| Installation | `install.py install` : 2 363 feuilles ajoutées, 11 967 présentes, DLL et INI inchangés. Reçu `.work/creature-rife-monster-pack-20261215-v1/steam-dev-transactions/20261215T010909583492Z-3bc6c8e2/` |
| Lancement de contrôle | catalogue accepté au démarrage (331 animations, 14 330 composants, 3 820 470 frames), aucune erreur ; jeu refermé |

Retour arrière (jeu fermé) : `py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/install.py restore`
→ catalogue `7A981B13…`, feuilles ajoutées retirées.

Points ouverts :
- Owner 11 (`0xA000` wyverne, `0xA100` charognard, 1 autre) : aucune ligne « native owner 11 scope prepared » dans
  aucun journal, avant comme après ce pack. Ces créatures ne passent probablement ni en HD ni en 30 fps ; à vérifier.
- Owner 6, Doom Guard, Solar/Deva : sections ci-dessous ; owners 4/5 : recette multipart. Toutes les créatures agrandies sont interpolées.
- 38 animations du lot sans CRE connu ([`cre-by-animation.json`](../../../docs/measurements/creature-rife-inventory-20261215-v1/cre-by-animation.json)).

## QA en jeu proposée

Depuis AR0602 (`C:MoveToArea("AR0602")`), `C:CreateCreature("<CRE>")` puis observer marche, attaque, sort, mort.
Comparer avec `EnableCreatureSpriteInterpolation = false` si un doute.

| Animation | Créature | CRE |
|---|---|---|
| 0x7F00 | Troll | `DATROLL` |
| 0x7F05 | Djinn | `GENDJI01` |
| 0x7F02 | Spectateur (grand canevas) | `BEHOLD01` |
| 0x7310 | Élémentaire de feu | `ELFIR01` |
| 0x7F27 | Drow | `DROW01` |
| 0x7F3E | Géant du feu (plus grosse feuille) | `GIAFIR01` |
| 0x7F10 | Rakshasa | `FIRRAK01` |
| 0x7F0C | Kuo-toa | `ELEKUO01` |
| 0x7F40 | Mini-golem | `OHBGOL03` |
| 0xE0F0 | Golem de glace (boucles Icewind) | `GOLICE01` |
| 0xEB10 | Guerrier squelette (Icewind) | `AR18SKEL` |
| 0xE500 | Homme-lézard élite (Icewind) | `BAZLIZ01` |
| 0xED00 | Yuan-ti (Icewind) | `ICYUAN01` |
| 0x7E00 | Loup-garou (owner 7) | `C6WERE1` |
| 0x7202 | Ours des cavernes (owner 7) | `BEARCA01` |
| 0x8000 | Gnoll (owner 8) | `DAGNOLL` |
| 0x2200 | Ogre mage (owner 8) | `IOGREMAG` |
| 0x3000 | Ankheg (owner 9) | `ANKHEG01` |
| 0xA100 | Charognard (owner 11, voir point ouvert) | `CARCRA01` |
| 0xC910 | Paysanne (owner 12) | `AMFEM01` |
| 0x4100 | Paysan assis (owner 14) | `AMSEAT01` |
| 0xD200 | Vautour (owner 15) | `VULTURE` |

## Vérifications

- **Non-régression MGO1 + MGLC** (`.work/creature-rife-monster-pack-regress-20261215`, catalogue de base
  `886F2F62…`) contre le run RIFE validé en jeu `B9C5115E…` : mêmes 2 464 paires / 3 121 slots que l'inventaire ;
  silhouette IoU moyenne 0,9935 (p5 0,949) ; ΔE OKLab moyen du corps 0,016 (p95 0,045, max 0,19 sur transitions
  rapides) ; 1 029 slots à frames identiques restent natifs (le run validé y mettait une copie). Pas identique à
  l'octet (canevas par paire) : QA en jeu requise.
- **Lot neuf** `0x7F40` + `0xE0F0` (`.work/creature-rife-monster-pack-pilot-20261215`) : 2 160 paires en 27 s
  (7,5 Mpx/s), 33 feuilles en 16 s, catalogue scellé `4C773381…` relu ; fermeture interpolée sur les 32 cycles
  Icewind WK/SC/SD/TW et nulle part ailleurs. Non installé.
- Sonde du lot pilote (DLL `3E13264B…`) : 11 053 slots natifs, 2 817 intercalées vérifiés.

## Images tenues deux slots (option `--holds`, 2026-12-15) — troll installé, QA à faire

Constat utilisateur : troll à ~15 fps au repos, 30 fps en attaque. Cause : cycles où chaque image native est tenue
2 slots (`10,10,11,11…`, repos MTROG1/MTROG12 séq. 18) ; la recette n'intercale qu'entre images différentes, donc
une intercalée pour deux slots. Pack : 8 608 cycles / 156 animations, 161 557 slots tenus (tenues de 2 : 46 434 ;
tenues ≥ 3 = pauses, laissées telles quelles).

Traitement d'une tenue F,F → G (slots s, s+1) : table[s] = t 0,25 ; natif[s+1] = copie du milieu t 0,5 ;
table[s+1] = t 0,75. Quarts = milieu RIFE de (F, milieu) et (milieu, G), corps SDF pondéré à t. Les copies sont
écrites avant les frames de table : `firstInterpolatedFrame` ne les compte pas comme intercalées (pas de décalage de
demi-pas en marche). Conséquence : avec `EnableCreatureSpriteInterpolation = false`, le slot s+1 montre le milieu au
lieu de F. Clés de cache des quarts = clé de paire + `0x01` / `0x03` ; le cache du pack est partagé (`--cache`).

Lot troll (`0x7F00` + `0xE0B0` qui partage 20 feuilles) : `.work/creature-rife-monster-pack-holds-troll-20261215`,
343 tenues, 362 quarts calculés en 6 s ; catalogue **`8ED34AF5…`** (= `1448BA96…` + 3 feuilles), sonde 11 609 slots /
4 729 intercalées ; planche `troll-idle-quarters.png`. Installé sur Steam dev par
`install.py install --run <lot> --parent 1448BA96…` ; retour : `install.py restore --run <lot>` (avant tout retour du
pack). Si validé : relancer tout le pack avec `--holds` (≈ 92 000 quarts).

```powershell
$R=".work/creature-rife-monster-pack-holds-troll-20261215"; $M=".work/creature-rife-monster-pack-20261215-v1"
produce.py plan --run $R --catalog $R/parent-7A981B13.catalog --cache $M/pair-cache.sqlite --holds --animations 0x7F00 0xE0B0
produce.py pairs|sheets --run $R --catalog $R/parent-7A981B13.catalog --cache $M/pair-cache.sqlite
produce.py catalog ... --base-catalog <catalogue installé>
```

### Généralisation (2026-12-15) — installé sur Steam dev, validé en jeu par l'utilisateur le 2026-12-15

Demande utilisateur après validation du troll : appliquer les tenues de 2 à tous les sprites traités (monstres + 78
Character). Lot monstres `.work/creature-rife-monster-pack-holds-all-20261215` (`plan --holds` sur le parent
`7A981B13…`, cache du pack partagé) : 2 391 feuilles, 20 881 tenues planifiées, 12 618 calculs de quarts en 93 s,
catalogue intermédiaire `8D96058B…` (base `8ED34AF5…`, 2 363 feuilles reconstruites). Personnages :
`character-rife-pack-20261215-v1/holds.py` (voir son README). Catalogue final **`96339626EE094C0B…`**.

- Limite x2 de 128 Mio d'index décodé par feuille (writer et DLL) : les tenues qui la dépasseraient sont écartées
  (`holds_dropped_index_limit`, budget 98 %, majorant natives + milieux). Monstres : 2 357 écartées sur la reprise
  (le premier passage, 741 feuilles, n'a pas gardé ses compteurs) ; 31 tenues sans milieu (transition native).
- Sonde : 3 351 369 slots vérifiés en 8 morceaux de 450 000. Un passage unique (et une fois le morceau 00) a échoué
  par intermittence (`native unresolved` sur une feuille qui passe seule et au repassage) : course probable avec la
  validation de fond `background-on-demand` de la DLL ; en jeu, un refus ponctuel rend le sprite natif. À instruire si
  un clignotement est vu en jeu.
- Installation : lot fusionné `.work/holds-all-install-20261215` (feuilles liées des deux runs + catalogue final),
  `install.py install --run .work/holds-all-install-20261215 --parent 8ED34AF5…` : 1 574 feuilles ajoutées. Sonde sur
  le dossier installé (morceaux 00 et 06) et lancement de contrôle OK (4 528 297 frames, aucune erreur).
- Retour arrière, jeu fermé, dans l'ordre : `install.py restore --run .work/holds-all-install-20261215` (→ `8ED34AF5…`),
  puis le lot troll, puis le pack.

## Owner 6 (PNJ type Character 0x6400–0x6404), 2026-12-16 — installé sur Steam dev, QA en jeu à faire

Même producteur, sélection explicite (owner 6 accepté par `--animations`), tenues ¼ ½ ¾ :

```powershell
$cat="G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition/iee-assets/creature-sprites/CreatureSprites-XN.catalog"
$r=".work/creature-rife-owner6-20261216-v1"
py -3.11 -B $pack plan --run $r --catalog $cat --animations 0x6400 0x6401 0x6402 0x6403 0x6404 --holds
py -3.11 -B $pack pairs --run $r --catalog $cat; py -3.11 -B $pack sheets --run $r --catalog $cat; py -3.11 -B $pack catalog --run $r --catalog $cat
py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/install.py install --run $r --parent EDF4173C…
```

| Étape | Résultat |
|---|---|
| Plan | 1 044 feuilles : 1 001 à faire, 43 sans paire ; 31 890 paires, 7 718 tenues (3,4 s) |
| Boucliers `CSHD*`/`SSHD*` (48 feuilles kind 0) | palette absente de l'index xBR : `creature_interp_30fps.Palettes.game_bam` lit le BAM vanilla (override puis KEY/BIF), seulement si son SHA-256 est la source de la feuille |
| Paires | 31 890 en 98 s |
| Feuilles | 922 écrites, 79 sans ajout ; 7 262 tenues appliquées, 456 sans milieu |
| Catalogue | **`BD32DD5CEAAD72717F0011DA0D10745EF813AA37441FD6130C6E450B9E60E3D7`** (parent `EDF4173C…`) |
| Sonde | 162 616 slots / 71 797 intercalées, sur le run puis sur le dossier installé |

- Oracle : les slots natifs `0xFFFF` (« pas de frame » BAM, 10 094 lignes ici) ne sont plus écrits ; la sonde ne peut pas les résoudre.
  Aucune intercalée n'y était posée.
- Planches `.work/creature-rife-owner6-20261216-v1/strip-{USAR1G1,UDRZ1G1,CMNK1CA,MSKL1G1}.png` : couleurs et silhouettes cohérentes.
- Contrôle sans lancer le jeu : sonde sur `iee-assets/creature-sprites` installé (évite de tuer le jeu, cf. alerte Steam Cloud du 2026-12-16).
- Retour : `install.py restore --run .work/creature-rife-owner6-20261216-v1` (→ `EDF4173C…`).

## Doom Guard 0x6405/0x6406 (feuilles V9 SDF), 2026-12-16 — installé sur Steam dev, QA en jeu à faire

Corps `MDGU1*` natif transparent (V7) ; le visible = 952 calques équipement/bouclier `WPM*`/`CSHD*` en **V9**
(V7 + par frame un plan SDF u8 et un plan matière u32, pad 6 ; [production 2026-10-04](../../../docs/measurements/q3m-doom-guard-sdf-ingame-x2-20261004-v1/README.md)).

- `palette_compact_registry.compact/expand` gèrent le V9 (en-têtes SDF dans les métadonnées, plans après index/fraction,
  ordre lu par la DLL). Aller-retour des 952 feuilles installées : **952/952 identiques octet pour octet**.
- Producteur : `read_shard` garde `leaf_version` ; `sheets` réécrit en V9 et calcule S/M des frames ajoutées avec la
  recette figée `docs/measurements/q3m-ankheg-sdf-offline-x2-20261004-v1/sdf_trial.py` (`reconstruct`, champ −4 si
  vide) + `sprite_sdf_registry.planes`. Frames natives : S/M d'origine conservés. Recalcul sur natives : 169/231 identiques,
  62 diffèrent de 1–8 px d'une unité de distance (SciPy 1.16.3 vs octobre ; recette inchangée depuis `552254c3b`).

| Étape | Résultat |
|---|---|
| Plan `--animations 0x6405 0x6406 --holds` | 974 feuilles : 911 à faire, 63 sans paire ; 24 956 paires, 6 451 tenues |
| Paires | 74 s |
| Feuilles | 831 écrites, 80 sans ajout ; 5 995 tenues appliquées, 456 sans milieu (224 s, SDF compris) |
| Catalogue | **`BF470682FDF025F6C35404B90DEE773BD011F5781FCFD2317323F504C4CE4E7B`** (parent `BD32DD5C…`) |
| Sonde | 144 530 slots / 61 311 intercalées, sur le run puis le dossier installé ; owner 6 re-sondé OK |

CRE de test `QCOL6405`/`QCOL6406` copiés dans `override` (`RUN/qa-cre-installed.txt`). Retour :
`install.py restore --run .work/creature-rife-doomguard-20261216-v1` (→ `BD32DD5C…`), puis retirer les CRE listés.

## Solar/Deva 0x7F3B/0x7F3C, 2026-12-16 — installé sur Steam dev, QA en jeu à faire

Réserve levée : les deux IDs sont dans le périmètre Q3m accepté en jeu le 2026-10-07
([`accepted-monster-asset-scope.csv`](../../../docs/measurements/q3m-sprites-final-accepted-x2-20261007-v1/accepted-monster-asset-scope.csv),
17 feuilles chacun) ; demande utilisateur du 2026-12-16. `plan --include-reserved` les accepte dans `--animations`.

| Étape | Résultat |
|---|---|
| Plan | 34 feuilles kind 0, 8 254 paires, 332 tenues (canevas jusqu'à 512) |
| Feuilles | 34 écrites ; 306 tenues appliquées, 26 sans milieu |
| Catalogue | **`A48EECFE22FBB358B296293058264867A2D74311C1AB2C5CCD8BF14D9421F204`** (parent `BF470682…`) |
| Sonde | 41 922 slots / 14 246 intercalées, run puis dossier installé |

Planches `strip-MSOGG12.png` (cycle 24) / `strip-MASGG12.png` (cycle 20) : intercalées cohérentes ; couleurs = palette BAM
(fausses couleurs, recolorées en jeu). Les premiers cycles ne portent que des frames 1×1.
CRE de test stock : `FINSOL01`, `DEVAEVIL`. Retour : `install.py restore --run .work/creature-rife-solar-deva-20261216-v1` (→ `BF470682…`).
