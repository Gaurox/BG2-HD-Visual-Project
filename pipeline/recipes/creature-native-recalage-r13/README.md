# Correctif C · sprites r13

## Monster Layered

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

## Monster Old

- Périmètre · owner 7, 46 IDs, dont `0x7000` demi-ogre et `0x7001` ogrillon.
- Parent · `116A076E6FFADE992F092F3692000AE1BF7473B27262DDF9AD698B007862F043`. Catalogue Steam dev · `D3036707418C4073A35057CA632A63C993545252E9275E2E3F5C5C718A72538E`.
- 192 feuilles corrigées sur 217. Sonde sur Steam dev · 34 254 créneaux, 22 871 intermédiaires.

```powershell
python -B pipeline/recipes/creature-native-recalage-r13/build.py --family monster_old --previous .work/clua-sprites-r13/monster-layered-full-v1 --out .work/clua-sprites-r13/monster-old-full-v1
python -B pipeline/recipes/creature-native-recalage-r13/install.py install --run .work/clua-sprites-r13/monster-old-full-v1
```

## Monster Large

- Périmètre · owner 10, seul ID `0x9000`, sept feuilles `MOGR*`.
- Parent · `641931804E4AB7D11F54DCDC6BC07DF4AFB3B08DA3D8A6FE674EE730B735AC60` (Gardesinistre et Autel de l’Ombre compatibles Box). Catalogue Steam dev · `04EF48D57E2AE823A798B7DF60EE2CB95F0F6949FC60AD87982203298B16AB5E`.
- Sonde sur Steam dev · 856 créneaux, 543 intermédiaires. Retest `OGRE01` validé par l’utilisateur, H16 validé.

```powershell
python -B pipeline/recipes/creature-native-recalage-r13/build.py --family monster_large --previous .work/clua-sprites-r13/doom-guard-box-v1 --out .work/clua-sprites-r13/ogre-9000-full-v1
python -B pipeline/recipes/creature-native-recalage-r13/install.py install --run .work/clua-sprites-r13/ogre-9000-full-v1
```

## Reprise release

Le catalogue intermédiaire `04EF48D5…` est conservé en historique (`plan_release.py`). Le candidat final QA V2 est `C2A3F944…`, DLL v19. Projection complète : `python -B releases/BG2-HD-Upscale/tools/prepare_beta2_r14_area_x2.py --plan` ; [reçu r14 et suivi](../../../releases/BG2-HD-Upscale/docs/PROCHAINE_RELEASE.md).
