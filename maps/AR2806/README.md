# AR2806 — Arbre de Vie

[Documentation générale des animations personnalisées](../custom-animations/README.md).

## Parasites en attente

- Les objets WED `CREAT 1/2/3` utilisent deux poses fixes. Fermé = vivant, ouvert = mort.
  `AR2806.BCS` appelle `OpenDoor("Creature1")`, `Creature2` ou `Creature3` quand le global
  correspondant `Parasite1/2/3` vaut `3`.
- Steam dev · La boucle opaque recouvre la pose fixe avant le rendu des joueurs. P2 et P3
  utilisent les trois polygones WED natifs de leur pose vivante pour masquer les joueurs.
- Steam dev · `CREAT1..3/{idle,death}.mp4`, H.264 CRF 23, GOP 24, 56 images à 24 i/s.
  Le lecteur décode les boucles et les morts en arrière-plan avec tampon borné. PCM positionnels d’origine.
  [Validé en jeu le 1er décembre](qa/ar2806-parasites-h264-20261201-v1.json).
  [Installation H.264 et sauvegarde des BC1](../../backups/bridge-transition/AR2806-parasites-H264-20261130T231814025772Z/installation.json).
- Rendu P1/P2/P3 validé par l’utilisateur le 2026-11-29. Audio positionnel Steam dev
  pour les trois. Gain par distance au personnage le plus proche et au centre caméra · plein
  jusqu’à 128 px x1, décroissant jusqu’à zéro à 384 px x1.
- [Médias validés](runs/ar2806-parasites-idle-validated-20261129-v1/media.json) ·
  [Validation utilisateur et installation](qa/ar2806-parasites-idle-validated-20261129-v1.json).
- Reproduction depuis les clips locaux archivés ·
  `python -B maps/AR2806/runs/ar2806-parasites-idle-validated-20261129-v1/prepare_media.py`.
  Sortie `runtime/CREAT1..3/{idle.bc1,idle.pcm}`, vérifiée par SHA-256.
- À l'ouverture de l'objet WED, arrêter la boucle et jouer la transition de mort
  du parasite concerné. Les tuiles natives affichent ensuite la pose morte.

| WED | Patch HD hors jeu | Rectangle dans la carte x1 `x, y, largeur, hauteur` |
|---|---|---|
| `CREAT 1` | [Fond v2](runs/ar2806-parasite1-idle-20261129-v2/fond-HD-extension-nord.png) | `1216, 0, 384, 256` · ignorer les 256 premières lignes HD hors carte |
| `CREAT 2` | [Fond v1](runs/ar2806-parasite2-idle-20261129-v1/fond-HD.png) | `1024, 1152, 448, 512` |
| `CREAT 3` | [Fond v1](runs/ar2806-parasite3-idle-20261129-v1/fond-HD.png) | `3648, 1728, 448, 448` |

### Mort des parasites

- Sources locales `animations/CREATx/sources/PxD/` · MP4 originaux, métadonnées MiniMax et PNG START/END.
- [Manifeste P1](runs/ar2806-parasite1-death-20261129-v1/media.json) ·
  [Manifeste P2/P3](runs/ar2806-parasites23-death-20261129-v1/media.json).
  `prepare_media.py` produit `CREATx/{death.bc1,death.pcm}`, 56 images à 24 i/s.
  Les premières et dernières images rejoignent les références natives sur 4 images.
- Passage WED secondaire → primaire · lecture unique sous les joueurs, son positionnel
  comme en attente. Une sauvegarde où le parasite est déjà mort affiche la pose native.
- P1 · [validation utilisateur](qa/ar2806-parasite1-death-20261129-v1.json).
- P2/P3 · [validation utilisateur](qa/ar2806-parasites23-death-20261129-v1.json) · `install_deaths.py <DLL>` ·
  [reçu Steam dev et retour arrière](../../backups/bridge-transition/AR2806-CREAT2-CREAT3-death-20261129T173055693844Z/installation.json).

### Essais locaux P2

[Base et audio mono](runs/ar2806-parasite2-idle-mask-20261129-v1/README.md) ·
[Masque v4](runs/ar2806-parasite2-idle-mask-20261129-v4/README.md) ·
[Masque Bria Balanced](runs/ar2806-parasite2-idle-bria-20261129-v1/README.md).

## VINE 1 à 4

