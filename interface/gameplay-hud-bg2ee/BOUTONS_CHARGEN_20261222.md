# Création de personnage · boutons et contrôles · 2026-12-22

- QA Steam dev : **« validé »** par l’utilisateur, lot SeedVR2 7B ×4 LAB. Intégration demandée dans la prochaine release, catégorie **UI**, composant 120.
- [Reçu Steam et décision QA](chargen-buttons-dev-receipt-20261222.json) · [candidat épinglé](../../releases/BG2-HD-Upscale/manifests/ui-chargen-buttons-20261222-release-candidate.json) · sources `releases/BG2-HD-Upscale/release-inputs/ui/chargen-buttons-20261222-v1/files/` (15 SHA-256).
- Repérage dans `UI.MENU` actif (`CHARGEN*`, `CHARACTER_COLOR`) ; comparaison des blocs DXT5 natifs et des atlas installés. Les contrôles étaient exclus du périmètre UI du 2026-11-10.

| BAM | Usage | Images produites |
|---|---|---:|
| `GUICHLNG` | 8 étapes principales, 4 cycles natifs | 16 |
| `GUIGEND1` | Sexe | 6 |
| `GUIOSTUL`, `GUIOSTUR`, `GUIOSTSM` | Retour/Annuler, groupe/OK, tirage et mémoire des caractéristiques | 12 |
| `GUIPRC` | Navigation portraits | 6 |
| `GUIOSW` | − et troisième cycle natif | 8 |
| `GUIBTBUT` | Cadres de sorts/capacités | 24 |
| `GUIPFC` | Indicateurs de compétence/sélection | 1 |
| `GUIDIFFS` | Difficulté | 7 |
| `GUISCRC` | Barres de défilement | 6 |
| `SLDRSTAR` | Curseurs de couleurs | 3 |
| **Total** | **12 BAM** | **89** |

## Production et installation

- Run `.work/chargen-buttons-seedvr7b-x4-20261222/` ; `prepare.py`, `selection.json`, `chargen-7b-x4.api.json`, `finish.py`, `build.py`, `install.py` ; sources native `sources/`, sorties `frames/`, `comparaison.png`, `installed.json`. Job ComfyUI `c0df72e2-0817-4612-9897-777105bdbaa0` ; modèle `seedvr2_7b_int8_convrot.safetensors`, correction LAB, padding individuel, ×4, récupération du canal alpha natif interpolé bicubique.
- `MOS7077.PVRZ` logique 1024², `UIREVIEW-MOS7077-x4.dxt5` physique 4096² ; empreinte FNV `FCC7CD321025EFB1`. Les 89 frames sont empaquetées individuellement avec marges. Géométrie, centres et cycles BAM natifs vérifiés ; les 4 frames xBR déjà acceptées du cycle 0 de `GUIOSW` gardent leur routage `MOS7075`.
- Installation 12:03:06 CET, 15 fichiers vérifiés par SHA-256. Sauvegardes des deux fichiers remplacés sous `.work/chargen-buttons-seedvr7b-x4-20261222/backup/`.
- État dev ultérieur observé : essai 3B sur `GUICHLNG` via MOS7078, reçu `.work/chargen-buttons-seedvr3b-x4-20261222/installed.json`, QA en attente. Le candidat 7B est scellé depuis les octets du run validé. L'essai 3B n'est pas intégré à ce candidat.

## Projection prochaine release

- Composant 120 `ui-gameplay-x4`, 13 nouveaux fichiers et 2 remplacements (`GUIOSW.BAM`, `ui-review-atlases.txt`) ; 16 996 112 o nets. 89 nouvelles images, 4 frames de l'ancien `GUIOSW` et 83 lignes préexistantes du registre conservées.
- [Projecteur](../../releases/BG2-HD-Upscale/tools/project_ui_chargen_buttons.py) appelé par `prepare_beta2_r16_area_x2.py` ; plan v2 sur r15 vérifié en mémoire : 15 SHA-256, routes COPY du composant 120, entrées contenu et empreintes d'actualisation concordantes, dont 13 ajouts. Aucune modification du projet de TP2 ou de `content.json` compilé ; cycle de l'installateur à qualifier à la finalisation.
