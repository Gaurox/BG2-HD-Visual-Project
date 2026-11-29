# Animations personnalisées de carte

[Index par zone et objet WED](index.json). Contrat du lecteur dans
[event-video-overlay-assets.md](../../engine/InfinityEngine-Enhancer/source-patchee/docs/event-video-overlay-assets.md).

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
