# Test mouvement eau global — 2026-12-13

Test réversible, non validé. Touche toutes les eaux procédurales route2 (pas seulement AR0900).

- `fpSEAM.original.glsl` : shader installé avant test (= `engine/InfinityEngine-Enhancer/source-patchee/assets/override/fpSEAM.glsl`, SHA-256 0712d5cf…4ceb8).
- `fpSEAM.test.glsl` : dérive ×2,5, vitesse DuDv ×2,5, amplitude DuDv ×2, q effectif = q/0,70 (WTLAKE 0,70 → 1,00).
- Multiplicateurs : constantes `kIeeTest*` en tête de `ieeWaterNormal`.

Installer / restaurer (jeu fermé) : `install-test.ps1` / `restore-original.ps1`.

## v2 (2026-12-14) — AR0900 encore peu mobile, AR1607 OK

- `fpSEAM.test-v1.glsl` : v1 conservée (SHA-256 22a078f1…ef7757).
- `fpSEAM.test.glsl` v2 (7e29d4a7…f569eb), eau lac/piscine seulement (cellMode 1) : gain de pente des vagues 1,4 → 2,4,
  palette profond/clair 0,10/0,32 → 0,06/0,48, reflets ×2, voile d'art peint statique alpha ×0,65.
- Hypothèse : AR0900 = art statique alpha 128 au-dessus de l'eau (AR1607 = 100) + palette lac moins contrastée que le marais.

## v3 (2026-12-14) — cause : AR0900 a `approved_strength` 0 dans le registre DLL

- v1/v2 sans effet sur AR0900 (q0 → procédural coupé) ; AR1607 = q0,40.
- v3 : draws timeline + cellMode 1 + q registre 0 → q forcé 0,60 et boucle x4 ×1,5 (2,4 s → 1,6 s).
  Touche toutes les eaux lac/piscine q0 à timeline, pluie incluse. `fpSEAM.test-v2.glsl` conservée.

## v3 cassée → v3.1 (2026-12-14)

- v3 installée = toutes les maps cassées en jeu : `gIeeTestTimelineSpeed` utilisée l.110 avant sa déclaration
  → échec de compilation de fpSEAM (`fpSEAM.test-v3-broken.glsl`). Original restauré puis v3.1 (déclaration déplacée).
- Contrôle de compilation avant installation : page WebGL générée + Edge headless
  (`msedge --headless=new --use-angle=swiftshader --enable-unsafe-swiftshader --dump-dom file:///…/glslcheck.html`) :
  original OK, v3-broken FAIL (undeclared identifier), v3.1 OK, v2 OK.

## v4 (2026-12-14) — v3.1 toujours sans effet sur AR0900

- Cause : l'overlay AR0900 est un alias `YF…` à q0 ; la DLL ne lui donne aucun mode liquide
  (`approved_material_identity` exige q > 0) → `cellMode = 0`, et le gate v3 exigeait cellMode 1.
- v4 : gate = draw timeline + q registre 0 (cellMode 0 ou 1) → traité comme lac (cellMode 1),
  couverture 1, rive 0 (le masque n'a aucune cellule liquide pour ces alias), pas d'amincissement alpha.
- Conséquence : touche aussi toutes les autres cartes à timeline q0 sans mode liquide (alias YF…), pluie incluse.

## Diagnostic (2026-12-14) — v4 toujours sans effet sur AR0900

- `fpSEAM.diag.glsl` = v4 + teinte plate par catégorie de draw : magenta timeline q0 (mode masque 0),
  orange timeline q0 (mode masque > 0), vert timeline q>0, jaune route2 q>0 sans timeline,
  cyan passe d'art translucide sur cellule liquide, bleu autre draw sur cellule liquide.
- `fpSEAM.test-v4.glsl` conservée. Réinstaller le test : `install-test.ps1` (v4).

## Résultat diag + fpTone (2026-12-14)

- Diag : teintes visibles sur AR3000 seulement ; aucune sur AR0900 ni AR1607 → leur eau passe par **fpTone**
  (`supports_pass` : tone pass admis si matériau 5 ou timeline q0), pas fpSEAM. v1–v4 n'ont donc jamais touché AR0900.
- fpTone sortait immédiatement si q ≤ 0 (cas AR0900). `fpTone.test.glsl` : mêmes réglages que fpSEAM v4
  (dérive/DuDv, palette lac, q/0,70) + draws timeline q0 forcés en lac q0,60. Pas d'accélération de boucle (fpTone n'échantillonne pas la timeline).
- `fpTone.original.glsl` = installé avant test (SHA-256 648099ed…, = source). Scripts install/restore gèrent les deux fichiers.
- Compilation WebGL : fpTone original OK, fpTone test OK, fpSEAM v4 OK.

## Diag 2 (2026-12-14)

- AR1607 : diag fpSEAM vert+bleu (timeline q>0 + masque) ; AR0900 : aucune teinte fpSEAM.
- `fpTone.diag.glsl` installé avec `fpSEAM.diag.glsl` : rouge timeline q0, orange timeline q>0, blanc q>0 sans timeline,
  cyan autre draw fpTone sur cellule liquide. Rien sur AR0900 = identité route2 non reconnue à l'exécution.

## Diag 3 (2026-12-14) — aucune teinte fpTone non plus sur AR0900

