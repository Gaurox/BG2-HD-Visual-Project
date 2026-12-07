# Refonte des sprites BG2EE — High Fidelity V2 ×2

Initialisé le 2026-12-07. Le pilote `0x6110 / CHFB1` **Art & CG ×2 + Q3M K6** a été installé et vérifié sur Steam, après le pilote xBR mélangé + Q3M. La capture de 11 h 18 appartient au pilote HF V2 et a reçu un premier retour visuel défavorable. [Reçu Art & CG](../output/art-cg-q3m-chfb1-20261207-v1/installation.json) · [Reçu xBR](../output/xbr-q3m-chfb1-20261207-v1/installation.json)

## Comparatifs et branchements

Choix validé par l’utilisateur le 2026-12-07 sur le jeu de test : **xBR ×2 + Q3M K6 pour les 78 IDs Character monde**, **xBR brut ×2 pour les 253 IDs non-Character traités**, filtre HD **Box** et contour **Native**. Catalogue `886F2F62…`. Les paperdolls UI ont leur propre chaîne. [Reçu du réglage validé](../output/sprite-xbr-q3m-box-sans-contours-20261207-v1/installation.json) · [Reçu du lot Character](../output/characters-xbr-gpu-q3m-cpu-20261207-v1/installation.json)

### Quelle production afficher

| Variante | Périmètre essayé | Source pour refaire ou brancher |
|---|---|---|
| Vanilla | Référence sur planches fixes et animées. Raster BAM natif affiché à la même échelle que les variantes HD. | En jeu, mettre `EnableCreatureSpriteUpscaleTest=false` et `EnableCreatureSpriteX2Test=false` dans `[Shaders]`, puis relancer. Réactiver les valeurs précédentes pour retrouver le catalogue HD. |
| ReboutCX brut, ReboutCX + Q3M | Golem d’argile et Irenicus de face. Le pack de référence des 15 monstres est en ReboutCX + Q3M. Le patch historique inclut aussi des routes avec d’autres recettes. | Brut = RGB avant encodage, ReboutCX ×4 FP16 P12 puis réduction BOX ×2 pour la recette du banc. Pour le jeu, prendre les feuilles du catalogue historique et vérifier la méthode par route. [Recette ReboutCX](../docs/REBOUTCX_PIPELINE_BG2_CODEX.md) · [Banc du golem](../output/golem-xbr-topaz-reboutcx-q3m-20261207-v1/banc.py) |
| xBR brut ×2, sans mélange ni Q3M | 253 IDs non-Character installés, 7 855 feuilles xBR, puis 78 Character complets installés, 4 510 BAM monde, 1 564 054 frames. Indices natifs, V6 dans V10, zéro fraction sur le lot Character. | [Production non-Character et index PNG](../output/creatures-xbr2-sans-q3m-20261207-v1/README.md) · [Catalogue non-Character, `75586453…`](../output/creatures-xbr2-ingame-20261207-v1/README.md) · [Catalogue combiné, `72D9B228…`](../output/characters-xbr-brut-gpu-20261207-v1/README.md) |
| xBR brut ×4 | Irenicus de face, rendu sur une frame. | Repartir du raster indexé natif `NIREG11`, frame `40`, et appliquer xBR ×4 sans Q3M. Comparatif PNG à la même taille d’affichage que le ×2. [Source PNG et sorties Topaz du même cadre](../output/irenicus-topaz-frame40/) |
| xBR ×2 avec mélange + Q3M K6 | Pilote `CHFB1`, guerrière `0x6110` complète, puis 78 Character monde. GPU pour les six cibles RGB avec mélange, guide xBR sans mélange et ajustement Q3M sur CPU. | [Pilote `427F27D4…`](../output/xbr-q3m-chfb1-20261207-v1/installation.json) · [Guerrière `055EDC08…`](../output/guerriere-6110-complete-xbr-q3m-20261207-v1/README.md) · [Lot complet `886F2F62…`](../output/characters-xbr-gpu-q3m-cpu-20261207-v1/README.md) · [Banc CUDA du guerrier `0x6100`](../output/guerrier-6100-xbr-gpu-20261207-v1/banc.py) |
| Topaz HF V2 brut ×2 | Une frame de la guerrière, `CHFB1G11` n° 232. Irenicus de face, `NIREG11` n° 40. | PNG hors jeu. Reprendre le RGB Topaz et le masque alpha ×2 fourni pour la guerrière. [Frame guerrière](../output/hfv2-chfb1-frame-direct-20261207/CHFB1G11-232-HFV2-x2.png) · [Irenicus HF V2](../output/irenicus-topaz-frame40/NIREG11-40-%5Bai-filters%5D_hf.png) |
| Topaz Art & CG brut ×2 | Irenicus de face sur la même frame. | PNG hors jeu. [Irenicus Art & CG](../output/irenicus-topaz-frame40/NIREG11-40-%5Bai-filters%5D_cgi.png) |
| Topaz HF V2 ×2 + Q3M | Gobelin `0xE400`, 20 BAM, palette fixe. Golem, banc hors jeu sur 40 poses. Guerrière `CHFB1`, 23 BAM, K6 via une cible neutre et cinq projections. Références K6 direct, REF seul, K4 et K3 évaluées hors jeu. | [Gobelin `6A6C5BA7…`](../output/hfv2-gobelin-irenicus-20261207-v1/installation.json) · [Guerrière `54383EFB…`](../output/hfv2-chfb1-steam-20261207-v1/installation.json) · [Comparaison des projections](../output/hfv2-chfb1-steam-20261207-v1/comparaison-projection.json) · [Sélection K3/K4](../output/hfv2-acceleration-character-20261207-v1/selection-palettes.json) |
| Topaz Art & CG ×2 + Q3M K6 | Guerrière `CHFB1`, 23 BAM, 10 323 frames. Six cibles directes, guide xBR et palettes dynamiques. | [Catalogue `C597227E…` et reçu](../output/art-cg-q3m-chfb1-20261207-v1/installation.json) · [Script de branchement du pilote](../output/art-cg-q3m-chfb1-20261207-v1/installation.py) |

