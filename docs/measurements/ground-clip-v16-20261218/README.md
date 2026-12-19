# MPFIX v16 — clipping des objets au sol, Steam dev 2026-12-18

- Repro v15 : 17:23:11.381 `GROUND_ICON_DRAW result=vanilla resrefs=GSW2H01,GTREAS01,GLEAT01 reason=layer exceeds native pile surface submitted=3 HD_layers=3 size=54x27`.
- `ground_icon_x2.cpp::bind` : intersection de chaque couche (coords logiques, calcul int64) avec surface FX native ; lecture HD ×2 relative au placement original, clipping corps/contour, couche entièrement hors champ ignorée. Composition, éclairage, masque d'occlusion et cache texture conservés. Applicable aux 67 ressources du registre. Trace bornée `GROUND_ICON_CLIP` + `GROUND_ICON_DRAW` v15.
- Probe hors jeu : 4 356 comparaisons exactes avec référence raster par texel, 67/67 assets réels, bords/corners, hors surface, int min/max, surbrillance, teintes et pile synthétique GSW2H01/GTREAS01/GLEAT01 54×27. Compilation MSVC 2019 x64 Release réussie. QA jeu du cas signalé ouverte.
- DLL v16 installée `866BF19994A4D2910340EE8ADBED1B07E26D2267A003AA875D38496FFAD78C67` ; catalogue `CD0FE6BED956AE8483F7F9A79BDD7FD58E49C6306068A975F68898ADAA32A37A` ; GroundItems-X2.registry `F97DD9E998E032895CEA6CAFA972BB85E5E4021A05B6E3C21661E72B1B8AD08E` ; INI `417CF4877F8E4436A934F0304E0289ED10051C733A0150EBA3912D2D953A5F96`.
- Retour v15 : `backups/bg2ee-installations/2026-12-18_mpfix-v15-before-ground-clip/InfinityEngine-Enhancer.dll`, SHA `15FC2449642645CE29A80D008319033BEAFD96699D04E974632F6CB6CD428E44` vérifié. Fermer jeu/InfinityLoader avant restauration.
- Build/probe/log : `.work/multipart-hd-fix-20261218-v16/`.

- Retest 2026-12-18 17:31:04–17:32:11 : logs répartis entre .1.log et .log ; 14/14 tas logués HD, 0 repli, 2 clips, six tas GLEAT01 HD. Cas GLEAT01 17:31:42.514 : origine (11,3), asset 28×27, surface 54×27, clip (11,3)–(39,27) ; composite HD. H17–H19 30/30 HD, zéro avertissement. Validation technique acquise ; visuel utilisateur non consigné explicitement.
