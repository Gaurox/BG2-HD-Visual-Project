# Sprites créature — interpolation 30 fps, recette G

> **État 2026-12-19 : QA V2 terminée, 331/331 animations acceptées sur Steam dev.** Catalogue final `C2A3F944…`, DLL MPFIX v19 `704C7C51…`. Corrigés : raccords multiparties, replis HD, palettes, équipements, ombres et scintillements. CHWRAITH conserve sa cadence native. [QA V2](QA_CLUA_R13_V2.md) · [candidat de release v2](../releases/BG2-HD-Upscale/manifests/creature-sprites-30fps-release-candidate-v2.json) · [r14](../releases/BG2-HD-Upscale/docs/PROCHAINE_RELEASE.md).

> **État 2026-12-16 : les 331 animations agrandies sont interpolées à 30 i/s sur Steam dev** (recette G, RIFE v4.26 /
> TensorRT FP16), catalogue `A48EECFE…`, DLL `3E13264B…` (limites relevées + [startup shell](../pipeline/recipes/startup-shell-20261215-v1/README.md)).
> [Audit du jeu installé](../docs/measurements/creature-rife-inventory-20261215-v1/README.md#audit-du-jeu-installé-2026-12-16-catalogue-a48eecfe) :
> 280/280 animations affichables avec sprite couvertes, 514 feuilles sans table toutes expliquées.
>
> | Lot | QA en jeu |
> |---|---|
> | 78 personnages jouables ([recette](../pipeline/recipes/character-rife-pack-20261215-v1/README.md)) | validé 2026-12-15 |
> | 227 monstres, owners 2, 3, 7–15 ([recette](../pipeline/recipes/creature-rife-monster-pack-20261215-v1/README.md)) | validé 2026-12-15 |
> | Tenues de 2 slots ¼ ½ ¾ partout | validé 2026-12-15 |
> | 17 découpés, owners 4/5 ([recette](../pipeline/recipes/creature-rife-multipart-20261215-v1/README.md)) | défaut ouvert le 2026-12-17 : tuiles vanilla et coutures, aussi sans 30 i/s, cause DLL ([SPRITE-MULTIPART-001](../pipeline/PROBLEMES_A_RESOUDRE.md#sprite-multipart-001--tuiles-vanilla-sur-les-créatures-découpées)) |
> | PNJ 0x6400–0x6404, Doom Guard V9, Solar/Deva ([sections du pack monstres](../pipeline/recipes/creature-rife-monster-pack-20261215-v1/README.md)) | à faire |
>
> QA r13 par lots CLUA H02–H20 validée le 2026-12-17 : [QA_CLUA_R13.md](QA_CLUA_R13.md).
>
> **Release :** préparée, non intégrée — [tâche « sprites créatures à 30 i/s »](../releases/BG2-HD-Upscale/docs/historique/REVISIONS_ALPHA20_BETA2.md#release-finale--sprites-créatures-à-30-is),
> [candidat](../releases/BG2-HD-Upscale/manifests/creature-sprites-30fps-release-candidate.json).

## RIFE retenu : mesures et validation

- **RGB à mi-course** : `G:/FrameShiftModels/rife/rife_v426_x2.onnx`, TensorRT `10.16.1.11`,
  moteurs FP16 à taille fixe, graphe CUDA. Prolonger les bords droit et bas au multiple de 64,
  puis recadrer au canevas. Une inférence par paire RGB ordonnée distincte. Poses RGB identiques :
  réutiliser le RGB d'entrée. Jonctions entre cycles ignorées.
- **Sortie G** : corps SDF à `t=0,5`, ombre de la source la plus proche en OKLab, remise en palette,
  recadrage aux bornes natives gauches. Natifs xBR ×2 et cycles préservés, annexes en V10.
  Fermeture interpolée limitée aux cycles Icewind `WK SC SD TW`.
- **Reproduction du pilote** : le [runner local RIFE](../.work/run_creature_interp_rife_trt_20261214.py)
  appelle `build` puis `run` avec Python 3.11/PyTorch CUDA et le paquet local `.work/rife-trt-20261214-deps`.
  Le runner fixe les deux IDs, les tailles moteur et les chemins du run. Pour un autre run, adapter
  ces paramètres dans un nouveau dossier. La CLI suivie `creature_interp_30fps.py` appelle encore Apollo par défaut.
  Pour ces deux IDs, l'entrée de génération est le catalogue xBR natif de base dev `886F2F62…`.

| Modèle | Gobelin total (appel modèle) | Golem total (appel modèle) | Total des deux |
|---|---:|---:|---:|
| Apollo `apo-8` | 41,4 s (18,6 s) | 127,7 s (50,9 s) | 169,1 s* |
| Apollo Fast `apf-2` | 40,9 s (19,3 s) | 110,6 s (34,6 s) | 151,7 s |
| Chronos Fast `chf-3` | 36,2 s (15,0 s) | 111,6 s (28,0 s) | 148,0 s |
| **RIFE v4.26 / TensorRT FP16** | **30,8 s (13,0 s)** | **75,1 s (9,0 s)** | **106,2 s** |

- RTX 5090, sprites complets (33 BAM), du chargement à l'écriture V10. Un passage complet par candidat.
  *Apollo est une somme de deux runs séparés. Les autres totaux sont les temps muraux de chaque commande combinée.
- RIFE gagne 30 % face à Apollo Fast. Compilation initiale : `256×256` en 46,9 s et
  `320×384` en 27,1 s. Total à froid, compilation comprise : 180,2 s. Sur le golem, 1 045 calculs GPU
  pour 2 670 slots, 1 029 paires RGB identiques et 596 réemplois. 66,1 s hors de l'appel au modèle.
- [Rapport comparatif complet](../.work/creature-interp-model-benchmark-complet-20261214.md) ·
  [rapport RIFE](../.work/creature-interp-30fps-rife-trt-mgo1-7f07-20261214-v1/report.json) ·
  [compilation TensorRT](../.work/creature-interp-rife-trt-engines-20261214-v1/build-report.json) ·
  [planche des six poses](../.work/planche-interpolation-6-poses-4-modeles-20261214.png).
- **Résultat vérifié** : 33 shards V10, 11 245 slots natifs, 4 150 intercalées (MGO1 : 1 480,
  MGLC : 2 670), 0 intercalée vide. Plans natifs `I`, `F`, dépendances, géométrie et cycles identiques
  à la base xBR. Les 33 SHA-256 installés correspondent au run RIFE.
- **QA RIFE en jeu, 2026-12-14 de 21:20:44 à 21:22:44** : `InfinityEngine-Enhancer.log`,
  catalogue actif `B9C5115E9EDF90E8…`, 0 erreur et 0 quarantaine. Le journal indique une première
  intercalée par animation. Les deux positions concordent avec `probe-oracle.txt`.

| Créature | Heure locale | BAM | Cycle | Slot | Frame RIFE |
|---|---|---|---:|---:|---:|
| MGO1 `0xE400` | 21:20:51.679 | `MGO1SDE` | 6 | 13 | 97 |
| MGLC `0x7F07` | 21:22:23.621 | `MGLCG12` | 22 | 24 | 826 |

La planche montre encore la perte partielle de la hache et du bras sur les transitions rapides,
commune aux quatre modèles.

## Character · guerrière humaine 0x6110

- **Marche `CHFB1G11` validée avec deux palettes** après essai sur Steam dev. Journal du
  2026-12-14 à 21:38:45.963 : cycle 0, slot 1, frame RIFE 847. [Reçu du pilote](../.work/chfb1g11-rife-6110-steam-dev-20261214-v1/installation.json).
- **Candidat complet validé en jeu le 2026-12-14** : `SW1H24` + `SW1H53` (feuilles `WQNFSG1`/`WQNFSOG1`)
  sous Hâte supérieure. Disparitions partielles de lame visibles uniquement en pause, jugées invisibles en jeu
  par l'utilisateur : aucune correction requise. Catalogue `1A4D001D…`,
  DLL `710490EB…`, 627 feuilles. [Pointeur d'installation](../.work/character-rife-6110-complet-20261214-v1/steam-dev-installation.json).
  Retour à la marche seule, jeu fermé : `py -3.11 -B pipeline/recipes/character-rife-6110-20261214-v1/install.py restore`.
  628 BAM monde, 137 158 intercalées sur 169 350 slots, sources
  xBR ×2 + Q3M Character K6. Champ de mouvement commun aux six palettes, classes du guide transporté
  préservées, feuilles privées à `0x6110`. Temps total de génération **562,34 s**, dont 15,66 s pour la
  marche déjà validée. Projection pour le lot de 78 IDs : **43 à 46 min restantes**, hors QA.
- Les poses identiques, vides ou dont la couche perd sa silhouette restent natives. L'audit équipé
  retrouve des attaques mêlant couches interpolées et natives et des lames partiellement effacées.
  Deux feuilles de grandes lames nécessitent le plafond logique de 192 Mio de la DLL candidate.
  [Mesures, détail par couche, estimateur et preuves](../docs/measurements/sprite-rife-6110-complet-20261214-v1/README.md) ·
  [recette complète](../pipeline/recipes/character-rife-6110-20261214-v1/README.md).

## Recette G (automatique, aucun paramètre par asset)

Entrée : feuille x2 installée (`I`, `F` éventuel, géométrie, cycles), profil et palette du BAM.
Le jeu installe depuis le 2026-12-07 du **xBR ×2 brut sans fraction** pour les 253 IDs non-Character
([`REFONTE_HFV2.md`](REFONTE_HFV2.md)), dans des shards V10 `IEECSZN`. Les étapes 1 à 8 ci-dessous décrivent
le run hors jeu sur l'ancienne production Q3m V7. Les adaptations au format installé sont au § Prototype.

1. Décoder chaque frame (`profile.decode`, palette `fitting[0]`, index 0 → α0, index 1 → α127).
2. Par cycle non vide : canevas commun centré sur l'ancre, ancre paire, marge 48 px, minimum 160 px.
   RGB caché = `nearest-opaque-dilate`. Boucle : ajouter la frame 0 en fin. Cycle simple : rien.
3. Topaz `tvai_fi=model=apo-8:fps=30:rdt=-0.01:device=-2`, entrée 15 fps. Sortie `2k` = ancre
   (ignorée), `2k+1` = intermédiaire `k→k+1`.
4. Corps intermédiaire (α255) = `(0,5·SDF(corps_k) + 0,5·SDF(corps_k+1)) < 0`.
5. Ombre (α127) = ombre de la frame native la plus proche du RGB Topaz (erreur OKLab moyenne sur
   l'union des silhouettes), hors corps.
6. Couleur du corps = paire `(I, code)` canonique la plus proche en OKLab parmi toutes les paires
   matériau du profil (`classes ≥ 3`, 4 partenaires × fractions 0–7 ; KD-tree). Index spéciaux 0/1/2 jamais créés hors ombre.
7. Recadrer sur α>0 avec parité préservée ; `dep = profile.dependencies`, `guide = I`.
8. Feuille V7 via `palette_partner_registry.write` : frames natives inchangées + intermédiaires ;
   cycle = timeline `n0, m0, n1, m1 …` (boucle : intermédiaire de fermeture en fin).

Bouclage supposé : `WK SC SD TW` bouclent ; `A1 A2 DE GH GU SL` simples. Non vérifié dans le moteur.

## Pistes de production mesurées avec Topaz

- Un seul appel Topaz par lot : tous les cycles bout à bout, canevas commun = plus grand du lot ;
  phases de jonction entre cycles ignorées. Topaz est déterministe (écart 0 sur deux appels identiques).
- Grouper par créature ou classe de taille : le plus grand sprite impose son canevas à tout le lot.
- Cache de candidats couleur **par palette** (`fitting[0]` + `table`), jamais par `profile.id` :
  toutes les actions MGO1 partagent l'id 8 avec des palettes différentes (bug du run 1 : points orange).

## Mesures historiques MGO1 sur Q3m (`0xE400`, 20 BAM, 80 cycles)

| | Upscalé seul | + interpolation G | Rapport |
|---|---|---|---|
| Frames | 1 528 | 3 008 | ×1,97 |
| Disque (feuilles V7) | 8 040 067 o | 15 780 005 o | **×1,96** |
| Mémoire (`index_bytes`) | 9 801 008 o | 19 152 960 o | ×1,95 |

- Contrôle du writer : réécriture sans interpolation = octets d'origine exacts, 20/20 feuilles.
- Extrapolation non vérifiée : pack Q3m x2 Icewind 852 327 391 o (1 115 feuilles) → ≈ 1,67 Go.
- Temps : Topaz cycle par cycle 387 s (≈ 4,8 s/appel, fixe) ; groupé 18,6 s (1 560 entrées, canevas
  210×214). Préparation 6 s, encodage 19 s, chargement catalogue ≈ 34 s fixe. Total 79 s.
- Groupé vs cycle par cycle : RGB intermédiaire MAE moyen 5,3/255, p95 9,0, max 15,7 ; identique en
  début/milieu/fin de cycle → effet du canevas, pas de contamination entre cycles. Visuel équivalent.

## Pistes testées

| Variante | Alpha intermédiaire | Résultat |
|---|---|---|
| A | α de la frame gauche (recette zones) | bords décalés, taches de fond |
| B | A + couleurs runtime | palette OK, défauts de A |
| C | α Topaz seuillé {0,127,255} | contours déchiquetés, points noirs |
| D | α de la frame la plus proche | propre ; contour à 15 fps (droite choisie 81/85 sur WK) |
| E/F | fondu SDF corps + ombre (t=0,5 / t Topaz≈0,55) | contour 30 fps ; îles d'ombre |
| **G** | **fondu SDF corps + ombre de D** | **retenue** |
| H | G + couleurs natives sur pixels gagnés (3–7 %) | coutures, aucun gain |

Limites connues de G (zoom ×4 fixe) : hache et pieds flous (Topaz) ; au milieu de l'attaque A1
(transitions 6–14), membres plus rapides que leur épaisseur → bras/tête/hache absents ou bouillie.
Interpolation sélective (transitions lentes seules) abandonnée : exige une analyse par animation.

## Avant tout usage en jeu (état 2026-12-14)

- Horloge par instance et format à phases : traités par le prototype (§ suivant), sans horloge dédiée.
- Cadence variable (hâte, lenteur, vitesse du jeu, pause) : **non testée**. Le prototype suit les
  changements de slot réels, sans supposer de FPS.
- Marche : mesurée, pas discrets et réguliers ; compensée par un décalage d'un demi-pas.
- Mémoire et disque : ×2,1 sur MGO1 en V10 (3 358 126 → 7 043 624 o). Rien n'a été mesuré sur le plafond du catalogue global.

## Prototype en jeu — reprise dans un nouveau chat

### État installé (Steam dev, 2026-12-14, RIFE)

| Élément | Valeur |
|---|---|
| DLL | `42A1C68345208E10E6C7D1BB519F01B9C38244907B6A62DBBA7A63D8287B1892` (limites = gardes de format, voir Contrat runtime), installée le 2026-12-14 par `install.py install-dll`. Précédente : `4EF8275D…` (pack), puis `710490EB…` |
| Catalogue | `A48EECFE22FBB358B296293058264867A2D74311C1AB2C5CCD8BF14D9421F204` (+ Solar/Deva 0x7F3B/0x7F3C : les 331 animations agrandies sont interpolées, [recette](../pipeline/recipes/creature-rife-monster-pack-20261215-v1/README.md), QA à faire, 2026-12-16). Précédents : `BF470682…` (+ Doom Guard V9 SDF, QA à faire), `BD32DD5C…` (+ owner 6 0x6400–0x6404, QA à faire), `EDF4173C…` (+ 17 animations découpées owners 4/5, [recette](../pipeline/recipes/creature-rife-multipart-20261215-v1/README.md), QA à faire), `96339626…` (pack 78 Character + monstres 227, tenues corrigées), `8ED34AF5…`, `1448BA96…`. Précédents : `7A981B13…` (pack Character), `1A4D001D…` |
| Feuilles | 20 shards MGO1, 13 shards MGLC et 4 398 feuilles Character du pack, une par resref, partagées par les 78 modèles, en V10. 3 771 ajoutées ; les feuilles natives remplacées restent sur disque sans route |
| Pack monstres (2026-12-15) | Catalogue `1448BA96…` (227 animations non-Character, 336 978 intercalées). Retour, jeu fermé : `py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/install.py restore` → `7A981B13…`. À lancer avant tout retour ci-dessous |
| Retour avant le startup shell | Jeu fermé : `py -3.11 -B pipeline/recipes/startup-shell-20261215-v1/install.py restore`. Reprend `42A1C683…` ; à lancer avant `restore-dll` |
| Retour DLL du pack | Jeu fermé : `py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/install.py restore-dll`. Reprend `4EF8275D…` ; obligatoire avant le retour suivant |
| Retour avant le pack | Jeu fermé : `py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/install.py restore`. Reprend `1A4D001D…` + `710490EB…` |
| Retour avant le candidat complet | Après le retrait du pack : `py -3.11 -B pipeline/recipes/character-rife-6110-20261214-v1/install.py restore`. Reprend `484FF03A…` + `B5C2C936…` |
| INI | `EnableCreatureSpriteInterpolation = true` en tête de `[Shaders]` ; `EnableCreatureCadenceTrace` absent (= false) |
| Reçus | [RIFE MGO1 et MGLC](../.work/creature-interp-30fps-rife-steam-dev-20261214-v1/installation.json) · [marche de la guerrière](../.work/chfb1g11-rife-6110-steam-dev-20261214-v1/installation.json) |
| Retour avant la marche de la guerrière | Jeu et InfinityLoader fermés : `install.py restore .work/chfb1g11-rife-6110-steam-dev-20261214-v1` (script dans `pipeline/recipes/creature-interp-30fps-20261214-v1/`). Reprend `B9C5115E…` |
| Retour Apollo Fast | Après le retrait de la marche : `install.py restore .work/creature-interp-30fps-rife-steam-dev-20261214-v1`. Reprend `DF54DD6E…` |

Base dev = DLL `06d908a9…` construite depuis `.work/wed-native-mask-sdf-ground-20261214-v1/runtime-src`.
`source-patchee` = cette base + le code ci-dessous. Les autres écarts sont des chemins d'include du badge beta.

### Mesure de cadence (sonde `EnableCreatureCadenceTrace`, AR0602, 62 s)

- Les frames natives changent toutes les 66,7 ms (15 FPS fixes) ; la présentation se fait à 33,3 ms (30 FPS).
- 89 % des frames natives restent affichées exactement 2 images. Durées de 33 ms (~5 %) : 1ʳᵉ frame d'une action
  ou passage de boucle. Durées de 133 ms (~2 %) : frames sautées en combat.
- Position : pas de 7 à 9 px toutes les 66,7 ms, synchronisés avec le changement de frame (91 %). Les pas sont
  réguliers (79 % à ±1 px).
- Non testé : hâte, vitesse de jeu.
- Analyse : `pipeline/recipes/creature-interp-30fps-20261214-v1/cadence/` (`parse.py` → `rows.json`, puis
  `an1-3.py`). Le journal brut est local : `.work/creature-cadence-trace-20261214-v1/session.log`.

### Contrat runtime (DLL)

- **Limites = gardes de lecture, pas budgets mémoire (décision 2026-12-14, DLL `42A1C683…`, installée sur Steam dev)**.
  La RAM est bornée par trois LRU fixes de 128 Mio (index décodés, métadonnées, textures), indépendants du nombre et de
  la taille des feuilles : une feuille est validée par lecture du fichier (5,3 Mio pour `WQLFSOG1`, 200,5 Mio logiques),
  garde ~4,3 Mio de métadonnées et décode ses frames une à une. Jeu x64 : pas de contrainte d'adressage.
  - Par feuille : plafond logique séparé supprimé (= garde agrégée 1 Tio) ; frames/ressource = borne de format
    0xFFFE (index uint16, 0xFFFF = pas d'intercalée). Avant : 256 Mio / 8 192 (`4EF8275D…`), 192 Mio / 4 096 (`710490EB…`).
  - Catalogue (dimensionné pour toutes les créatures à 30 fps) : 131 072 feuilles et composants, 67 108 864 frames,
    262 144 ressources, 1 048 576 appartenances, 4 194 304 entrées d'annuaire, 4 096 animations. Avant : 16 384,
    4 194 304, 32 768, 262 144, 1 048 576, 512. Coût réel : comptabilité par feuille (~0,5–1 Kio estimés, chemin inclus),
    soit quelques dizaines de Mio au pire ; fichier catalogue lu à sa taille réelle.
  - Alarme de production, pas de limite runtime : `run_creature_sprite_x2.sheet_size_warnings` (> 8 192 frames ou
    > 512 Mio logiques) ; `produce.py sheets` l'affiche et l'écrit dans `per-ref/<ref>.json` (`size_warnings`).
  - Vérifié : `iee_tests` verts (depuis `source-patchee`), 89 tests Python, sonde du pack complet
    3 567 921 slots natifs + 1 045 516 intercalées en 2 min 10 s. [Détails](../pipeline/recipes/character-rife-pack-20261215-v1/README.md#dll-du-pack).
- **Format, sans changement de version** (`creature_sprite_x2.cpp`, `split_interpolation_table`). Les cycles
  d'une ressource sont, dans l'ordre :
  - N cycles natifs inchangés ;
  - N tables (une frame intercalée par slot natif, `0xFFFF` = aucune) ;
  - le marqueur `{0xFFFF, 0xF30F, N}`.
  Un ancien moteur ne demande jamais de séquence ≥ N, donc il joue les cycles natifs. Le marqueur est retiré au
  chargement. `firstInterpolatedFrame` sert à `frame_is_interpolated(handle)`.
- **Sélection** (`hooks.cpp`, `read_registered_creature_cell`) : on prend la frame intercalée si
  `EnableCreatureSpriteInterpolation`, si le monde est actif (`read_world_active()==1`) et si
  `creature_interpolation_phase(cell, seq, slot)` est vrai, soit 1 à 2 présentations après le 1ᵉʳ affichage du
  slot (`frame::frame_count()`). Au-delà, la frame native revient. Point unique pour le corps et l'arme, donc
  valable pour les owners Monster, MonsterIcewind et Character.
- **Mouvement** : la portée RAII `CreatureInterpolationSpriteScope` est placée dans `detour_adalon_sprite_render`
  (hook `CGameSprite::Render`).
  - Elle lit l'actorId à `sprite+0x48` et la position à `manifest->worldOverlay.spritePosition`.
  - Si l'acteur a bougé à la présentation précédente (pas ≤ 24 px), `detour_vid_cell_render_texture` ajoute
    `lround(pas/2)` à `x, y` dès qu'une couche ou un composite est intercalé.
- **Géométrie** : une frame intercalée est recadrée dans le rectangle ×2 de la frame native gauche. Le moteur
  dessine un rectangle de taille native, et `bind_composite_texture` exige l'union des bornes natives. Pertes
  sur MGO1 : 0,5 % des pixels en moyenne, 110 frames sur 1 480 au-delà de 2 %, surtout `SL` et `A2`.
- **Journal** : une ligne par animation, `Creature sprite 30 fps intermediate frame shown: owner=…, animation=0x…`,
  qui prouve l'affichage. Absente en v1.
- Options INI (`[Shaders]`, `config.cpp`) :
  - `EnableCreatureSpriteInterpolation` (défaut false) ;
  - `EnableCreatureCadenceTrace` (défaut false, sonde en lecture seule, budget de 80 000 lignes).

### Production des feuilles avec la CLI Topaz historique

```powershell
$env:PYTHONPATH="pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
& C:/Users/Adrien/AppData/Roaming/chaiNNer/python/python/python.exe pipeline/scripts/creature_interp_30fps.py --animation 0xE400 [0x7F07 ...] --out .work/<run> [--catalog "<catalogue parent>"] [--reuse-topaz]
```

- Entrée : un catalogue scellé et ses shards. Par défaut, le catalogue installé ; pour MGO1 v2, le catalogue de
  la sauvegarde de base dev. Le script relit chaque shard V10, le développe en V7
  (`palette_compact_registry.expand`) et vérifie son SHA/CRC contre le catalogue.
- Palette de décodage automatique, sans plan de famille (détail au § Lot pilote, étape 1) :
  - kind 0 : index xBR, avec repli sur le plan source toutes créatures ;
  - kind 1 : palette REF du plan Character.
  Les options `--plan`/`--family` de la v2 ont été supprimées.
- Fraction détectée par ressource. Natifs sans `F` (xBR brut) : couleurs = index matériau seuls (code 0).
  Natifs avec `F` (Q3m) : paires `(I, code)` comme dans la recette G d'origine.
- Un seul appel Topaz par animation : tous les cycles bout à bout sur un canevas commun. MGO1 : 1 560 entrées,
  19 s.
- Boucle : fermeture interpolée seulement pour l'owner 2 (WK/SC/SD/TW, codes `resref[4:6]`). Partout ailleurs,
  le dernier slot reste natif (repli sûr).
- Restent natifs : les cycles d'une frame, les cycles avec une frame vide et les cycles de remplissage
  (toutes les frames ≤ 4 px²). Owners 4 et 5 refusés.
- `--reuse-topaz` est protégé par `work/<ID>/jobs.json` (voir Lot pilote).
- Sorties : `shards/`, catalogue dérivé (seules les entrées des shards reconstruits et leurs digests de
  composant changent), `probe-oracle.txt`, `report.json`, `work/` (PNG Topaz).
- Format écrit : V7 via `palette_partner_registry.write`, puis `IEECSZN` V10 via `palette_compact_registry.compact`.
  Plans zlib 9, choisi seulement s'il est plus petit. Le contrat est identique à
  `sprite/research/registry-v10/build.py`. Le développement inverse est `expand`.
- MGO1 v2 : 1 480 intercalées, 0 vide, catalogue `5EE83EB0…`, 75 s au total. Planche :
  `.work/creature-interp-30fps-xbr-mgo1-20261214-v2/planche-MGO1WK-cycle2.png`.

### Vérifications

- Build : `pipeline/recipes/creature-interp-30fps-20261214-v1/build.ps1 [dossier]`, depuis la racine. Il
  utilise Ninja + VS2019 x64 et construit la DLL, `iee_tests` et `iee_creature_interpolation_probe`.
  Résultat : 0 erreur, 45 avertissements, tous dans `base.h`.
- `iee_tests.exe` (cwd `source-patchee`) : tout passe.
- Sonde : `iee_creature_interpolation_probe.exe <dossier catalogue+shards> <probe-oracle.txt>` contrôle
  chaque slot natif (frame native, puis frame intercalée attendue et drapeau). MGO1 v2 : 1 528 slots et
  1 480 intercalées OK. Le dossier peut ne contenir que les shards reconstruits, car le chargement est paresseux.
- Contrôle Python : frames natives (géométrie, I, F, dep) et cycles natifs du shard reconstruit = shard
  installé, 20/20.

### Installation et QA

- Installateur : `pipeline/recipes/creature-interp-30fps-20261214-v1/install.py install <sha DLL> [dossier run]`.
  Il exige la DLL de base dev et le catalogue parent actif. Il copie les shards avant le catalogue, ajoute la
  clé INI et écrit le reçu dans le dossier du run. `restore [dossier run]` remet DLL/INI/catalogue et supprime
  les shards ajoutés.
- **Piège (QA v1 invalide)** : les shards doivent s'appeler `CreatureSprites-XN-<SHA>.registry`. Avec un autre
  nom, la DLL met la ressource en quarantaine (« invalid … registry prefix (version=0) ») et affiche le BAM
  natif, ce qui ressemble à un rendu « linear ».
- Lecture du journal après la QA : `Composing … BOX/NEAREST` pour les actions MGO1, aucune quarantaine, et la
  ligne « intermediate frame shown » (v2).
- Différence perçue en v1 : invisible tant que le BAM natif s'affichait, puis validée (« cette fois je valide »).

### Historique du lot pilote Topaz (arrêté après 0x7F07 le 2026-12-14)

Journal tenu à chaque étape, pour qu'un autre agent puisse reprendre. Ordre de travail :

1. Palette de décodage lue sans plan de famille — **fait**.
2. Actions bouclées : repli sûr pour tous les types sauf Icewind — **fait**.
3. Une dizaine d'animations pilotes de types différents. Exclus : owner 4 `monster_quadrant`, owner 5
   `multi_new` et tout sprite découpé en morceaux (il faudrait les assembler avant Topaz).
4. Production, sonde native, installation sur Steam dev par-dessus MGO1 v2, QA utilisateur.

Notes d'étape :

- **Étape 1 — palette automatique** (`Palettes` dans `creature_interp_30fps.py`).
  - kind 0 (monstres) : `palette_bgra` de `output/creatures-xbr2-sans-q3m-20261207-v1/index.sqlite`, table
    `resources`, recherche par resref puis canonical_sha256 = `source_sha256` du shard. C'est la palette BAM
    utilisée par la production xBR. Égale au plan Icewind sur les 20 BAM MGO1.
  - kind 1 (Character) : palette REF (`palette_ordinal` 0) de la base pointée par
    `sprite/index/palette-work-plan.json`.
  - Index 0 : RGB noir et alpha 0. Index 1 : alpha 127. Le noir de l'index 0 compte, car il entre dans le choix
    de côté L/R en OKLab : avec la couleur BAM, 0,6 % des pixels changeaient.
  - Candidats couleur limités aux classes matériau (≥ 3 en kind 0, ≥ 4 en kind 1).
- **Étape 2 — boucles.** La fermeture (dernier slot → slot 0) n'est interpolée que pour l'owner 2
  (`monster_icewind`, actions WK/SC/SD/TW). Pour tous les autres cycles, le dernier slot reste natif. Coût : un
  pas à 15 fps par tour de boucle, sans risque de fondu parasite sur une action jouée une fois.
- **Autres changements du script** (`--animation` accepte plusieurs IDs) :
  - un appel Topaz par animation dans `work/<ID>/` ;
  - un shard partagé entre animations n'est traité qu'une fois ;
  - un shard sans intercalée n'est pas réécrit ;
  - les cycles d'une seule frame et les frames natives vides restent natifs ;
  - les canevas sont reconstruits à la demande, pour tenir en RAM ;
  - `report.json` est réécrit après chaque animation ;
  - owners 4 et 5 refusés.
- **Non-régression** : relancé sur MGO1 depuis le catalogue de base dev, le script redonne le catalogue
  `5EE83EB0…` octet pour octet (run `.work/creature-interp-30fps-regress-mgo1-20261214/`).
- **Étape 3 — choix du lot pilote** (créatures invocables par `C:CreateCreature`, CRE tirés de
  `sprite/index/qa-decisions/`) :

  | ID | Owner | Créature | CRE | Frames natives |
  |---|---|---|---|---|
  | 0x7F07 | 3 monster | Golem d'argile (AR0602) | IGOLEM02 | 5 994 |
  | 0x7F40 | 3 | Mini-golem (AR0602) | OHBGOL03 | 5 940 |
  | 0x7F05 | 3 | Djinn | GENDJI01 | 8 316 |
  | 0x7F00 | 3 | Troll | DATROLL | 6 676 |
  | 0x7310 | 3 | Élémentaire de feu (partage MFIE avec 0x7312/0x7314) | ELFIR01 | 5 888 |
  | 0x7F27 | 3 | Drow | DROW01 | 9 144 |
  | 0x7F02 | 3 | Spectateur, grand canevas | BEHOLD01 | 6 831 |
  | 0xE0F0 | 2 icewind | Golem de glace (AR0602) | GOLICE01 | 1 216 |
  | 0xEB10 | 2 | Guerrier squelette | AR18SKEL | 5 208 |

  - Character exclu de ce lot : 0x6310 (Imoen) compte 656 BAM et 178 359 frames, soit un run d'environ 1 h 30
    à lui seul. À faire en lot séparé.
  - Owners 7 à 15 (monster_old, layered, ambient, flying…) : aucun CRE connu dans les décisions QA. À ajouter
    dès qu'on a un CRE pour chacun.
- **Étape 4 — production interrompue.** Run `.work/creature-interp-30fps-pilot-20261214-v1/`, parent historique
  `5EE83EB0…` (MGO1 v2). Journal stdout `.work/creature-interp-30fps-pilot-20261214-v1.log`.
  Commande Topaz du run historique :
  ```powershell
  $env:PYTHONPATH="pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
  & C:/Users/Adrien/AppData/Roaming/chaiNNer/python/python/python.exe pipeline/scripts/creature_interp_30fps.py --animation 0x7F07 0x7F40 0x7F05 0x7F00 0x7310 0x7F27 0x7F02 0xE0F0 0xEB10 --out .work/creature-interp-30fps-pilot-20261214-v1 --reuse-topaz
  ```
- **Incident du 1ᵉʳ lancement** : arrêt sur 0x7F00 (Troll), « no BAM palette for MTROINV ». Certaines
  ressources (BAM d'inventaire, etc.) sont absentes de l'index xBR. Correction : repli sur le plan source
  toutes créatures (`sprite/index/q3m-source-work-plan.json`, même table `resources.palette_bgra`). Relancé avec
  `--reuse-topaz`, sans reprise par animation : le traitement des animations déjà faites est refait (environ
  20 min). Temps mesurés au 1ᵉʳ passage :

  | ID | Entrées Topaz | Canevas | Topaz | Total | Intercalées |
  |---|---|---|---|---|---|
  | 0x7F07 | 9 591 | 294×344 | 166 s | 344 s | 9 015 |
  | 0x7F40 | 9 711 | 170×196 | 91 s | 154 s | 9 135 |
  | 0x7F05 | 15 831 | 308×370 | 413 s | 741 s | 15 088 |

  Il y a plus d'entrées que de frames natives, car un même BAM est rejoué par plusieurs cycles. Coût :
  ≈ 40 à 50 ms par entrée, proportionnel au canevas. Extrapolation à 331 animations : plusieurs dizaines
  d'heures. Il faudra paralléliser (deux instances Topaz) ou dédupliquer les cycles identiques.
- **Arrêt du lot** (demande utilisateur : « termine le sprite en cours et ne continue pas les autres »).
  - Le 2ᵉ lancement a été stoppé pendant le retraitement de 0x7F07.
  - Seul 0x7F07 a été terminé, dans un run dédié : `.work/creature-interp-30fps-7f07-20261214-v1/`.
  - Non installés, à reprendre plus tard : 0x7F40, 0x7F05, 0x7F00, 0x7310, 0x7F27, 0x7F02, 0xE0F0, 0xEB10.
  - Les entrées et sorties Topaz de 0x7F40 et 0x7F05 sont conservées dans
    `.work/creature-interp-30fps-pilot-20261214-v1/work/`. Elles datent d'avant la règle des cycles de
    remplissage ; le tampon `jobs.json` les fera recalculer si leur disposition change. Les 39 shards et le
    `report.json` de ce dossier viennent du 1ᵉʳ lancement interrompu : sans valeur, à ne pas installer.
- **Correctif découvert sur 0x7F07 : cycles de remplissage.**
  - `MGLCG1` (et ses variantes) contient des cycles de frames de 1×1 px (cycles 0 à 8), des emplacements vides
    du BAM. Le script leur créait des frames intercalées : un point d'ombre à la place du point natif.
  - Règle ajoutée : un cycle dont toutes les frames font ≤ 4 px² reste natif.
  - Effet sur 0x7F07 : 9 591 → 2 864 entrées Topaz (166 s → 51 s) et 9 015 → 2 670 intercalées. Les cycles
    utiles sont inchangés.
- **Correctif de sûreté `--reuse-topaz`.** Une sortie Topaz réutilisée doit correspondre exactement à la même
  séquence d'entrée. Le script écrit `work/<ID>/jobs.json` (ressource, cycle, slots, boucle, canevas). Si la
  disposition change, il refuse (sans `--reuse-topaz`) ou efface et recalcule (avec).
- **Non-régression MGO1 après ces correctifs** : catalogue `5EE83EB0…` redonné à l'identique
  (`.work/creature-interp-30fps-regress2-mgo1-20261214/`).
- **Résultat 0x7F07 (golem d'argile, owner 3 `monster`, 13 BAM `MGLCG1*`/`MGLCG2*`)** :
  - 2 670 intercalées, 0 vide ; canevas 294×344 ; Topaz 51 s ; 128 s au total.
  - Pixels conservés après recadrage : de 96,2 % (`MGLCG15`) à 100 %.
  - Shards : 6 191 207 → 16 933 031 o (×2,7). Plus que MGO1 (×2,1), car le BAM rejoue les mêmes frames dans
    plusieurs cycles et chaque slot reçoit sa propre intercalée.
  - Piste d'économie : partager une intercalée entre slots de même paire (L, R), même résultat Topaz attendu.
    Non fait.
  - Sonde native : 9 717 slots, 2 670 intercalées OK.
  - Planche : `.work/creature-interp-30fps-7f07-20261214-v1/planche-MGLCG1-cycle9.png`.
  - Catalogue dérivé `102E424549C6FF76…`, parent `5EE83EB0…` (MGO1 v2).
- **Installation (2026-12-14)** : `install.py stack b5c2c936… .work/creature-interp-30fps-7f07-20261214-v1`.
  - Catalogue actif `102E4245…` ; 13 shards ajoutés.
  - Sauvegarde : `iee-assets/renderer-before-creature-interp-30fps-7f07-20261214-v1/`.
  - Reçu : `.work/creature-interp-30fps-7f07-20261214-v1/installation.json`.
  - QA : AR0602 (golem `IGOLEM02` présent dans la zone) ou `C:CreateCreature("IGOLEM02")`.
- **Session de jeu du 2026-12-14, 20:42 à 20:44** (copie : `.work/creature-interp-30fps-7f07-20261214-v1/qa-session.log`) :
  - « intermediate frame shown » pour 0x7F07 (`MGLCG12`, séquence 22, slot 36, frame 838) : les intercalées du
    golem sont affichées.
  - `MGLCG1`, `G11`, `G12`, `G2`, `G21` et `G22` composés en HD. Non chargés : `G13`, `G14`, `G15` (taux de pixels
    conservés les plus bas, 96 à 99 %), `G23` à `G26`.
  - 0 erreur, 0 quarantaine ; seul avertissement : le détour EEex habituel de RenderTexture.
  - MGO1 non affiché pendant cette session (aucun gobelin composé) : rien à en conclure.
  - Autres créatures composées en natif HD sans intercalées : Imoen 0x6310 (`CHFT1*`), 0x6100 (`CHMB1*`),
    diablotin 0x7F03 (`MIMP*`). Ce sont les candidats naturels pour la suite, car visibles dans AR0602.
  - Verdict visuel de l'utilisateur : non donné à ce stade.
- **Planches d'attaque** (`MGLCG2`, cycles 0 et 2 ; natives et intercalées en alternance ; ×2 nearest) :
  `.work/creature-interp-30fps-7f07-20261214-v1/combat-MGLCG2-cycle{0,2}.png`. Avis de l'utilisateur : « a l'air
  ok » en jeu. Défauts visibles sur planche :
  - **Recadrage** : coupes nettes là où l'intercalée dépasse le cadre de la frame native gauche. Exemples :
    ombre coupée verticalement en 0→1, poing tronqué en 1→2 et 2→3 (cycle 0). Cause : `frame_from_canvas`
    (contrainte DLL de taille native, § Contrat runtime).
  - **Mouvements rapides** : membres perdus (bras absent en 0→1, moignon en 1→2 et 5→6) et torse en bouillie
    sur les changements de pose brusques (7→8 cycle 0, 6→7 cycle 2). Même limite que l'attaque A1 de MGO1.
  - Pistes automatiques, sans analyse par asset (non faites) :
    1. Côté DLL, accepter la géométrie propre de l'intercalée (lever la contrainte d'union des bornes natives
       dans `bind_composite_texture`) pour supprimer les coupes.
    2. Seuil de mouvement : ne pas créer d'intercalée si le recouvrement des corps L/R (IoU des masques α255)
       est trop faible, ou si trop de pixels sortent du cadre. Le slot reste natif.
- **Retour arrière historique depuis `102E4245…` (jeu et InfinityLoader fermés)** :
  ```powershell
  py -3.11 -B pipeline/recipes/creature-interp-30fps-20261214-v1/install.py restore .work/creature-interp-30fps-7f07-20261214-v1
  ```
  ```powershell
  py -3.11 -B pipeline/recipes/creature-interp-30fps-20261214-v1/install.py restore
  ```
  Le premier retire le golem (catalogue → `5EE83EB0…`). Le second retire MGO1 v2, la DLL et la clé INI (base dev).
- **Constats sur le run Topaz** :
  - Le coût Topaz augmente avec le nombre d'entrées et la surface du canevas.
  - Le Djinn (0x7F05, 15 831 entrées avant le correctif) a pris 413 s. Avec les cycles de remplissage exclus,
    on attend nettement moins ; non mesuré.
  - Deux instances Topaz en parallèle restent à essayer.

### Historique des runs (`.work/`, local, non suivi)

| Dossier | Rôle |
|---|---|
| `sprite-interp-mgo1-full-20261214/` | Recette G hors jeu sur la production Q3m (`run_all.py`, `run_batched.py`) |
| `creature-cadence-trace-20261214-v1/` | Sonde de cadence : source, build, `session.log`, analyses ; restaurée |
| `creature-interp-30fps-mgo1-20261214-v1/` | Prototype v1 : `runtime-src` patché (`patch_interp.py`, `cad_patch.py`), `build_assets.py` (V7 brut + `fixture`/`fixture-v10`), `install.py`, journaux `qa-session.log` (QA 1 invalide) et `qa2-session.log` ; restauré |
| `creature-interp-30fps-tracked-20261214-v1/` | Build de `source-patchee` (DLL `B5C2C936…`, tests, sonde) |
| `creature-interp-30fps-xbr-mgo1-20261214-v2/` | Apollo v2 sur MGO1. QA AR0602 OK, 0 erreur et 0 quarantaine (`qa-v2.log`). Catalogue `5EE83EB0…` remplacé |
| `creature-interp-30fps-regress-mgo1-20261214/`, `…-regress2-mgo1-20261214/` | Non-régression MGO1 (catalogue identique) |
| `creature-interp-30fps-pilot-20261214-v1/` | Lot pilote interrompu : Topaz de 0x7F40/0x7F05 réutilisable ; shards et rapport sans valeur |
| `creature-interp-30fps-7f07-20261214-v1/` | Apollo sur le golem, superposé à MGO1 v2. Catalogue `102E4245…` remplacé |
| `creature-interp-30fps-apollo-fast-mgo1-7f07-20261214-v1/` | Apollo Fast sur les deux créatures. Affichage confirmé pour les deux le 2026-12-14 (21:01 à 21:03). Catalogue `DF54DD6E…` sauvegardé lors du passage à RIFE |
| `creature-interp-30fps-chronos-fast-mgo1-7f07-20261214-v1/` | Chronos Fast, candidat hors jeu. Catalogue `2E62901F…` |
| `creature-interp-30fps-rife-trt-mgo1-7f07-20261214-v1/` · `creature-interp-30fps-rife-steam-dev-20261214-v1/` | Génération RIFE puis installation. Catalogue `B9C5115E…` avant la marche Character. Procédé validé après essai en jeu |
| `chfb1g11-rife-6110-steam-dev-20261214-v1/` · `character-rife-6110-complet-20261214-v1/` | Marche validée dans `484FF03A…`. Candidat équipé `1A4D001D…` installé et validé en jeu (2026-12-14) |

### Suite

1. QA en jeu des quatre lots du 2026-12-16 (commandes dans les recettes et le candidat release).
2. Intégration release sur demande : [tâche préparée](../releases/BG2-HD-Upscale/docs/historique/REVISIONS_ALPHA20_BETA2.md#release-finale--sprites-créatures-à-30-is)
   (payload 4200, DLL combinée avec l'interpolation, INI `EnableCreatureSpriteInterpolation=true` + filtre `Box`).
3. Limite connue : 246 feuilles gardent la cadence native (toutes leurs paires perdent la silhouette en recette G).
