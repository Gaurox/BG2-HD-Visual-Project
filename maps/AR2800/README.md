# AR2800 · Grille de Suldanessellar

- `GATE02`, objet WED 3. Tuiles secondaires fermées, primaires ouvertes. `SUELF13.DLG` déverrouille la grille puis appelle `OpenDoor("Gate02")`.
- [Production V2](runs/ar2800-gate02-video-20261129-v2/media.json) · MiniMax natif 1920 × 2560, 73 images à 24 i/s, WAV issu du nouveau clip · [QA Steam dev acceptée](qa/ar2800-gate02-video-20261129-v2.json).
- Monde x1 `(2280, 928, 480, 640)` · montage avant les sprites dès l’ouverture WED · état des portes, collisions et script natifs.
- `animations/GATE02/sources/po1-hd/` · MP4 original sans métadonnées ComfyUI embarquées · deux références HD.
- [Production V1](runs/ar2800-gate02-video-20261129-v1/media.json) · source 480 × 640 puis SeedVR2 7B FP16 x4 · [QA Steam dev historique acceptée avec réserve visuelle](qa/ar2800-gate02-video-20261129-v1.json).
- [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar2800-gate02-release-candidate.json) · composant `2840 / map-ar2800`.
- Nuit (AR2800N) · `night-ratio.bgra` multiplié dans le shader, DLL `8e1eb2cc1` · [run](runs/ar2800-gate-night-20261212-v1/make_night_ratio_v2.py) · [QA avec réserve](qa/ar2800-gate02-night-20261212-v1.json) · [candidat nuit](../../releases/BG2-HD-Upscale/manifests/ar2800-gate02-night-release-candidate.json). La DLL ne joue l’ouverture que si elle a vu la grille fermée à l’écran.

## Test Steam dev

```lua
C:MoveToArea("AR2800")
C:Eval('MoveViewPoint([2520.1248],0)')
C:Eval('CloseDoor("Gate02")')
```

Reprendre le jeu jusqu’à la pose fermée, puis saisir les commandes suivantes et reprendre le jeu.

```lua
C:Eval('Unlock("Gate02")')
C:Eval('OpenDoor("Gate02")')
```

Parcours naturel sur une sauvegarde avec la grille fermée. Convaincre le guerrier elfe à côté de la grille. Rechercher `AR2800`, `GATE02` et `native-wed-state` dans le journal moteur.
