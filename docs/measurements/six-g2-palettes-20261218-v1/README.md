# Six palettes Monster G2 — Steam dev, 2026-12-18

- Autorisation utilisateur : corriger les 6 IDs restants du [diagnostic v15](../efreeti-ground-v15-20261218/README.md). 42 feuilles HD, 28 noms de BAM distincts (trois marins partagent NSAI avec trois palettes distinctes), 19 382 frames.
- `7F43 YOCHLOL` MOTYG2/21–26 : MOTY_Y2 ; `7F52/53/54 SAILOR_GREEN/RED/DARK` NSAIG2/21–26 : NSAI_G2/R2/D2 ; `7F55 CRUSADER_SOLDIER` NSOLG2/21–26 : NSOL_C2 ; `7F60 SNAKE_WATER` MSNKG2/21–26 : MSNK_W2. Palettes BMP stock G1/G2 exactes, 256 entrées. Correction palette source G2 uniquement ; I/F, partenaires, géométrie, séquences et annexes 30 i/s conservés octet pour octet. Recoloration des indices HD existants, pas de réinférence.
- Sonde : 19 382/19 382 frames acceptent E2 et refusent E1 ; résolution moteur 21 861 slots natifs, 6 611 intermédiaires. Réaudit 130/130 routes G1/G2 des dix Monsters à double palette distincte conformes. 13 336 autres shards, 63 869 routes inchangés. [Reçu](catalog-receipt.json), [reproduction](repair.py).
- Catalogue installé `CD0FE6BED956AE8483F7F9A79BDD7FD58E49C6306068A975F68898ADAA32A37A`. DLL v15 `15FC2449642645CE29A80D008319033BEAFD96699D04E974632F6CB6CD428E44`. 42 SHA des shards vérifiés après copie. Retest visuel six IDs à faire (série A).
- Retour catalogue : `backups/bg2ee-installations/2026-12-18_before-six-g2-palettes/CreatureSprites-XN.catalog` (SHA `2090C2C76D5EC16F82536FBE477D0A5A925D14CFE9030829F08254544AB7C917`). Fermer jeu/InfinityLoader et restaurer ce fichier vérifié ; anciens shards conservés. Travail `.work/six-g2-palettes-20261218-v1/`.

- Six CRE de test hostiles ajoutés dans override Steam dev pour la QA combat G2 ; template GENEFN01, script spécifique/dialogue vidés, animation/nom/variable propres, IA générique et arme native conservées. SHA vérifiés : [qa-creatures.json](qa-creatures.json). Invocations dans QA V2. Aucun CRE stock remplacé.

- QA utilisateur 2026-12-18 17:20:39–17:21:29 : six CRE hostiles validés. Chaque ID affiche G2/G21/G22 HD ×2 ; intermédiaires observés ; zéro avertissement/repli. Catalogue 63 869 routes.
