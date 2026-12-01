# AR2102 · Métamorphose d’Adalon

- Source retenue : `adalon2.mp4` · [production](runs/ar2102-adalon-video-20261201-v1/media.json) · H.264 CRF 23, GOP 24, 1344², 124 images à 24 i/s · WAV PCM 48 kHz.
- Déclenchement : rendre les vrais œufs `MISC9T` à Adalon · `UDSILVER.DLG` → `CUT44C.BCS` → variable de zone `HDADALON`.
- Rendu : vidéo sous les sprites, acteur `UDSILVER` masqué jusqu’après la dernière image affichée · raccord direct au sprite humain · fondu de sortie 0 ms.
- Steam dev : [validation utilisateur](qa/ar2102-adalon-20261201-v1.json) · [reçu médias et script](../../backups/bridge-transition/AR2102-20261201T012920859717Z/installation.json) · [reçu de la DLL validée](../../backups/renderer/AR2102-no-fade-20261201T064350226853Z/installation.json).
- Retour arrière Steam dev : jeu et InfinityLoader fermés, utiliser `install_dev.py restore <reçu médias et script>`. Le script restaure la cinématique native et conserve le renderer commun.
- Release : composant `2670 / map-ar2102` · [candidat r16](../../releases/BG2-HD-Upscale/manifests/custom-animation-h264-release-candidate-v2.json) · patch WeiDU ciblé de `CUT44C.BCS`.
