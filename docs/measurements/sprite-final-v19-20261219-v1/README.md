# Référence fonctionnelle Steam dev · MPFIX v19 / bêta.2 r14

Décision utilisateur du 2026-12-19 : conserver cet état fonctionnel, QA V2 terminée, test de l'installateur r14 reporté. [QA V2](../../../sprite/QA_CLUA_R13_V2.md) : H 195/195, V 78/78, A 58/58, total 331/331. [Reçu r14](../../../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r14-area-animations-x2-splash.json), Phase 6B réussie ; installation/mise à niveau/désinstallation Steam du ZIP restent à qualifier.

## Empreintes Steam dev vérifiées après QA

Racine `config://bg2ee_game_root`.

| Fichier relatif | SHA-256 |
|---|---|
| `InfinityEngine-Enhancer.dll` | `704C7C51EE549FA61540879551C2CB84E6391EEF010E3D8AF60261BDF90116F3` |
| `InfinityEngine-Enhancer.ini` | `417CF4877F8E4436A934F0304E0289ED10051C733A0150EBA3912D2D953A5F96` |
| `iee-assets/creature-sprites/CreatureSprites-XN.catalog` | `C2A3F9440FBC3BCF44254DED1226BE084E41B92E1EE4FCD97FF3A967364783D1` |
| `iee-assets/effects/manifest.json` | `571E13A42D8E98133CDDBF1A11DD625B9B0635B1F51E3DACDE8D355080433C03` |
| `iee-assets/effects/EffectAnimations-X4.registry` | `CF4C19DEDE312B5166A9AB236D53222C79B3A0AF40459C62890EDB6761898BD4` |
| `iee-assets/icons/GroundItems-X2.registry` | `F97DD9E998E032895CEA6CAFA972BB85E5E4021A05B6E3C21661E72B1B8AD08E` |

- DLL figée `releases/BG2-HD-Upscale/release-inputs/renderer/beta.2-r14-mpfix-v19/InfinityEngine-Enhancer.dll`, build `.work/multipart-hd-fix-20261219-v19/build-release/`, registre eau `build/beta2-r10/water-registry.json`, header `7D2B9FECB2F4569ECF1EFAACD3BA006C01C4ABB4F97B99B1B3C32BB922601A19`. Build v18/v19 conservés sur G: ; [candidat sprites](../../../releases/BG2-HD-Upscale/manifests/creature-sprites-30fps-release-candidate-v2.json).
- Catalogue figé `releases/BG2-HD-Upscale/release-inputs/creature-sprites-30fps-20261219-v1/`, 13 378 feuilles / 63 869 routes, SHA-256 par feuille : [inventaire](../../../releases/BG2-HD-Upscale/manifests/sprite-inventories/creature-sprites-30fps-C2A3F9440FBC3BCF.json). Effets : [candidat et fichiers figés](../../../releases/BG2-HD-Upscale/manifests/spblood-bezier-release-candidate.json).
- ZIP r14 x2 splash local, 19 301 563 865 o, SHA-256 `9F6027C6C35B90D23221C9A50FDC84DDDF45986C06698542D57C65E3C3F69B86`, G: et H: `config://installer_backup_root/installateur/0.1.0-beta.2/archive-20261219-beta2-r14-x2-splash/` avec `completed.json` et SHA relu. [Suivi](../../../releases/BG2-HD-Upscale/docs/PROCHAINE_RELEASE.md).

## Corrections et reproduction

- v18 : 6 personnages assis préservent l'alpha natif dans `individual_shadow_mask`. v19 : 9 dragons `1200–1208`, préservation composantes d'ombre ≥300 texels avec ≥16 voisinages pleins de 7×7 ; autres composantes promues comme v11. [61 609 poses, 567 groupes](pose-audit-verified.jsonl), [résumé](pose-summary.json), 829 poses / 1 169 composantes / 828 158 texels préservés ; 1 475 540 texels promus conservés. Pose v11 `MDR13_01` frame21 : 2 811 promotions intactes. [Sonde C++](dragon-audit.cpp), [vérificateur](verify_dragon_shadows.py). Reproduire avec les DLL locales de sondes compilées et les entrées figées : `python -B docs/measurements/sprite-final-v19-20261219-v1/verify_dragon_shadows.py --out .work/dragon-shadow-retest-<run>`.
- Golem mineur 7F40 : [audit exhaustif](mini-golem-audit.json), [delta catalogue](mini-golem-catalog.json) ; 4 intercalées sur 1 694 créneaux, 5 940 poses natives conservées, 0 candidat résiduel. Retest utilisateur confirmé.

## Retour à une version précédente

Fermer jeu et InfinityLoader. Sauvegardes DLL v17/v18 sous `backups/bg2ee-installations/2026-12-19_mpfix-v17-before-seated-shadow/` et `2026-12-19_mpfix-v18-before-dragon-shadow/` ; SHA v17 `48C0A9E0…`, v18 `E1745662…`. Catalogue pré-golem `4580D001…` : transaction `.work/clua-sprites-r13/mini-golem-7f40-20261219-v1/`, `install.py restore --run <dossier>`. Les reçus d'étapes et feuilles historiques restent sur G: ; le ZIP r14 et ses entrées figées permettent de retrouver l'état final sans retraiter les sprites.
