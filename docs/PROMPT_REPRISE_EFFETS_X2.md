# Prompt de reprise — effets en x2 réel (registre v4) : bugs visibles + plantage

> Document pour agent IA. Contexte, état exact du jeu de dev, piste de cause, commandes. Ne pas modifier payload, staging, `content.json`, TP2, archive ni manifeste release sans demande explicite de l'utilisateur (voir `AGENTS.md`).

## Prompt à coller

Tu reprends un chantier de réduction de taille du patch BG2 HD Visual Project (dépôt `G:\AI\BG2_Upscale`, jeu de dev `config://bg2ee_game_root`). Lis d'abord `AGENTS.md`, puis seulement les rubriques utiles de `docs/OPTIMISATION_TAILLE_INSTALLEUR.md` (§10 animations, §13 registre v4 animations, §14 effets x2) et ce fichier. Réponds en français, concis, faits et chemins vérifiables.

**Objectif** : faire fonctionner le pack d'effets stocké en x2 (−7,8 Gio installés) sans bug visible ni plantage, ou à défaut en limiter l'échelle aux ressources sûres. Les animations de zones en x2 réel (registre v4, −3,63 Gio) sont **validées** par l'utilisateur et ne doivent pas régresser.

**Symptôme** : après installation du pack d'effets x2 + DLL candidat, l'utilisateur voit des bugs visuels et le jeu plante. Verdict : « pas ok ».

**Piste principale (vérifiée dans le code, non encore corrigée)** : le moteur suppose partout que les frames d'effets sont en x4. Le registre v4 ajoute une échelle par ressource (2..4) dans `src/iee/effect_animation_x4_registry.cpp`, mais d'autres chemins gardent `*4` en dur :
- `engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/effect_native_underlay.h`, fonction `compose`, lignes ~32–45 : boucles `py < height*4`, `px < width*4`, index `(py*width*4+px)*4` et placement `(y*4)`, `(x*4)`. Avec une frame x2 (buffer `w*2*h*2*4`), lecture hors limites du buffer → plantage probable. Ce chemin est appelé par `bind_frame_texture` / `upload_frame_locked` quand `api.nativeUnderlay` n'est pas vide (effets « surface native », journal `EFX_NATIVE_SURFACE`).
- Dernière ligne du journal avant le plantage (`InfinityEngine-Enhancer.log`, 2026-11-22 21:11:18.570) : `EFX_NATIVE_SURFACE resref=XIPLAUIN … source=135x100 … layers=1 nativePrefix=false`. Aucun nouveau dump dans `InfinityLoader_Crash/`.
- À auditer aussi (supposent x4) : `core/effect_smoke_palette.h`, `core/effect_indexed_palette.h`, `core/effect_sharea_source_palette.h`, `core/area_lighting`, `cropTop/cropBottom` et `contentHeight` (lignes 460–470 de `effect_animation_x4_registry.cpp`), la surface sous-jacente `g_effectSurfaceUnderlay` (`hooks.cpp` ~L833), occlusion (`effect_occlusion_tests.cpp` donne des contrats). Chercher `\* 4`, `/ 4`, `4)`, `kScale`, `physical` dans ces fichiers.
- Le journal indique `filter=NEAREST` dans `Prepared effect animation x4 runtime pack` : vérifier si c'est un libellé fixe ou si l'option `EnableEffectTextureLinearFiltering` n'est pas appliquée à ce chemin.

**Approche proposée**
1. Restaurer d'abord l'état stable (voir « Retour arrière ») et confirmer que le jeu fonctionne sans plantage.
2. Rendre `compose` et les autres chemins indépendants de l'échelle (passer l'échelle de la frame, remplacer les `*4` par `*scale`) ; tests hôte dans `tests/` (`effect_animation_x4_registry_tests`, `effect_occlusion_tests`) pour couvrir x2 et x4 ; compiler avec la chaîne ci-dessous.
3. Variante prudente si les contrats palette/underlay ne sont pas portables : exclure du x2 toutes les ressources concernées (rester en x4) — `effects/research/rgba-x2-20261122-v1/build.py` choisit l'échelle par ressource (SSIM x2 ≥ 0,95, groupes de frames partagées) ; ajouter une liste d'exclusion (resrefs avec underlay natif, palette indexée/smoke/sharea, profils du registre v3) puis reconstruire (≈ 4 min) et réinstaller.
4. Avant toute nouvelle installation : jeu et InfinityLoader fermés ; l'utilisateur teste en jeu (`C:MoveToArea("ARxxxx")`) et valide ; ne rien déduire d'une validation ingame pour la release.

## État exact du jeu de dev (2026-11-22, fin de session)

