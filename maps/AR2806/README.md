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
- VINE 1, 3 et 4 · Steam dev x4 · [lecture observée](qa/ar2806-vines-x4-playback-20261201-v1.json) · [candidat r16](../../releases/BG2-HD-Upscale/manifests/custom-animation-h264-release-candidate-v2.json) · [production x4](recipes/ar2806-vines-seedvr2-x4-20261201-v1.json) · [reçu et retour arrière](../../backups/bridge-transition/AR2806-vines-x4-20261201T030222348095Z/installation.json).
- [Production](runs/ar2806-vines-20261130-v1/media.json) · MP4 à 24 i/s, WAV PCM 48 kHz · VINE 1, 2 et 4 à 124 images, VINE 3 à 125 (5,208 s) · poses, masque et cadrage de [VINE 3 validée](runs/ar2806-vine3-video-20261129-v1/media.json) conservés.
- Script natif · passage sur le déclencheur avec `MISCB4` · lecture du texte 5 s · cadrage · vidéo sous les sprites · retour du HUD et maintien de la vue finale.
- Caméra VINE · mise à jour avant `RenderZoomed` / `DrawBeginScaled` · projection commune au terrain et aux parasites. Marche du groupe · séquence `WALK` → `READY` pendant le verrou, trajet conservé par le moteur.
- Installation · `iee-assets/bridge-transition/AR2806/VINE1..4/` · les cinq fichiers à la racine restent utilisables par l’ancien renderer pour VINE 3.

### Reprise VINE 1, 3 et 4 en x4

| Asset | Rectangle monde x1 `(x, y, l, h)` | Vidéo x4 · 24 i/s | Octets MP4 |
|---|---|---|---:|
| VINE 1 | `(480, 128, 832, 832)` | 3328 × 3328 · 124 images | 79 941 413 |
| VINE 3 | `(48, 1488, 1248, 1248)` | 4992 × 4992 · 125 images | 75 364 526 |
| VINE 4 | `(2064, 1952, 1312, 576)` | 5248 × 2304 · 124 images | 62 455 826 |

- Maîtres ProRes · [workflow SeedVR2 de VINE 2](recipes/vine2-seedvr2-video-x4.api.json) · 3B FP16, seed 42, LAB, VAE en tuiles · VINE 1 et 4 en lots de 9, chevauchement de 3.
- VINE 3 · deux bandes 704 × 1248 x1 · 640 px x4 de raccord horizontal · deux segments temporels, raccord sur 13 images · lots SeedVR2 de 5, chevauchement de 1 · 141 → 125 images à 24 i/s, durée 5,208 s · première et dernière images conservées.
- MP4 vidéo seule · lot historique H.264, GOP 24 · décodage Media Foundation NV12 et reprises exactes vérifiés. [Profil obligatoire pour les nouveaux encodages](../custom-animations/README.md#encodage-h264-obligatoire).
- Renderer · conversion NV12 → RGB sur GPU, masque à l’échelle x1, fondus entrée et sortie 500 ms · tuiles fermées jusqu’à l’opacité pleine · texte 5 s, caméra, WAV et comportement du groupe existants.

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
