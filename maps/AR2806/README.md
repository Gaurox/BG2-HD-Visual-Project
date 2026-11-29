# AR2806 — Arbre de Vie

[Documentation générale des animations personnalisées](../custom-animations/README.md).

## Parasites en attente

- Les objets WED `CREAT 1/2/3` utilisent deux poses fixes. Fermé = vivant, ouvert = mort.
  `AR2806.BCS` appelle `OpenDoor("Creature1")`, `Creature2` ou `Creature3` quand le global
  correspondant `Parasite1/2/3` vaut `3`.
- Steam dev · La boucle opaque recouvre la pose fixe avant le rendu des joueurs. P2 et P3
  utilisent les trois polygones WED natifs de leur pose vivante pour masquer les joueurs.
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

## VINE 3

Transition de croissance de la branche. [Manifeste de production](runs/ar2806-vine3-video-20261129-v1/media.json).