| Élément | État | Retour arrière (jeu fermé) |
|---|---|---|
| Maps (override, 7 915 pages) | RDO T=32, validé par l'utilisateur | `python -B pipeline/recipes/map-rdo-t32-20261122-v1/install.py restore` |
| Animations de zones | x2 **réel**, registre v4, archive 1,316 Go, validé | `python -B pipeline/recipes/area-animation-x2-20261122-v1/install.py restore` (revient à x2 simulé) puis `python docs/measurements/installer-size-20261122-v1/water-test/all_zones_x2sim.py restore` (original x4) |
| Effets | pack x2 v4 (631 ress. x2, 102 x4) **bug + plantage** | `python -B effects/research/rgba-x2-20261122-v1/install.py restore` (remet le pack « live » 743 ressources) |
| DLL | candidat `5F40B657997C…` (animations v4 + effets v4 + option LINEAR) | `effects/…/install.py restore` remet le DLL précédent (`AFA42679…`) ; le DLL d'origine `884199B0…` est dans `iee-qa-backups/optim-effects-linear-filter-20261122-v1/` |
| INI | `EnableEffectTextureLinearFiltering = true` | `python docs/measurements/installer-size-20261122-v1/effects-linear/effects_filter_test.py restore` (DLL + INI d'origine ; exige l'état d'origine pour `install`) |

Ordre de retour complet à l'état d'origine : effets → animations v4 → animations x2 simulé → DLL/INI d'origine. Sauvegardes : `iee-qa-backups/optim-*` (SHA dans les `receipt.json`). Tag Git `snapshot-before-effects-linear-20261122` = projet avant les modifications moteur. Le jeu de dev avait un pack d'effets « live » de 743 ressources (10 ressources de développement hors release) ; le pack x2 est celui de la release (733).

## Ce qui a été construit (à réutiliser)

- **Registre d'effets v4** = corps v3 + table finale de `u32` d'échelle (2..4) par ressource ; en-tête inchangé (échelle 4 = maximum). Lecteur : `effect_animation_x4_registry.cpp` (`kScaleRegistryVersion`, `Resource::scale`, `Frame::scale`, `BinaryReader::exclude_trailer`). Les `sizes`, `sources` et `expectedBytes` suivent l'échelle de la ressource.
- **Registre d'animations v4** = v3 + `u32` d'échelle par ressource après le bloc de position (`area_animation_x4_registry.cpp`), recette `pipeline/recipes/area-animation-x2-20261122-v1/` (build.py, install.py).
- **Pack d'effets x2** : `effects/research/rgba-x2-20261122-v1/build.py` (réduction BOX par canal, rognage `IEECROP2`, tuilage `IEETILE1`, partage `IEETSHR1` via `rgba-tile-sharing-20261121-v1/build-parallel/Release/effect_tile_sharing.exe`), `install.py` ; sorties dans `run/` (ignoré par Git). Résultat : 11,17 → 3,35 Gio ; 71 971 fichiers logiques identiques à l'octet.
- **Option moteur** `EnableEffectTextureLinearFiltering` (défaut `false`).
- Mesures et scripts : `docs/measurements/installer-size-20261122-v1/` (dont `res_tol_fx.json` : SSIM x2 par ressource d'effets, 733 ressources).

## Build et commandes

```bash
# DLL candidat (VS 2019 x64 ; ne pas utiliser /m dans Git Bash)
cd engine/InfinityEngine-Enhancer/source-patchee
cmake --build build-effects-linear-20261122-v1 --config Release --target InfinityEngine-Enhancer --parallel 12
# DLL : build-effects-linear-20261122-v1/Release/InfinityEngine-Enhancer.dll
# Pack d'effets x2
python -B effects/research/rgba-x2-20261122-v1/build.py --threshold 0.95   # supprimer run/ avant de relancer
python -B effects/research/rgba-x2-20261122-v1/install.py install|restore|status
```

Journal du jeu : `InfinityEngine-Enhancer.log` (chercher `Prepared effect animation x4 runtime pack`, `Effect shared tile storage`, `EFX_NATIVE_SURFACE`, `warning`). Mémoire du projet : `C:\Users\Adrien\.claude\projects\G--AI-BG2-Upscale\memory\project_installer_size_optimization_phase.md`.

## Chiffres de référence (Gio, installé)

Patch alpha.14 : 36,1 installé / 24,9 ZIP. Acquis : maps RDO T=32 −1,8 ; animations x2 réel −3,63 ; effets x2 réel −7,8 (à fiabiliser) ; sprites format candidat −2,4 (non fait, mesuré §12). Cible avec tout : ≈ 20,6 installé / ≈ 16,6 ZIP.
