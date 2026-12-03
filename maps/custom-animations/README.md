# Animations personnalisées de carte

[Registre de suivi](SUIVI.md) · [Index par zone et objet WED](index.json) · [Encodage H.264 obligatoire](#encodage-h264-obligatoire). Contrat du lecteur dans
[event-video-overlay-assets.md](../../engine/InfinityEngine-Enhancer/source-patchee/docs/event-video-overlay-assets.md).

Documentation par carte · [AR2806 — Arbre de Vie](../AR2806/README.md) ·
[AR3017 — Cloche de Carston](../AR3017/README.md).

| Chemin depuis la racine | Contenu |
|---|---|
| `maps/<ZONE>/animations/<OBJET>/sources/<CLIP>/` | MP4 MiniMax original, `metadata.json`, `workflow.json`, `api-prompt.json`, `prompt.txt`. `references/` pour les images d'entrée du clip retenu. |
| `maps/<ZONE>/runs/<RUN>/` | Médias préparés pour le lecteur, recette et géométrie monde. |
| `maps/<ZONE>/qa/` | Décisions utilisateur et reçus associés. |
| `releases/BG2-HD-Upscale/manifests/` | Candidats épinglés par SHA-256, inventaire strict des entrées de finalisation. |

```powershell
python -B pipeline/scripts/archive_minimax_event.py AR0204 BRIDGE01 <clip-original.mp4>
```

Les MP4 sources restent identiques aux sorties ComfyUI. Les fichiers texte sont extraits des tags
`workflow` et `prompt` embarqués. Les dossiers `sources/` restent dans le projet local, hors inventaire
release et hors sauvegarde de l’installateur.

Pour `AR1504 / TRAP01`, l’[index](index.json) associe les originaux séparés à la fermeture
(`00176`) et à l’ouverture (`00177`). Le [manifeste de production](../AR1504/runs/ar1504-trap-video-20261129-v1/media.json)
épingle les sources, médias, rectangle monde x1 et script. Le script de zone conserve les
déclencheurs et délais natifs. Les deux actions sonores du mur cèdent la place aux WAV synchronisés.

## Cadrage des images MiniMax

1. Extraire les deux états du décor HD dans le même repère carte, à la résolution native du
   tileset HD. Inclure la silhouette de l’asset dans les deux poses, toute sa course et les
   surfaces révélées ou masquées par son mouvement.
2. **Cadrer au plus près de l’asset animé.** Retenir un seul rectangle pour les deux poses.
   Garder juste assez de marge pour que les angles, extrémités et zones de contact restent
   visibles pendant le mouvement. Examiner les deux poses côte à côte avant l’export.
3. Choisir le ratio proposé par le workflow qui épouse le mieux cette zone, par exemple
   `4:3 (Standard)` pour le mur d’AR1504. Choisir une valeur simple de `megapixels` dont
   les dimensions contiennent le cadrage à sa résolution native. Ajuster les bords à ces
   dimensions en ajoutant le minimum de décor autour de l’asset. Si l’ajustement coupe un
   détail utile, essayer le format compatible immédiatement supérieur.
4. Découper sur des coordonnées entières, **sans rééchantillonnage**, et exporter deux PNG
   sans légende. Vérifier l’identité des dimensions et, si nécessaire, des pixels avec le
   rectangle source. Dans le workflow, vérifier que les images envoyées au conditionnement
   ont ces dimensions et que les nœuds de mise à l’échelle appliqués à ces images sont neutralisés.
5. Livrer les deux poses et donner systématiquement le **ratio**, la valeur de
   **`megapixels`**, le **`multiple`** et la **résolution `W × H`** du sélecteur utilisé.

Pour MiniMax H3 dans ComfyUI, le [`Resolution Selector` natif](https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_resolution.py#L503-L515)
calcule `scale = sqrt(megapixels * 1024**2 / (a * b))` pour le ratio `a:b`, puis
`W = round(a * scale / multiple) * multiple` et `H = round(b * scale / multiple) * multiple`.
Vérifier la valeur affichée dans le workflow utilisé. L’arrondi peut modifier le rapport
effectif `W:H` du préréglage. Pour un `4:3` exact, vérifier `3 * W == 4 * H`.

| Ratio du sélecteur | `megapixels` | `multiple` | Génération |
|---|---:|---:|---:|
| `4:3 (Standard)` | 1.2 | 32 | 1280 × 960 |
| `4:3 (Standard)` | 2.0 | 32 | 1664 × 1248 |
| `4:3 (Standard)` | 2.3 | 32 | 1792 × 1344 |
| `1:1 (Square)` | 2.0 | 32 | 1440 × 1440 |

- **AR1504 / `TRAP01`** — les deux références sont des recadrages directs en 1792 × 1344
  du décor HD. Le réglage `2.3` conserve le cadre élargi à l’échelle native. Le réglage
  `1.2` imposerait de resserrer le cadrage pour conserver les pixels natifs.
- **AR1300 / `BRIDGE01`** — `2.0` en `1:1` a généré
  [1440 × 1440](../AR1300/animations/BRIDGE01/sources/MiniMax_H3_00129_/metadata.json).
  La [préparation pour le jeu](../AR1300/runs/ar1300-bridge-video-20261128-v1/prepare_video.py)
  a ensuite porté la vidéo à 2048 × 2048.

## Ajouter une transition en jeu

| Étape | Points à consigner dans le run |
|---|---|
| Déclencheur | Lire la zone `.ARE`, son `.BCS` ou le dialogue. Relier le nom de script à l’objet WED, puis les tuiles primaires et secondaires aux deux poses. Écarter les indices aussi utilisés hors objet ou communs aux deux poses. |
| Références | Utiliser le même rectangle carte en pixels HD et son équivalent monde x1. Produire les deux PNG selon le [cadrage MiniMax](#cadrage-des-images-minimax). |
| Sources | Vérifier le sens sur les images décodées et le prompt. Archiver chaque original avec `archive_minimax_event.py` et conserver les PNG utilisés sous `references/`. Vérifier leurs SHA-256 contre les entrées `LoadImage` du workflow, lorsqu’ils sont présents. |
| Médias | Mesurer définition, cadence et nombre d’images avec `ffprobe`. Conformer les raccords aux poses HD natives. Appliquer le profil H.264 ci-dessous. Conserver le son séparé et les raccords BGRA/alpha requis par le lecteur. |
| Moteur | Réutiliser `bridge_transition.cpp`. Fixer dimensions, nombre d’images, rectangle monde x1 et indices WED. Pour deux clips indépendants, relancer le sens demandé depuis sa pose de départ. Pour une animation de décor traversable, préférer le rendu de fond avant les acteurs. Conserver le script, les collisions et les délais natifs. |
| Dev Steam | Reprendre [`prepare_media.py`](../AR1504/runs/ar1504-trap-video-20261129-v1/prepare_media.py) et [`install_dev.py`](../AR1504/runs/ar1504-trap-video-20261129-v1/install_dev.py). Fermer le jeu et InfinityLoader, sauvegarder le moteur remplacé, vérifier les hashes installés. Observer les deux changements d’état dans le journal et consigner l’acceptation utilisateur dans `qa/`. |

Pour AR1504, le script pilote `Wall01`, l’objet WED est `TRAP01` et le moteur voit les
tuiles 140 (fermé) et 33 (ouvert). Les clips font 39 images à 24 i/s, malgré les 4 s
indiquées dans les prompts. Exemple de test sur Steam dev.

```lua
C:SetGlobal("1504TrapStop","GLOBAL",0)
C:MoveToArea("AR1504")
```

## Encodage H.264 obligatoire

**Profil de livraison obligatoire pour tout nouvel encodage de vidéo personnalisée de carte** · MP4 H.264 vidéo seule, **deux passes à `10 750 kbit/s` (`-b:v 10750k`)**, à la définition du maître cadré et **24 i/s**. Même profil pour les clips ×4, boucles et transitions. Le CRF 23 correspond aux anciens encodages à qualité constante.

```powershell
$master = 'master.mov'
$sortie = 'open.mp4'
$journal = 'open-h264-10750k'  # Un préfixe propre à chaque clip.
$profil = @('-map', '0:v:0', '-an', '-c:v', 'libx264', '-preset', 'slow',
    '-refs', '3', '-b:v', '10750k', '-g', '24', '-sc_threshold', '0',
    '-bf', '0', '-threads', '6', '-pix_fmt', 'yuv420p')
ffmpeg -v error -xerror -nostdin -y -i $master @profil -pass 1 -passlogfile $journal -f null NUL
if ($LASTEXITCODE -ne 0) { throw 'Échec de la première passe H.264' }
ffmpeg -v error -xerror -nostdin -n -i $master @profil -pass 2 -passlogfile $journal -movflags +faststart $sortie
if ($LASTEXITCODE -ne 0) { throw 'Échec de la seconde passe H.264' }
```

- GOP fermé de 24 images, six images clés pour 124 images, trois pour 56 · 4:2:0 8 bits · conserver la colorimétrie du maître. Depuis des images RGB, conversion BT.709 en plage limitée.
- Débit cible distinct du poids obtenu · mesurer les octets après encodage. Conserver WAV/PCM séparé et durée de synchronisation.
- Vérifier `ffprobe` (H.264, définition et nombre d’images attendus, 24 i/s, zéro B-frame, positions des clés), décodage Media Foundation RGB32 et reprise à une image précise.
- Référence compacte · [VINE 2 ×4 validé en jeu](../AR2806/qa/ar2806-vine2-x4-20261130-v1.json), 6,99 Mo vidéo seule. Reprise du profil sur le cirque ×4, 38,95 → 9,47 Mo à 3 840 × 2 560, 158 images. Conserver les fichiers déjà approuvés à l’identique.

### Routage audio

- Curseur BG2EE **Effets sonores** pour tous les WAV/PCM des animations personnalisées. À 0 %, silence.
- Sons scriptés (`CUT86A`, `CUT55A`, `GLASS01`) via les effets natifs du jeu. Pistes synchronisées `open.wav`/`close.wav` en WAV PCM 16 bits mono ou stéréo, boucles et morts des parasites en PCM. Le mixeur du renderer prend le même volume BG2EE et conserve l’atténuation locale des parasites.

## Préparer un paquet de release

- Épingler la décision QA, le manifeste de production, le moteur validé et sa lignée,
  le contrat WED/TIS/PVRZ et les seuls médias runtime dans le
  [candidat AR1504](../../releases/BG2-HD-Upscale/manifests/ar1504-trap-release-candidate.json).
  Les références, clips originaux et métadonnées ComfyUI restent dans la production locale.
- Candidat local alpha.20 r16 · [lot H.264](../../releases/BG2-HD-Upscale/manifests/custom-animation-h264-release-candidate-v2.json) · quatre VINE x4, Adalon sans fondu et parasites · projection sur r15 avec `tools/project_custom_animation_h264.py --v2`.
- Naufrage de Saemon AR1607 → AR2300 · [candidat v2](../../releases/BG2-HD-Upscale/manifests/ar1607-shipwreck-release-candidate-v2.json) · WeiDU 4070 · `CUT41R` · moteur avec fondu de 8 images avant `SCRTXT03` · projection et validation du paquet Steam en attente.
- Bassin de Suldanessalar AR2804 → AR2805 · [candidat](../../releases/BG2-HD-Upscale/manifests/ar2804-basin-release-candidate.json) · WeiDU 2880 · `CUT55A` · projection et validation du paquet Steam en attente.
- Kalah AR0606 → AR0607 · [candidat](../../releases/BG2-HD-Upscale/manifests/ar0606-kalah-release-candidate.json) · composant WeiDU 2180 · surcouche r16 avec `python -B releases/BG2-HD-Upscale/tools/project_ar0606_kalah.py --stage <nouveau-dossier>` · validation du paquet sur Steam en attente.
- Sortie du donjon AR0603 → AR0700 · [candidat v5](../../releases/BG2-HD-Upscale/manifests/ar0700-promenade-release-candidate.json) · composant WeiDU 1050 · médias et ressources épinglés, patch `CUT01` et activation partagée AR0700 · projection et validation du paquet Steam en attente.
- Rattacher les médias au composant existant de la carte. Pour AR1504, `3290 / map-ar1504`
  installe les sept médias. Le patch WeiDU `COPY_EXISTING` retire les deux actions
  sonores natives de `AR1504.BCS` depuis le jeu installé et rend le script antérieur au
  retrait du composant. Le dépôt conserve la recette et les hashes, le paquet contient le patch.
- Livrer un moteur partagé. AR1300 et AR1504 utilisent la propriété INI et le journal
  historiques `map-ar1300`. Le premier composant active, le retrait du dernier restaure.
  La présence du masque de l’autre composant garde l’activation lors d’un retrait partiel.
  Si AR0204 est sélectionné plus tard, l’ajouter à cette gestion commune.
- Recompiler le GUI lorsque le script d’installation embarqué change. Projeter dans un nouveau
  ZIP local et vérifier inventaires, hashes et TP2. Distinguer QA dev de QA du paquet.
  Pour AR1504, contrôler le patch et sa restauration, l’installation indépendante des cartes,
  la mise à jour d’une sélection existante et l’ouverture rapide de carte (6000).

Projection AR1504 sur l’alpha.20 r6. Utiliser `--plan` pour afficher le delta.
[Reçu du paquet r8 et état des vérifications](../../releases/BG2-HD-Upscale/manifests/local-archive-alpha.20-r8.json).

```powershell
$release = 'releases/BG2-HD-Upscale'
$dist = "$release/dist-local/0.1.0-alpha.20"
$gui = '.tmp/ar1504-release-20261129'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$release/tools/Build-BG2HDGuiInstaller.ps1" -OutputDirectory $gui
python -B "$release/tools/repack_local_candidate.py" "$dist/BG2HD-0.1.0-alpha.20-windows-local-r6.zip" "$dist/BG2HD-0.1.0-alpha.20-windows-local-r8.zip" --keep-parent-renderer --ar1504-gui "$gui/Install-BG2HD-GUI.exe"
```

## Prompts MiniMax H3

- Rédiger le prompt en anglais. Pour deux poses, utiliser FL2VA. Ancrer `Picture 1` à `0.00` s et
  `Picture 2` à la durée effective du clip, à deux décimales. Dans le workflow natif à 24 i/s,
  `124` frames donnent `5.17` s. Adapter la durée au workflow utilisé.
- Décrire un seul plan `[Shot 1]` en `Static Shot`. Enchaîner pose initiale, déplacement visible,
  contacts et pose finale. Nommer les parties mobiles, puis les éléments fixes (caméra, cadrage,
  lumière et décor). Décrire le mouvement physique qui relie les deux images.
- Décrire les seuls bruitages voulus dans `overall_soundscape`, avec leur synchronisation.
  Pour une vidéo sans musique, écrire `non_diegetic_music: N/A` et garder les bruitages.
  Pour un silence complet, écrire `N/A` dans les deux champs. Les consignes audio font partie
  du prompt positif de MiniMax H3.

Exemple FL2VA pour `AR2806 / VINE 3`, 124 frames à 24 i/s.

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark. Picture 2 matches the final frame of Shot 1 at 5.17 seconds.

integrated_multimodal_description: [Shot 1] Static Shot with the exact isometric framing of the reference images. The branch grows from upper left to lower right, thickening and twisting as it crosses the gap. Its tendrils grip the far branch to form the bridge shown in Picture 2. The bridge settles and holds. The camera, foliage, surrounding trunks and lighting stay fixed.

overall_soundscape: Synchronized wood sounds only. The wood creaks as it twists, the bark crackles as the tendrils tighten, and the last creak fades as the bridge settles.

non_diegetic_music: N/A
```

[Guide officiel MiniMax H3 · modes de base et champs audio](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md).
