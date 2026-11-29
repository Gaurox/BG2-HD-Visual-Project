# Transitions vidéo BRIDGE01

Le lecteur partagé utilise des profils codés dans `bridge_transition.cpp`. Chaque profil définit
le rectangle monde, le format média et les indices de tuiles servant de déclencheur.

## Contrat AR1300 / BRIDGE01

| Élément | Valeur |
|---|---|
| Zone / objet | `AR1300` / `BRIDGE01` |
| Rectangle monde x1 | `(2848, 1984)`, `512 × 512` |
| Média | `2048 × 2048` BGRA, 124 frames, 24 fps |
| File décodée | 8 frames maximum |
| Activation | `EnableBridgeTransitionPreview=false` par défaut |
| Implémentation | `src/iee/bridge_transition.*` |
| Assets | `assets/bridge-transition/` |

Fichiers attendus, dont les noms sont codés dans `bridge_transition.cpp` :

```text
BRIDGE01-classic-2048-audio.mp4
BRIDGE01-classic-2048-reverse.mp4
BRIDGE01-classic-audio.wav
BRIDGE01-classic-audio-reverse.wav
BRIDGE01-classic-2048-closed.bgra
BRIDGE01-classic-2048-open.bgra
```

CMake copie ce dossier vers `iee-assets/bridge-transition/` dans `release_bundle` et à
l'installation.

## Signal et lecture

- Le hook observe les indices finaux de tuiles primaire/secondaire réellement rendus, pas le clic
  du levier ; scripts et chargements de sauvegarde suivent ainsi le même chemin.
- Les cellules persistantes/ambiguës sont ignorées et un état identique ne redéclenche pas la
  transition.
- Une inversion en cours reprend depuis la phase logique courante dans la vidéo opposée.
- Les endpoints BGRA lossless évitent un flash pendant le seek ou au repos.
- Media Foundation décode sur un worker borné ; MCI lit les WAV avant/arrière séparés.
- Le rendu se fait après le map flush dans la cible active, avant la composition HUD/menus.
- Les objets GL appartiennent au thread de rendu et sont recréés au changement de contexte.

Le média classique utilise la correction colorimétrique, le gain spatial 8×8 et le feather de
bord codés dans `bridge_transition.cpp`.

Le média préétalonné ajoute `BRIDGE01-pregraded-2048.alpha` (2048² octets, un octet par pixel,
première ligne en haut). Le renderer applique ce masque aux deux vidéos et lit l'alpha des
BGRA de maintien. Les couleurs sont ajustées au montage sur le terrain AR1300 réellement
installé. La fermeture utilise `BRIDGE01-close.wav`, nom court accepté par MCI.

## AR1300 v2 validée sur Steam dev

- [Décision QA et empreintes des ressources](../../../../maps/AR1300/qa/ar1300-bridge-video-20261128-v2.json).
- [Production vidéo v2](../../../../maps/AR1300/runs/ar1300-bridge-video-20261128-v2/prepare_video.py).
  À 512 px, l'enveloppe de la chaîne droite, de son attache et du tablier reste opaque pendant
  les 124 images. Le fondu s'applique au décor autour de cette enveloppe. Les images 17–19 et
  85–86 (indices base 0) sont reconstruites pour supprimer les flashs de la source.
- [Production des cinq PVRZ du décor ouvert](../../../../maps/AR1300/runs/ar1300-bridge-video-20261128-v1/patch_map.py).
  Les recadrages `map-closed.png` et `map-open.png` proviennent des tilesets décodés.

## AR0204 / BRIDGE01

- `RIFTG01.DLG` pose `BridgeOpen=1` dans `AR0204`. `AR0204.BCS` appelle `CloseDoor("Bridge01")`.
  C'est le passage primaire → secondaire au rendu qui lance la vidéo sélectionnée.
- Rectangle monde x1 `(3344, 2224)`, `288 × 288`. MP4 intra `1152 × 1152`, 124 images à 24 i/s.
- Médias de test Steam dev dans `iee-assets/bridge-transition/AR0204/`.
  `close.mp4/.wav` = énigme résolue, `open.mp4/.wav` = sens inverse.
  `start.bgra` = primaire, `end.bgra` = secondaire, `matte.alpha` = masque local.
- Endpoints BGRA exacts pendant l'amorçage et aux deux extrémités de la lecture.
- Préparation et installation dans `maps/AR0204/runs/ar0204-bridge-video-20261129-v1/`.
  [Vidéo et son validés en jeu sur Steam dev](../../../../maps/AR0204/qa/ar0204-bridge-video-20261129-v1.json).
- Verrou de marche AR0204 sur Steam BG2EE 2.7.3.0. Clic sol ignoré et marche du groupe suspendue
  pendant la lecture. Relâchement à la fin, à l'échec de décodage ou à la sortie de zone.
  [Verrou validé en jeu](../../../../maps/AR0204/qa/ar0204-bridge-movement-20261129-v1.json).
- Cadrage AR0204 sur Steam BG2EE 2.7.3.0. Masquage H natif, glisse de 420 ms vers `(3488, 2368)`
  au zoom courant, pose initiale pendant la glisse, vidéo et WAV après centrage.
  Restauration de l'état HUD initial et maintien du cadrage final. [Validé en jeu](../../../../maps/AR0204/qa/ar0204-bridge-framing-20261129-v1.json).

## AR2806 / VINE 3

- `VINE3.BCS` consomme `MISCB4` à l’approche et ouvre le passage. Le lecteur intercepte
  le changement de tuiles natif et conserve la pose fermée pendant les 5 s de lecture du
  texte, le dézoom et le panoramique. La vidéo démarre après 350 ms de vue stable.
- Ordre de dessin · terrain → vidéo → sprites. Fin normale · retour du HUD et du contrôle,
  conservation du dernier cadrage. Une sauvegarde où le pont est déjà ouvert ne relance pas la scène.
- Rectangle monde x1 `(48, 1488, 1248, 1248)`, 124 images à 24 i/s, nearest sur le terrain x4.
  [QA Steam dev](../../../../maps/AR2806/qa/ar2806-vine3-video-20261129-v1.json).
  [Candidat du composant 2900](../../../../releases/BG2-HD-Upscale/manifests/ar2806-vine3-release-candidate.json).
- MSVC + Ninja sous Windows FR · `chcp 65001` avant configuration et compilation. Après un
  changement des structures de manifeste, vérifier que `ninja -t deps` liste les headers des
  objets concernés. Repartir d’un dossier neuf si les dépendances sont absentes.

## Modifier correctement

1. Produire un nouveau jeu de fichiers hors du dossier scellé (six en mode classique, sept en
   mode préétalonné) et fixer leurs hashes et leur provenance dans le run de production.
2. Vérifier dimensions, cadence, endpoints, sens et audio.
3. Modifier ensemble constantes, assets et tests ; ne pas présenter le changement comme une simple
   mise à jour de contenu.
4. Construire un candidat renderer transactionnel et utiliser un reçu neuf.
5. QA : ouverture, fermeture, inversion live, chargement dans chaque état, zoom/dézoom, pause,
   HUD, inventaire et menus plein écran.
6. Intégrer au bundle release uniquement après décision explicite.

Le média livré est actuellement le resize classique 2048. Une variante SeedVR n'est pas approuvée
par déduction et doit suivre le cycle complet ci-dessus.