- Steam dev · VINE 2 x4 [validée le 30 novembre](qa/ar2806-vine2-x4-20261130-v1.json) · [reçu des fondus à 500 ms](../../backups/bridge-transition/AR2806-VINE2-fades-20261130T223900498651Z/installation.json).
- VINE 1, 3 et 4 · lot x4 à faire sur demande · [recette de reprise](#reprise-vine-1-3-et-4-en-x4). Le [reçu caméra et mouvement](../../backups/bridge-transition/AR2806-vines-camera-20261130T214216658576Z/installation.json) documente la base du lot.
- [Production](runs/ar2806-vines-20261130-v1/media.json) · MP4 à 24 i/s, WAV PCM 48 kHz · VINE 1, 2 et 4 à 124 images, VINE 3 à 125 (5,208 s) · poses, masque et cadrage de [VINE 3 validée](runs/ar2806-vine3-video-20261129-v1/media.json) conservés.
- Script natif · passage sur le déclencheur avec `MISCB4` · lecture du texte 5 s · cadrage · vidéo sous les sprites · retour du HUD et maintien de la vue finale.
- Caméra VINE · mise à jour avant `RenderZoomed` / `DrawBeginScaled` · projection commune au terrain et aux parasites. Marche du groupe · séquence `WALK` → `READY` pendant le verrou, trajet conservé par le moteur.
- Installation · `iee-assets/bridge-transition/AR2806/VINE1..4/` · les cinq fichiers à la racine restent utilisables par l’ancien renderer pour VINE 3.

### Reprise VINE 1, 3 et 4 en x4

Traiter les trois branches en un lot Steam dev à la prochaine demande. Référence · [VINE 2 validée](qa/ar2806-vine2-x4-20261130-v1.json) · MP4 **6 989 463 octets**, WAV **992 078 octets**, **4096 × 1792**, 124 images, 24 i/s.

| Asset | Source sous `animations/` | Rectangle monde x1 `(x, y, l, h)` | Vidéo x4 · 24 i/s |
|---|---|---|---|
| VINE 1 | `VINE1/sources/VINE1/VINE1.mp4` | `(480, 128, 832, 832)` | 3328 × 3328 · 124 images |
| VINE 3 | `VINE3/sources/VINE3/VINE3.mp4` | `(48, 1488, 1248, 1248)` | 4992 × 4992 · 125 images · 5,208 s |
| VINE 4 | `VINE4/sources/VINE4/VINE4.mp4` | `(2064, 1952, 1312, 576)` | 5248 × 2304 · 124 images |

1. **Upscale temporel** · copier le [workflow API exact de VINE 2](recipes/vine2-seedvr2-video-x4.api.json). Changer le fichier source (nœud 21), la sortie (23), `resolution` = petit côté x4 et `max_resolution` = grand côté x4 (10). SeedVR2 Video 3B FP16 · seed 42 · lot 9, chevauchement temporel 3 · LAB · SDPA · VAE en tuiles · sortie maître ProRes. VINE 3 · source 141 images, sélection à 125 avec première et dernière conservées selon `np.rint(np.linspace(0, 140, 125))` de la [préparation existante](runs/ar2806-vines-20261130-v1/prepare_media.py).
2. **Encodage final** · encoder le maître x4 avec le [profil obligatoire H.264 CRF 23, GOP 24](../custom-animations/README.md#encodage-h264-obligatoire). Le poids suit la définition et la durée du clip. Installer la copie exacte du MP4 final avec son WAV PCM 48 kHz déjà préparé.
3. **Renderer** · dans [bridge_transition.cpp](../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/bridge_transition.cpp), étendre le chemin x4 de VINE 2 aux trois branches · rectangle monde et WED existants · masque x1 agrandi en mémoire · fondus de 500 ms à chaque extrémité · tuiles fermées jusqu’à l’opacité pleine, tuiles ouvertes avant le fondu de sortie. Préserver texte 5 s, caméra, audio, blocage du groupe et vue finale. Conserver VINE 2 comme référence installée.
4. **Dimensions et test** · VINE 3 et VINE 4 dépassent la limite actuelle de 4096 px par côté du renderer. Tester le décodage Media Foundation RGB32 et la reprise à une image précise sur les dimensions cibles. Adapter le renderer au flux complet si le lecteur l’accepte. Si nécessaire, garder toute la définition x4 avec panneaux H.264 synchronisés (VINE 3 en 2 × 2, VINE 4 en 2 × 1), mêmes images clés et budget de débit total réparti par surface. Vérifier format, définition, cadence, compte d’images et poids · jeu et InfinityLoader fermés pour l’installation · sauvegarde des fichiers remplacés, reçus et SHA-256 · vérification de la définition affichée dans le journal après déclenchement.

### Test en jeu

Charger une sauvegarde où la branche visée est rétractée. Se placer sur le déclencheur natif pour vérifier le texte et le cadrage.

```lua
C:CreateItem("MISCB4", 1)
C:Eval('MoveBetweenAreas("AR2806",[3736.308],2)',0)
```

Dans AR2806, raccourcis pour isoler le rendu vidéo. Saisir une commande à la fois.

```lua
C:SetGlobal("Vine1Open","GLOBAL",1)
C:SetGlobal("Vine2Open","GLOBAL",1)
C:SetGlobal("Vine3Open","GLOBAL",1)
C:SetGlobal("Vine4Open","GLOBAL",1)
```
