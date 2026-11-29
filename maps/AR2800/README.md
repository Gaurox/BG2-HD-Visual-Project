# AR2800 · Grille de Suldanessellar

- `GATE02`, objet WED 3. Tuiles secondaires fermées, primaires ouvertes. `SUELF13.DLG` déverrouille la grille puis appelle `OpenDoor("Gate02")`.
- [Production V1](runs/ar2800-gate02-video-20261129-v1/media.json) · monde x1 `(2280, 928, 480, 640)` · 1920 × 2560, 73 images à 24 i/s, WAV issu de MiniMax. Montage avant les sprites dès l’ouverture WED. État des portes, collisions et script natifs.
- `animations/GATE02/sources/po1/` · MP4 vanilla 480 × 640 sans métadonnées ComfyUI embarquées, deux PNG d’entrée vanilla, upscale SeedVR2 7B FP16 x4.
- [QA Steam dev acceptée avec réserve](qa/ar2800-gate02-video-20261129-v1.json) · ouverture observée dans le journal · réserve sur la qualité visuelle.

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
