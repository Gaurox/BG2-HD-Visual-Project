# Flashs noirs Ilmater · PC pro · 2026-12-22

- Rapport bêta `41071b12efb94afda4e2d67828aa5ff2` · AR0703 · DLL r15 `7E712F2B…` · « The water is flickering (Athkatla, Ilmater temple) ».
- Reproduction utilisateur : copie portable Steam dev r16, DLL `CF386A231D4EEA236B087CE28EB72B9C646C1BA94060397F67E9BC9F6B38A00D` ; PC perso OK, PC pro flashs noirs.

| Essai sur PC pro | Verdict utilisateur |
|---|---|
| Shaders v5 r16, force 1.00 | Flashs noirs |
| `fpSEAM` v5, seul `ieeWaterTimelineSample(vTc)` remplacé par `seamSample(vTc)` | Flashs noirs |
| `EnableWaterEffect=false`, `EnableWaterOverlayRoute2=false` | Aucun flash, eau moins belle |
| `EnableWaterEffect=false`, `EnableWaterOverlayRoute2=true` | Aucun flash, perte de relief/mouvement |
| Deux options true, `WaterOverlayStrength=0.10` | Flashs noirs |
| Paire historique 26/11, deux options true, force 1.00 | « c'est corrigé et l'eau est belle ! » |

Paire testée et conservée :

| Fichier | SHA-256 |
|---|---|
| `fpSEAM.glsl` · 19 529 o | `F7D8CF213D51150DB9133CC811B2B746399333EB200974F5B03C39560659854F` |
| `fpTone.glsl` · 18 184 o | `648099ED88C7189B3D1A61BAA65EE85FA1B4B295EBC4C199914036ED6BFE116D` |

- Verdict causal : branche procédurale des shaders v5 impliquée ; retour à la phase native seul insuffisant. Différence précise responsable non isolée.
- Périmètre acquis : AR0703 sur PC pro, paire entière historique avec DLL r16 ; trois autres cartes d'eau vérifiées et OK (resrefs non précisés), puis AR0900 vérifiée et OK. AR0408 partage le mécanisme ; non attestée individuellement dans ce rapport.
- Origine v5 : AR0900/AR0900N, eau insuffisamment animée ; diagnostic final q0 dans la DLL, corrigé à q0,50. Les multiplicateurs globaux de vitesse et amplitude ont accompagné la généralisation des forces par identité. Le retour des shaders ne remet pas les q à zéro. [Historique décembre](../water-motion-test-20261213-v1/README.md).
- Décision utilisateur du 2026-12-22 : « on valide les shaders compatibles, intègre les à la prochaine release ». Remplacement global de la paire sélectionné. Sources canoniques `engine/InfinityEngine-Enhancer/source-patchee/assets/override/` alignées ; octets historiques v5 conservés dans `water-motion-test-20261213-v1`. Projection r16 v4 : `prepare_beta2_r16_area_x2.py` fige les deux SHA-256, le manifeste renderer et le contrat eau. Qualification du paquet complet en attente.