### Basculer le catalogue dans BG2EE

- Jeu et InfinityLoader fermés. Installation via `config://bg2ee_game_root`, catalogue `iee-assets/creature-sprites/CreatureSprites-XN.catalog`. Sauvegarder catalogue et INI actifs dans une nouvelle transaction. Vérifier le SHA-256 du candidat et la présence de ses feuilles content-addressed. Copier les feuilles manquantes avant la bascule atomique du catalogue et vérifier l’empreinte après relecture.
- **A/B complet Character brut ↔ Q3M.** Les catalogues `72D9B228…` et `886F2F62…` partagent les mêmes routes non-Character. Le premier est dans `characters-xbr-brut-gpu-20261207-v1/catalogue-test/`. Le second est dans le `catalogue-test/` de `characters-xbr-gpu-q3m-cpu-20261207-v1` et dans le `avant-installation/` du test brut. Les scripts `assembler-brut.py` et `installer-lot.py` montrent la transaction `install/restore` et contrôlent le SHA de départ. Le rétablissement du Q3M via le test brut emploie `assembler-brut.py restore` et attend que `72D9B228…` soit encore actif. [Script brut](../output/characters-xbr-brut-gpu-20261207-v1/assembler-brut.py) · [Script Q3M](../output/characters-xbr-gpu-q3m-cpu-20261207-v1/installer-lot.py)
- **Pilotes isolés.** Reprendre la transaction d’origine comme recette, ou remonter uniquement les routes voulues sur une copie du catalogue choisi pour le comparatif. Un catalogue pilote complet restauré tel quel replace aussi le reste du jeu dans son état historique. Pour `CHFB1`, conserver le routage privé de `0x6110` afin de préserver les autres consommateurs de ces BAM. Ne pas écraser un reçu historique en préparant une nouvelle installation. [HF V2 `CHFB1`](../output/hfv2-chfb1-steam-20261207-v1/installation.py) · [xBR `CHFB1`](../output/xbr-q3m-chfb1-20261207-v1/installation-xbr.py) · [Art & CG `CHFB1`](../output/art-cg-q3m-chfb1-20261207-v1/installation.py) · [HF V2 gobelin](../output/hfv2-gobelin-irenicus-20261207-v1/installation.py)

### Choisir le filtre HD du même catalogue

Éditer `[Shaders]` de `InfinityEngine-Enhancer.ini`, jeu et InfinityLoader fermés, puis relancer. Garder `CreatureSpriteFilterAnimation=0x0` pour la portée HD globale ou employer un ID comme `0x6110` pour cibler la guerrière. Conserver les shaders `fpDraw`, `fpSprite`, `fpSELECT` compatibles et le profil CreatureHD pour reproduire le rendu de ces essais. [Configuration Nearest documentée](DISPLAY_DEFAULT.md)

