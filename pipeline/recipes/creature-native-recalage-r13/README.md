# Correctif C · Monster Layered r13

- Périmètre `0x2000`, `0x2100`, `0x2200`, `0x2300`, `0x8000`, `0x8100`, `0x8200`.
- Entrées · feuilles r13 dans `releases/BG2-HD-Upscale/release-inputs/creature-sprites-30fps-20261216-v1`, BAM natifs via `config://bg2ee_game_root`, catalogue parent Character Old validé `8DA34A823A602F85CFCE6F55B7ACAA4C64E648DE4298457DF55B042ECD88F623`.
- Recalage ¼, ½ et ¾ à partir des poses HD natives · translation par centroïde, rotation par axe principal, échantillonnage au plus proche. Seuils · 95 % du calque dans le rectangle natif, 90 % de matière conservée. Repli sur la pose HD native. Index de palette, ombres spéciales et géométrie native conservés.
- Sortie validée · catalogue `116A076E6FFADE992F092F3692000AE1BF7473B27262DDF9AD698B007862F043`, 63 feuilles corrigées sur 65. Sonde sur Steam dev · 15 681 créneaux et 6 087 intermédiaires. [QA CLUA](../../../sprite/QA_CLUA_R13.md).

```powershell
python -B pipeline/recipes/creature-native-recalage-r13/build.py --previous .work/clua-sprites-r13/character-old-full-v1 --out .work/clua-sprites-r13/monster-layered-reproduction-v1
# Jeu et InfinityLoader fermés. Déploiement ou retour arrière sur Steam dev.
python -B pipeline/recipes/creature-native-recalage-r13/install.py install --run .work/clua-sprites-r13/monster-layered-reproduction-v1
python -B pipeline/recipes/creature-native-recalage-r13/install.py restore --run .work/clua-sprites-r13/monster-layered-full-v1
```
