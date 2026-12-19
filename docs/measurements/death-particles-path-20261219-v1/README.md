# Particules de mort — SPBLOOD exclu du remplacement HD

- Steam dev, DLL v16, session 2026-12-19 12:46:43–12:48:10 : explosion de chair signalée juste avant fermeture. GPU FX `draws=160/uploads=79` constants de 12:47:04.738 à 12:48:09.762 ; aucune trace SPBLOOD/SPCHUNKS. Seul SPDISPMA journalisé à 12:46:59.735. Ressources HD présentes : registre 733 effets, SPBLOOD 110 frames/5 cycles, SPCHUNKS 190/10, SPFLESHS 122/1.
- Binaire local `BaldurReal.exe` BG2EE 2.7.3 : SHA256 `B51093A49140B2B8A7C046B4652BB8E535BE24EBBC12B1D735E0B94217A14D57`. RVAs ci-dessous vérifiés par désassemblage x64 et tables PE unwind ; pas de trace dynamique de l'événement passé.

## Chemin natif et condition de rejet

| RVA | Instruction / comportement |
|---|---|
| `1AFC83` | branche de mort : appel virtuel animation `+0x70` ; valeur `0xFF` interdit les fragments (`327320` lit `m_colorChunks` à `+0x22`) |
| `1AFCC8` / `1B00D6` | mode 2 ; appel `377A60` |
| `377AAC–377AC1` | tableau 7 éléments `0210,0200,0200,0220,0220,0240,0240` |
| `377BFD` / `377D27` | animation du torse 0230 via factory `330D80` ; création des 7 objets fragments via `341510` |
| `330EE5` | factory effets 0000 → constructeur `30ACE0`, vtable `5A8F00` |
| `30ADD3` / `30AE18` | sous-famille `0200` → BAM `SPBLOOD`, ombre `SPSHADOW` ; `30AE69–30AEE0` sélection cycles 0–4 par sous-ID |
| `30AEE5` | sous-famille `0100` → `SPCHUNKS` + `SPSHADOW`, palette de ranges native |
| `32D020` | Render, vtable +0x130 ; FX shadow `32D247`, FX matière `32D2A4`, final `32D350` |
| `29E260` / `29DF60` | FXRenderBam puis FXRender, hooks HD existants |

- [hooks.cpp](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/hooks.cpp) `detour_effect_fx_render_bam` : `registered = hooksEnabled && !g_creatureSpriteScope && read_registered_effect_resref && effect_secondary_scope::enabled(ref)` ; [effect_secondary_scope.h](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/effect_secondary_scope.h) contient `SPCHUNKS`, pas `SPBLOOD`. Les 5 cycles de chair sont donc systématiquement exclus du propriétaire FX malgré présence HD. `EffectSurfaceOwner::submit` reçoit `registered=false` ; aucune texture finale HD, aucune trace stream. Ombre native d'abord, matière ensuite ; le système sait conserver un préfixe natif quand le dernier calque est enregistré.
- `SPBLOOD` stock : 30 frames, 5 cycles, 185 indices de matière, 6–22×7–22, palette RGB fixe ; carrier override et pack HD installés. `SPCHUNKS` : 30 frames, 10 cycles, indices 5–15, transfert palette dynamique existant validé le 03/12. `SPSHADOW` : 6 frames, 1 cycle, indice 1 noir, préfixe natif. `SPFLESHS` : VVC distinct, pas une ressource du chemin de démembrement `30ACE0`.
- 331 IDs du catalogue créatures : 204 INI `color_chunks=0` (éligibles, selon mort/options natives), 127 `color_chunks=255`. CA00 et CB00 = 0. Le défaut s'étend au chemin commun, aucun dispatch par monstre nécessaire.

## Correctif proposé

1. Autoriser `SPBLOOD` pour la surface secondaire `32D020`, IDs `0200–0240`, en réutilisant le registre ×4 existant. Identité vtable/RVA et séquence native vérifiées ; chaque cellule fragment garde son occurrence, cycle/frame, position/hauteur et durée natives. Ne pas forcer une séquence VVC ni redémarrer les frames choisies aléatoirement.
2. Conserver `SPSHADOW` dans le préfixe de la surface ; appliquer la composition HD à la matière finale en respectant placement, clipping, alpha et éclairage natifs. SPCHUNKS reste sur son transfert d'indices 5–15 ; SPBLOOD palette fixe : comparer palette réalisée et source sur les indices utilisés, appliquer transfert si nécessaire, sans utiliser la rampe SPCHUNKS.
3. Étendre traces par resref + ID + chemin (shadow/matière, cycle/slot/phase, palette, composition, HD/vanilla avec cause) pour SPBLOOD et SPCHUNKS, y compris si la whitelist refuse. Vérifier 5 cycles SPBLOOD, 10 SPCHUNKS (6 slots natifs à 15 i/s, 12 phases HD à 30 i/s par cycle), superpositions, ombres, décès répétés ; test réel chair, bris pétrifié et créature `color_chunks=255`.

