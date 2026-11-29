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