| A/B affichage sur xBR brut ×2 | `CreatureSpriteFilter` | `CreatureSpriteFilterFollowGame` | Résultat observé |
|---|---|---|---|
| Nearest fixe | `Nearest` | `false` | Défaut validé, RGB nearest et AA alpha de silhouette avec CreatureHD. |
| Linear fixe | `Linear` | `false` | Échantillonnage bilinéaire des textures HD. |
| Bascule via la case native Nearest | `Nearest` | `true` | DLL de test requise. Cochée = Nearest, décochée = Linear. Traces au dessin HD des deux états dans la même session, différence jugée peu visible. [DLL, INI et reçu](../output/sprite-nearest-menu-20261207-v1/installation.json) · [Journal](../output/sprite-nearest-menu-20261207-v1/verification-jeu.log) |
| Box | `Box` | `false` | Essayé globalement sur xBR ×2. Filtre de reconstruction du shader au redimensionnement à l’écran. [Référence du filtre Box ×2](families/playable-characters/6110-human-female-fighter/research/palette-q3m-p4-box-x2-20261001-v1/README.md) |
| Catmull-Rom | `CatmullRom` | `false` | Mode 2 confirmé au dessin de `0x6110` par la sonde P4. `NEAREST` dans `Composing…` décrit le sampler de base utilisé par la reconstruction Catmull-Rom. L’essai a été suivi du retour à Box. [Sonde P4](../output/sprite-catmull-q3m-probe-20261207-v1/p4-20261207T135242-1796651562013089.csv) · [Contrat de rendu](catmull-rom/README.md) |

Le BOX de préfabrication ReboutCX ×4 → ×2 intervient avant l’encodage. Le Box de l’INI intervient au rendu et se change sans régénérer les sprites. Essais historiques du filtre et des mipmaps dans les [recherches de la guerrière](families/playable-characters/6110-human-female-fighter/research/).

### Refaire les planches

- **Golem `0x7F07 / MGLCG12`.** Vanilla, ReboutCX brut et Q3M. Le banc à part compare xBR, ReboutCX et HF V2 comme producteurs de cibles pour le même Q3M, 40 poses × six palettes. Chronos cibles + ajustement respectifs : **1,08 + 1,06 s**, **7,86 + 1,09 s** et **210,13 + 1,11 s**. Guide commun **0,69 s**, chargement ReboutCX **4,49 s** en sus. Cibles et encodages conservés en NPZ. [Banc et fichiers](../output/golem-xbr-topaz-reboutcx-q3m-20261207-v1/) · [Planche du banc](../output/golem-xbr-topaz-reboutcx-q3m-20261207-v1/comparatif-golem-q3m.png)
- **Irenicus `0x7F37 / NIREG11`, frame 40 de face.** Colonnes de l’essai : vanilla, ReboutCX + Q3M, ReboutCX brut, xBR ×2 brut, xBR ×4 brut, Art & CG ×2, HF V2 ×2. Reprendre la même frame et le centrage natif. Lire xBR ×2 dans `index.sqlite → frame_lookup`, lire le Q3M dans le catalogue historique ci-dessous et réutiliser les PNG Topaz. Le ×4 brut et la colonne ReboutCX brute sont à régénérer si leurs exports locaux manquent. [Repérage des poses](../output/creatures-xbr2-sans-q3m-20261207-v1/comparatifs/irenicus-preview.png) · [Index xBR](../output/creatures-xbr2-sans-q3m-20261207-v1/README.md)
- **15 attentes synchronisées.** Vanilla ×1 agrandi au nearest, ReboutCX ×2 + Q3M historique, xBR ×2 brut, atlas PNG sans perte à taille commune. Le générateur utilise le cycle natif 18 de chaque BAM. Pour rejouer hors jeu sur le catalogue historique, reprendre la copie `C597227E…` d’avant l’installation des créatures xBR. Les 15 routes et leurs feuilles Steam ont été retrouvées dans cette copie. L’aperçu fixe, le générateur et son gabarit sont regroupés sous [comparatifs](../output/creatures-xbr2-sans-q3m-20261207-v1/comparatifs/).
- **Planche d’accueil à quatre sprites.** Les deux sprites de gauche sont le vampire et le golem en xBR brut. Composer les quatre dans le cadrage d’origine en gardant leurs tailles et ancrages d’affichage. [Sortie recalée](../output/sprites-accueil-xbr-20261207/sprites-accueil-xbr-meme-hauteur.png) · [Comparaison avec la référence](../output/creatures-xbr2-sans-q3m-20261207-v1/comparatifs/comparaison-quatre-sprites.png)

Commande de la planche d’attente, depuis la racine du dépôt. Le catalogue historique est lu hors jeu. Les feuilles restent lues dans le dossier Steam.

