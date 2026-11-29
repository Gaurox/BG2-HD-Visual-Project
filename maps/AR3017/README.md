# AR3017 · Cloche de Carston

- `GLASS01`, objet WED 6 · primaire intact, 1 polygone d’occlusion · secondaire brisé, 0 polygone.
- `GORBEL.DLG` pose `BellJar=1` après « Six fois. ». `AR3017.BCS` lance `CUT210A`, qui appelle `CloseDoor("Glass01")`.
- V1 · [médias et géométrie](runs/ar3017-glass01-video-20261129-v1/media.json) · 1024 × 1024, 73 images à 24 i/s · monde x1 `(3168, 1952, 256, 256)`.
- Terrain → vidéo → sprites. Différer l’état WED brisé jusqu’à l’image 16 (base zéro), avec délai maximal de 1250 ms. Bruitages, effets, sprite et actions de cinématique natifs.
- [QA Steam dev acceptée](qa/ar3017-glass01-video-20261129-v1.json) · depuis une sauvegarde avec la cloche intacte, `C:MoveToArea("AR3017")`, `C:CreateItem("PLOT04D", 1)`, cliquer sur la cloche puis choisir « Six fois. ».
- [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar3017-glass-release-candidate.json) · composant `3920 / map-ar3017`.
