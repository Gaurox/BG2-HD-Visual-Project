# Handoff — test « eau plus animée » (2026-12-13 → 14)

Reprise initiale du test. Voir [les verdicts et la préparation de la prochaine release](QUEUE.md#paramètres-à-reprendre-au-build) pour les choix validés après cette reprise.

Projet : BG2EE HD x4 (`G:\AI\BG2_Upscale`). Consignes du dépôt : `AGENTS.md` (doc dense pour agents, ne pas
toucher release/staging/content.json/TP2, ne jamais réécrire un run historique, fermer le jeu avant d'installer).
Tout ce travail est un **TEST réversible**, pas une intégration.

## Chemins

| Quoi | Chemin |
|---|---|
| Dossier du test | `pipeline/water/requests/water-motion-test-20261213-v1/` |
| Jeu | `G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition/` (DLL + INI à la racine, shaders dans `override/`) |
| Sources shaders | `engine/InfinityEngine-Enhancer/source-patchee/assets/override/fpSEAM.glsl`, `fpTone.glsl` |
| Sources DLL (lecture) | `engine/InfinityEngine-Enhancer/source-patchee/src/iee/shader_probe.cpp` (~l.1897 upload q/timeline), `area_state.cpp`, `water_route2_registry.h` |
| Registre eau | `registry-v3.json` (188 entrées, compilé dans la DLL ; une copie par request eau, ex. `pipeline/water/requests/ar0011-water-30fps-20260929-v1/` ; la plus récente fait foi) |
| Recettes eau | `pipeline/water/VALIDATED_WATER_RECIPES.md`, `WATER_MAP_RUNBOOK.md` |
| Vanilla (comparaison) | `G:\AI\BG2_Vanilla_23534562` |

## Modèle technique (Route2)

- Composition eau : `U2 = mix(U, P, q)` ; U = overlay x4 animé natif (atlas 72 frames), P = eau procédurale
  (normal map, DuDv, écume, spéculaire). `q` = `approved_strength` par identité, **compilé dans la DLL**.
  INI `WaterOverlayStrength` ne fait que plafonner q.
- q = 0 ⇒ pas de mode liquide, `liquidOverlayMask=0`, le shader ne touche pas le draw. Le shader seul **ne peut pas**
  animer une map q0 → il faut patcher q dans la DLL.
- Timeline shader (`uIeeWaterTimelineEnabled`) : seulement AR0408/AR0703.
- fpTone sert aux draws météo/marais/temporal ; early-return si q<=0.
- Binaire DLL : q (float32) = début de la chaîne resref overlay + 0x32, suivi d'un u32 material id. 188/188 entrées vérifiées.

## Ce qui est installé maintenant (état test)

| Fichier jeu | Version | SHA-256 (préfixe) |
|---|---|---|
| `InfinityEngine-Enhancer.dll` | `.dll.test` = v6 généralisée | `e30a1417` |
| `override/fpSEAM.glsl` | `fpSEAM.test.glsl` = v5 | `4ff308f0` |
| `override/fpTone.glsl` | `fpTone.test.glsl` = v5 | `0da6b1c6` |
| INI | original | — |
| `override/A060320-29.PVRZ` | AR0603 rim-alpha v2 puis v3 (10 pages) | voir `maps/AR0603/runs/…-v2|v3/report.json` |

Originaux : `*.original*` dans le dossier test (DLL `0064eb21`, fpSEAM `0712d5cf`, fpTone `648099ed`) ;
pages AR0603 originales : `maps/AR0603/runs/ar0603-void-rim-alpha-20261214-v1/backup-installed/`.

Scripts : `install-test.ps1` (refuse si Baldur/InfinityLoader tourne ; copie DLL+2 shaders test),
`restore-original.ps1` (remet les 3 originaux + vérifie hash). **Ne restaure pas les PVRZ AR0603** : les recopier à la main.

## Changements faits

1. **Shaders v5** (fpSEAM + fpTone, constantes en tête de `ieeWaterNormal`) : `kIeeTestDrift=1.8`,
   `kIeeTestDudvSpeed=1.8`, `kIeeTestDudvAmp=1.5`, lac `WaveGain 1.4 / Deep 0.10 / Shallow 0.32 / Spec 1.0`,
   `kIeeTestLakeArtAlpha=1.0` (0.65 créait des rectangles de tuiles), aucun boost de q. Palette d'origine.
2. **DLL v6** : toutes les identités q0 sèches patchées → eau/égout 0.50, huile (AR0503, AR0603, AR1203, AR2102,
   AR3024) 0.25. Exclus : lave AR5200, variantes pluie. Liste exacte : `q-patch-list.json` (offset, material, q_test).
3. **AR0603 — liseré clair au bord du vide** (préexistant, absent en vanilla) :
   - Cause : cellules huile dont le voisin est une cellule vide (tuile sentinelle 0xFFFFFFFF) ; la tuile x4 primaire
     est noire opaque (alpha 251) mais ses 4 px x4 extérieurs (padding + 1er px) ont alpha ≈ 0 → l'overlay d'huile,
     dessiné sous toute la cellule, transparaît. Persiste avec les shaders moteur (A/B fait) ⇒ données, pas shader.
   - Outil : `pipeline/scripts/seal_liquid_void_rim_alpha.py` (lecture seule sans `--run`) : ne modifie que les octets
     alpha BC3 des blocs 4×4 du bord côté vide, si bloc noir (lum ≤ 2) et bloc intérieur opaque (≥ 240). RGB vérifié intact.
   - Runs : v1 (bug closure lambda, remplacé), v2 4 496 blocs, v3 2ᵉ passe coins 104 blocs. Vérif : 0 px fuyant restant.
   - **Reste ouvert** : petits points isolés dans la zone noire (capture utilisateur après v3). Non corrigé.

## Diagnostic utilisé (réutilisable)

- `fpSEAM.diag.glsl` / `fpTone.diag.glsl` : teinte les draws. Vert = overlay/timeline q>0, jaune = q>0 sans timeline,
  bleu = autre draw sur cellule liquide, cyan = passe art translucide, magenta/orange = timeline q0.
- INI `EnableTilePageDiagnostics=true` → log identité/q/temporal par draw (remettre false ensuite).
- A/B shader : retirer `fpSEAM.glsl`+`fpTone.glsl` de `override/` (le moteur utilise ses shaders internes).
- **Toujours** compiler un shader modifié avant install (shader cassé = toutes les maps noires) :
  page WebGL locale + `msedge --headless=new --use-angle=swiftshader --enable-unsafe-swiftshader --dump-dom file:///…`.
- Lecture des tuiles : `pipeline/scripts/build_water_route1_batch.py` (`parse_wed`, `parse_standalone_tis`, `parse_pvr`)
  + `mos_decode.decode_pvrz_page`. Tuile x4 = 256 px + padding 4 px (pas 264) ; pages PVRZ BC3 ; nom page = `A` + resref[2:] + n°.

## Méthode de vérification map par map

1. Jeu fermé (`tasklist` sans Baldur/BaldurReal/InfinityLoader) → installer.
2. Donner à l'utilisateur `C:MoveToArea("ARxxxx")` (console debug ; jour/nuit : tester les deux si WED N existe).
3. Verdict utilisateur sur capture : mouvement OK / trop fort / tuiles visibles / artefact.
4. Si artefact : A/B avec l'original (`restore-original.ps1`, puis `install-test.ps1`) pour savoir s'il est préexistant ;
   **vérifier le hash installé** (un « réinstallé » non effectif a déjà faussé un A/B).
5. Si propre au test : essayer q par map (copie DLL dédiée `.dll.test-<map>-qX`, patch à l'offset de `q-patch-list.json`).
6. Si préexistant : diag couleur → localiser → mesurer les données (alpha/RGB des tuiles) → correctif en nouveau run versionné.
7. Marquer : `python mark.py <AREA> "<verdict>" [--wed <WED>]` dans `QUEUE.md`. Ne jamais déduire une validation.

## File (QUEUE.md)

Faits OK : AR0011, AR0046 J/N, AR0204, AR0300 J/N, AR0310, AR0404, AR0408 (A/B ≈ original), AR0413, AR0500 J/N,
AR0503, AR0506, AR0512, AR0900 J/N. AR0603 : mouvement OK, liseré corrigé, points noirs ouverts.
Suivant : **AR0604** (marais), puis l'ordre de `QUEUE.md`.

## Pour rendre durable (non demandé)

Modifier `registry-v3.json` (q par identité) + rebuild DLL + reporter les constantes v5 dans les sources shaders +
intégrer les PVRZ AR0603 corrigés. Rien de cela n'est fait ; release/staging intacts.
