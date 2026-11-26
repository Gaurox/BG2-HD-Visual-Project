# Carte de zone · témoin et prototype après deux clics

AR1000 de jour, sauvegarde Gouvernement. Clic nord-ouest, clic sud-est environ 400 ms plus tard, Échap rapide. Quatre processus neufs, ordre A/B/B/A. A utilise la file Lua synchrone. B utilise la sélection au clic, le worker, l’envoi après présentation et la conservation des copies du [prototype précédent](../map-opening-dynamic-20261126-v1/README.md). Même DLL instrumentée dans les deux cas, alias BIF en carte, cache Windows conservé, limite EEex à 30 images/s et affinité du jeu `16/17` sur l’i7-13700KF. Le poste conserve sa RTX 5090, ses 64 Gio et son stockage.

## Attribution

Les mesures portent sur les intervalles entre présentations terminées entre Échap et la stabilisation du sol HD. Les phases de `CResPVR::Demand` sont jointes par identifiant de présentation. Le solde couvre le temps hors des appels mesurés. Les durées de lecture sont observées côté moteur et incluent les effets du cache Windows. Le premier calage a identifié puis corrigé l’initialisation des sondes côté témoin. Il est exclu du comparatif.

| Passage | Pire intervalle | Fin de cette image après Échap | `Demand` sur cette image | Plus forte rafale `Demand` au retour | Échap → HD stabilisée |
|---|---:|---:|---:|---:|---:|
| A1 | 86,38 ms | 114 ms | 5,84 ms | 65,52 ms | 514 ms |
| B1 | 111,35 ms | 113 ms | 0 ms | 32,49 ms | 446 ms |
| B2 | 112,79 ms | 171 ms | 0 ms | 29,15 ms | 443 ms |
| A2 | 98,23 ms | 112 ms | 5,75 ms | 70,54 ms | 475 ms |

La rafale maximale du témoin comprend 50–54 ms de décompression. Les deux rafales maximales du prototype utilisent les copies du worker et passent sans inflate natif mesuré sur ces images. Les pics globaux de B surviennent avant le premier envoi du cadrage final, avec zéro matérialisation mesurée. Dans A, 81–92 ms du pic se passent hors des matérialisations chronométrées. Aucun échantillon de phase invalide sur les quatre images de pic. Les 43 292 pixels stables de la région comparée concordent à cadrage final. Huit empreintes du jeu principal vérifiées avant/après. [Comparaison](ar1000.csv) · [Détail par présentation](phases-par-presentation.csv)

**Décision.** Arrêter l’ajustement du budget d’envoi pour ce scénario. B réduit la rafale HD et stabilise le terrain plus tôt. Le pire intervalle monte dans les deux paires, et le résidu dominant arrive pendant la transition avant ces envois. Conserver le sol vanilla et la file Lua comme référence, avec le worker en variante de mesure. Une suite utile se limite à une trace du fil de rendu et des attentes CPU/E/S autour des 200 premières ms après Échap sur un PC modeste réel, pour orienter un éventuel chantier distinct.

## Rejouer sur le poste

`return_dynamic.py <id> native|adaptive --double-click --phases` dans `.tmp/map-opening-vanilla-20261126-v1/`. `verify_double_abba.py <captures> <sortie> <id> …` établit le pic exact et son attribution. DLL `97738BEF171F151996CBD29D388893FECE1154FAD5E1F48FB21E37AC5B9D92C7` compilée dans `.tmp/map-opening-dynamic-20261126-v1/`. [Patch de mesure](sonde.patch)