- Fichiers AR0900 (WED, TIS, YFU4T6/R, pages) conformes au registre v3 ; log `liquidOverlayMask=0x00` (AR1607 0x02).
- INI : `EnableTilePageDiagnostics = true` pour une session (journalise identité/rejet route2 par draw).
  Sauvegarde : `InfinityEngine-Enhancer.ini.original` ; restaurer en la recopiant à la racine du jeu.

## Cause finale + patch DLL (2026-12-14)

- Log diag : identité AR0900 reconnue (`overlay=true q=0`), mais `temporal=false` hors AR0408/AR0703 (timeline shader
  réservée aux deux overlays Ilmater) → shader reçoit q0 et timeline 0 : aucun signal pour cibler AR0900 côté shader.
  Le mouvement d'AR0900 = cycle natif moteur des 72 tuiles x4, sans couche procédurale. AR1607 = même cycle + q0,40.
- `InfinityEngine-Enhancer.dll.test` = DLL installée (0064eb21…, beta.2) avec 2 flottants patchés `approved_strength`
  0 → 0,70 : entrées AR0900/YFU4T6 (0x224454) et AR0900N/YFW9QQ (0x2245f4). Pluie (…R) laissée à q0. SHA-256 e94e3a27….
  Effet attendu : q>0 → mode liquide 1 (masque), couche procédurale active ; shader test q/0,70 → 1,00.
- `install-test.ps1` / `restore-original.ps1` gèrent fpSEAM, fpTone et DLL ; binaires ignorés par Git (`.gitignore`).

## v5 (2026-12-14) — AR0900 fonctionne, mais trop fort + tuiles visibles

- Retour en jeu sur DLL q0,70 + shaders v4 : effet trop fort, rectangles de tuiles visibles (amincissement alpha de l'art
  ×0,65 désormais actif sur AR0900 : cases avec/sans calque d'art divergent).
- v5 : art alpha 1,0, palette/pente/reflets d'origine, plus de boost q/0,70 ; dérive et vitesse DuDv ×1,8, amplitude DuDv ×1,5.
- DLL `…dll.test` = q0,50 pour AR0900/AR0900N (q0,70 conservée en `…dll.test-q070`).

## v6 — généralisation (2026-12-14)

- AR0900 validé par l'utilisateur en jeu avec q0,50 + shaders v5 (plus de tuiles).
- DLL `…dll.test` : 40 entrées à sec q0 patchées (`q-patch-list.json`) : eau/égout → 0,50, huile → 0,25.
  Lave AR5200 et variantes pluie inchangées. SHA-256 e30a1417…. Précédente : `…dll.test-ar0900-q050`.
- Les 188 offsets `q` (= overlay resref + 0x32, suivi du matériau) vérifiés contre le registre v3 avant patch.
- File de test carte par carte : `QUEUE.md`.
- AR0408 : « effet un peu bizarre » ; essai q 0,40 → 0 (DLL test ; précédente `…dll.test-v6`).
- AR0408 q0 : toujours bizarre ; DLL test remise à v6 (q0,40). Original installé pour comparaison A/B.
- AR0408 : A/B original vs test — peu de différence ; test généralisé v6 réinstallé.
- AR0603 (huile) : q0,25 → bordures de tuiles apparentes sur la rive ; essai q0 (précédente `…dll.test-v6b`).
- AR0603 q0 : bordures toujours là, eau moins bien → retour q0,25 (DLL test = v6b). Original installé pour A/B des bordures.
- AR0603 bordures préexistantes (A/B original). Mesures : 86 cellules huile, **toutes paires** (0 cellule pure) → recette AR0413
  (pure vs paire) non transposable telle quelle ; secondaire alpha 0 sur terre ; raccords RGB des primaires ≈ uniformes
  (excès 2,2 près de l'huile vs 2,2 ailleurs). Diag fpSEAM installé avec DLL test (q0,25 → masque liquide actif) pour
  localiser les rectangles vs cellules WED.
- AR0603 diag : 86 cellules huile en escalier le long du canal (bleu) + overlay (vert). Données des textures saines :
  padding alpha 4 px conforme (59/50 624 px), fuites d'alpha aux bords 4/286 arêtes, raccords RGB = reste de la carte.
  Cause des rectangles non trouvée dans les données ; piste restante = rendu des cellules à overlay (passe alpha /
  échantillonnage fpSEAM vs tuiles opaques). Non corrigé.
- AR0603 symptôme précisé (capture contrastée) : liseré clair d'~1 px le long des bords des cellules huile côté vide,
  = overlay vert du diag. A/B en cours : fpSEAM/fpTone retirés de l'override (`override-parked/`) → shaders moteur.
- AR0603 cause trouvée : bords des cellules huile côté vide (voisin sentinelle) = jante transparente 4 px x4
  (padding + 1er px, alpha ~0, RGB noir) sous intérieur opaque 251 → l'overlay transparaît. Persiste avec les shaders moteur.
  Correctif candidat : `pipeline/scripts/seal_liquid_void_rim_alpha.py` → `maps/AR0603/runs/ar0603-void-rim-alpha-20261214-v1/`
  (35 côtés, 4 220 blocs BC3 alpha → 255, RGB intact ; 10 pages A060320-29 installées, originaux dans `backup-installed/`).
- v1 avait un bug de capture tardive (bloc intérieur pris sur la mauvaise tuile) ; v2 `ar0603-void-rim-alpha-20261214-v2` (4 496 blocs) reconstruite depuis les originaux et installée.
- v3 (2e passe coins, 104 blocs, 8 pages) installée ; état installé = originaux + v2 + v3. Originaux : `…-v1/backup-installed/`.