```powershell
@'
from pathlib import Path
import runpy

folder = Path("output/creatures-xbr2-sans-q3m-20261207-v1/comparatifs")
render = runpy.run_path(str(folder / "creatures-attente-build.py"))["main"]
render.__globals__["CATALOG"] = Path(
    "output/creatures-xbr2-ingame-20261207-v1/avant-installation/CreatureSprites-XN.catalog")
render(folder / "creatures-attente-template.html", folder / "creatures-attente-reprise.html")
'@ | python -B -
```

Pour un A/B d’affichage en jeu, conserver le même catalogue, sauvegarde, zoom et pose. Pour un A/B de production, conserver le filtre, les palettes, les cycles, les offsets et l’échelle de présentation. Noter le SHA du catalogue, le mode de filtre et le périmètre dans chaque capture.

## Recette retenue pour le pilote

- Topaz Gigapixel AI 8.4.1, High Fidelity V2 ×2, netteté 10, débruitage 1, compression 1. RTX 5090 via TensorRT pour `ghqv2_ldn` et le réseau couleur `gclc` (`rt1200-10800`, échelle ×2). `-d 0` sélectionne la carte, le journal `Loading tensorrt backend` confirme le moteur effectif. Utiliser deux instances `-p 8` sur des lots disjoints. [Poids officiels référencés par Topaz Community](https://community.topazlabs.com/t/gigapixel-v8-4-2/92086/394)
- HF V2 fournit les cibles RGB. Le guide xBR ×2 fournit la silhouette, l’ombre et les classes d’indices. Encoder les fractions de palette dans Q3M pour garder les couleurs dynamiques en jeu. Reprendre le profil Character et les six palettes exactes `REF`, `DEFAULT`, `LATIN1`, `LATIN2`, `LATIN3` et `LATIN4` du plan source. Conserver géométrie, centres, cycles, transparence, indices réservés, dépendances de palette et composition native des couches. [Contrat Q3M Character](../pipeline/SPRITES_PRODUCTION_Q3M_X2.md#recette-character-acquise) · [Plan source](index/palette-work-plan.json)
- Pilote `CHFB1` sur demande utilisateur : un HF V2 neutre par pose, puis cinq cibles dérivées. Pour chaque pixel de guide d’indice `i`, transférer l’écart RGB `HF_V2_REF − palette_REF[i]` vers `palette_k[i]`, borner le résultat, puis ajuster Q3M sur les six cibles. Le lot complet à six rendus par pose sert de référence hors jeu.
- Fournir un cache HF V2 identifié par la recette, l’échelle et les entrées exactes. Reprendre le mapping du plan existant pour l’assemblage. [Pipeline Character et cache](../pipeline/PALETTE_PLAYABLE.md)

## Essais et mesures

Les liens vers `output/` pointent vers des artefacts locaux ignorés par Git.

| Essai | Résultat et statut |
|---|---|
| Gobelin à la hache `0xE400` | 20 BAM, 1 528 poses, **1 min 29 s** de rendu TensorRT. Un rendu neutre par pose et cinq projections de teintes adaptées à sa palette fixe. Installation Steam vérifiée et premier retour utilisateur favorable. Les archers servent de référence avec le patch courant. [Reçu](../output/hfv2-gobelin-irenicus-20261207-v1/installation.json) · [Comparatif CPU/GPU](../output/hfv2-gobelin-irenicus-20261207-v1/comparatif-hfv2-cpu-gpu.png) |
| Débit Character | 64 poses `CHFB1` × six palettes, soit 384 images. Une instance `-p 8` prend **24,4 s**, une instance `-p 24` prend **24,5 s** et deux instances `-p 8` prennent **15,8 s**, soit **24,3 images/s**. RGB identique sur les 384 sorties. [Chronos](../output/hfv2-acceleration-character-20261207-v1/temps.txt) · [Identité RGB](../output/hfv2-acceleration-character-20261207-v1/identite-rgb.json) |
| Réduction des palettes | Sélection sur 32 poses, mesure sur 32 autres. K4 (`REF`, `DEFAULT`, `LATIN3`, `LATIN4`) augmente l’erreur OKLab de **1,4 %** en moyenne par rapport à K6 sur les six teintes, jusqu’à **+8,5 %** sur une teinte. K3 (`DEFAULT`, `LATIN3`, `LATIN4`) augmente l’erreur moyenne de **3,3 %**. Variantes de recherche à évaluer en jeu si reprises. [Mesures](../output/hfv2-acceleration-character-20261207-v1/selection-palettes.json) |
| Projection `CHFB1` | 64 poses. Erreur couleur OKLab moyenne par rapport aux cibles HF V2 directes des six teintes : **0,0406** en K6 direct, **0,0488** avec le transfert d’écart RGB et **0,0507** avec un ajustement sur `REF` seul. [Projection](../output/hfv2-chfb1-steam-20261207-v1/comparaison-projection.json) · [Ajustement `REF` seul](../output/hfv2-acceleration-character-20261207-v1/qualite.json) |
| Diagnostic visuel `CHFB1` | Capture Steam `20261207111829_1.jpg`. Les traces de la session confirment les nouvelles feuilles `0x6110`. Sur trois poses relevées dans le journal, le grain de la peau et des cheveux apparaît déjà dans HF V2 neutre brut et reste visible après l’encodage à six rendus. Comparaison hors jeu en palette `REF`. [Planche](../output/hfv2-chfb1-steam-20261207-v1/diagnostic-capture-steam.png) |
| xBR ×2 avec mélange + Q3M K6 | Test Steam `0x6110 / CHFB1`, 23 BAM et 10 323 frames relues par le lecteur natif. xBR produit les six cibles RGB avec mélange activé. Le guide xBR indexé conserve les classes, la transparence et l’ombre. Le retour arrière du test restaure le catalogue HF V2. [Planche](../output/xbr-q3m-chfb1-20261207-v1/comparatif-xbr-q3m.png) · [Inventaire](../output/xbr-q3m-chfb1-20261207-v1/essai.json) · [Lecture native](../output/xbr-q3m-chfb1-20261207-v1/verification-native.txt) |
| Art & CG ×2 + Q3M K6 | 15 065 cibles Art & CG calculées sur RTX 5090, netteté 1 et débruitage 1. Modèle `ggi-v2`, TensorRT `rt1200-10800`, blocs de 192 px. Reprise avec une seule instance et TensorRT seul après interruption des deux instances. Guide xBR du corps, six rendus directs par pose, 23 BAM et 10 323 frames relues par le lecteur natif. [Reçu](../output/art-cg-q3m-chfb1-20261207-v1/installation.json) · [Lecture native](../output/art-cg-q3m-chfb1-20261207-v1/verification-native.txt) |

| Périmètre monde | Volume | Estimation du rendu HF V2 sur RTX 5090 |
|---|---|---|
| `0x6110 / CHFB1`, corps sans armure | 23 BAM, 10 323 frames natives, 2 511 poses uniques à inférer | K6 direct mesuré **9 min 16 s** pour 15 065 images. Avec un seul rendu par pose, **environ 1 min 45 s** estimées à 24,3 images/s. |
| `0x6110` complet, corps, armures, casques, boucliers et armes | 656 BAM, 178 360 frames natives, 93 868 tâches d’encodage nécessitant des cibles HF V2 avant déduplication RGB | **6 h 25** en K6. Extrapolation du débit `CHFB1`. |

Temps d’encodage et d’assemblage HF V2 Character à mesurer séparément. La déduplication des RGB exacts économise une cible sur `CHFB1` et environ 0,3 % des cibles K6 sur `0x6110` complet. [Couverture native `0x6110`](families/playable-characters/6110-human-female-fighter/research/palette-q3m-p3-20261001-v3-full-6110/README.md#perimetre-et-contrat)

## Premier test Character

1. Construire un candidat autonome ×2 pour `0x6110 / CHFB1` monde avec une cible HF V2 et cinq cibles dérivées par pose. Traiter les 23 BAM. Les feuilles d’origine desservent aussi `0x5010`, `0x5110`, `0x6010`, `0x6015` et `0x6115`. Prévoir un routage dédié pour `0x6110`, puis vérifier les feuilles et chemins des autres consommateurs. Les armures, équipements et paperdolls sont hors périmètre du pilote.
2. Vérifier la couverture, les cycles et centres, les classes xBR et la reconstruction des couleurs. Pour une installation de test demandée, sauvegarder le catalogue Steam actif au moment de l’opération, jeu et InfinityLoader fermés. Vérifier le catalogue relu et conserver le reçu de retour arrière du pilote.
3. Comparaison utilisateur avec le rendu Q3M courant. Contrôler repos, marche, attaque, plusieurs directions, couleurs personnalisées très différentes, ombre et stabilité des détails en mouvement. Consigner le verdict en jeu avant de décider d’étendre le test aux armures et équipements. Garder K4 et K3 en réserve comme variantes comparables, avec K6 pour référence.

Suivre séparément génération, décision QA, installation et release dans les [index sprites](index/README.md). Le [suivi Q3M courant](SUIVI_Q3M.md) reste le point d’entrée pour les productions précédentes.