Pas de modification DLL, catalogue ni installation dans cette investigation.

## MPFIX v17 — installation 2026-12-19

- `effect_secondary_scope.h` autorise SPBLOOD ; `effect_indexed_palette.h` ajoute profil Blood (palette fixe et masque 185 indices natifs, SHA stock `0FF12A2C943534D0EFDBB66A60A4E880392BD8B9BCB3E0E27AA1508A4416C3FA`, palette du carrier installée identique sur 256 indices). Transfert RGB/alpha et mélange normal pris en charge ; composition avec préfixe SPSHADOW identique au chemin SPCHUNKS existant. Opacité déduite des indices réellement utilisés. Profil SPCHUNKS conservé.
- `effect_animation_x4_registry.cpp` précharge 300 backings SPBLOOD/SPCHUNKS pour démarrages à slot aléatoire : 2 951 872 octets retenus, sous réserve bornée de 8 MiB / 512 frames. `hooks.cpp` trace finale `DEATH_FRAGMENT_DRAW` par BAM, animation, cycle/slot/phase, backing, nombre de couches, HD/vanilla/no-draw et cause, plafonnée par ressource/résultat.
- MSVC 2019 x64 Release. Quatre tests effet réussis : ownership/composition, frame cache, texture cache, registre. Sonde du vrai registre Steam dev `--metadata-mib 64 --streaming` : 180 contrats cycle/slot/phase (5+10 cycles ×12 phases), 300 backings préchargés, zéro échec stockage. QA réelle de l'explosion en attente.
- DLL v17 installée `90419AC6B53B44899382DC669C1DD5A1E1AEE701099AB76D99C8F2B11F189AB6`. Catalogue créatures `4580D0013A34C4E931D627BEB3A9744B8664BA9C9BC01A244F272326CF017388`, registre effets `CF4C19DEDE312B5166A9AB236D53222C79B3A0AF40459C62890EDB6761898BD4`, INI `417CF4877F8E4436A934F0304E0289ED10051C733A0150EBA3912D2D953A5F96`, tous conservés et vérifiés.
- Retour v16 : `backups/bg2ee-installations/2026-12-19_mpfix-v16-before-death-fragments/InfinityEngine-Enhancer.dll`, SHA `866BF19994A4D2910340EE8ADBED1B07E26D2267A003AA875D38496FFAD78C67`. Fermer jeu/InfinityLoader avant restauration. Build, test et contrat : `.work/multipart-hd-fix-20261219-v17/`.

## Retest 2026-12-19 13:08 et recompilation v17

- Utilisateur confirme visuel chair. `SPBLOOD` 13:08:43.703–13:08:44.066 : 96 traces plafonnées `result=hd`, 0 vanilla/no-draw, cinq IDs 0200–0240, 60 traces `EFX_BOUND_PHASE` (5×12), deux couches, palette réalisée appliquée. Compteur GPU avant explosion 0, après 960 draws, 0 drawMisses/CPU misses, 0/8 firstSubmitMisses. Préchargement 300 frames confirmé. SPCHUNKS pas retesté dans cette session.
- 16 warnings eau sur la v17 initiale : CMake avait utilisé le registre par défaut au lieu de `build/beta2-r10/water-registry.json` (v16). Reconfiguré `IEE_WATER_ROUTE2_ALLOW_REGISTRY_CHANGE=ON` et `IEE_WATER_ROUTE2_REGISTRY` identique à v16 ; header généré SHA `7D2B9FECB2F4569ECF1EFAACD3BA006C01C4ABB4F97B99B1B3C32BB922601A19` identique, objet `water_route2_registry.cpp.obj` recompilé et DLL reliée. SHA v17 actuel installé `48C0A9E0C00FD7868A76B2B2A4188EC08FB348CFE60EE45932105F9D91A2075E`. Source effets et catalogue inchangés ; v17 initiale conservée `.work/multipart-hd-fix-20261219-v17/initial-v17/`. Vérification startup après recompilation à venir.
