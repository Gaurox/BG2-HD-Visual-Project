# Suivi des optimisations — Baldur’s Gate 2 HD

[Plan et critères de qualification](PLAN_OPTIMISATION_HD.md)

## Validation portable du 26 novembre 2026

| Périmètre | Validation utilisateur | Décision |
|---|---|---|
| Carte de zone `avec_opti` | Le jeu fonctionne aussi bien sur le PC pro que sur le PC perso. Constat visuel et fonctionnel. | Retenir le préfiltre UI, `libdeflate` et le retour HD ciblé sur AR0700 et AR1000 de jour dans le périmètre essayé. [Pilote de retour](docs/measurements/map-opening-pilot-20261126-v2/README.md) |
| Eau Route 2 | Les deux shaders corrigent les flashs noirs sur le PC pro dans `avant_opti` et `avec_opti`, avec les deux options actives. L’utilisateur ne perçoit pas de différence d’animation. | Retenir la phase du moteur pour l’échantillonnage, avec composition Route 2 et opacités appariées. [Diagnostic](pipeline/water/VALIDATED_WATER_RECIPES.md) · [Inventaire renderer](releases/BG2-HD-Upscale/manifests/renderer-bundle.json) |
| Contours d’AR3000 | Dev, contours propres à sec et sous la pluie, options d’eau toutes deux à `false` puis toutes deux à `true`. | Intégrer la DLL validée. En mode Route 2 coupée, seules les entrées d’opacité d’AR3000 sont chargées, avec les mêmes contrôles WED/TIS/PVRZ. [Inventaire renderer](releases/BG2-HD-Upscale/manifests/renderer-bundle.json) |

**Validation des optimisations.** Accepter les gains vérifiés sur le PC perso dans le périmètre de chaque essai. Regrouper le prochain passage sur le PC pro à la toute fin du projet, sur le candidat final.

### Généralisation de la carte vanilla

- **Décision utilisateur.** Pilote vanilla validé sur AR0700 et AR1000 de jour. Candidat généralisé avec un chemin commun et une sélection par compatibilité. Prioriser la QA sur la charge HD. Sur la base portable, 119 variantes admissibles utilisent seulement 1 à 4 pages HD.
- **Générateur.** `python -B pipeline/scripts/build_map_opening.py --game <base sans le pilote> --output <nouveau-dossier>`. `--area AR0700` limite le lot, `--test-copy <nouvelle-copie>` produit une installation d’essai indépendante. `map-opening.json` donne les variantes, les motifs de repli et les empreintes des fichiers. Utiliser l’exécutable Steam x64 2.7.3.0 et le rappel EEex du pilote.
- **Résultat de construction.** Base portable `avant_opti`, 288 variantes préparées sur 353, dont neuf de nuit. 1 477 alias pointent vers les pages dans les BIF existants. Une page HD absente au plus par rappel, au cadrage choisi, jusqu’à la fin du zoom de retour.
- **Replis.** La bascule requiert un zoom actif à l’ouverture, un terrain sec et les deux TIS attendus dans les emplacements du WED vivant. 63 variantes protégées par le registre d’eau, dont AR1000 et AR3000, restent en HD. Le journal de `avec_opti` montrait déjà le rejet des deux entrées Route 2 d’AR1000 après ajout du second terrain. AR0510 et AR1900N restent en HD avec leurs indices hors table. La qualification ingame de l’extension reste distincte de celle du pilote.
- **Vérification.** 288 paires WED/TIS et 1 477 locators conservés. Cycle Lua simulé avec recentrage, nuit, pluie et zoom coupé. AR0700 de jour confirmé sur la copie généralisée avec le renderer rapide, terrain vanilla sur la carte et retour HD après recentrage. Route 2 validée à 188/188 au démarrage. Nouveau parcours AR0406 interrompu avant chargement.

### Carte vanilla avec eau Route 2

- **Mécanisme.** `build_map_opening.py --route2` ajoute un TIS vanilla et des alias BIF pour chaque variante d’eau. `IEE-map-terrain.index` active la substitution du récepteur de `CInfTileSet::Render` pour le sol pendant la carte et le zoom de retour. Le WED, les emplacements du moteur et les contrôles d’identité Route 2 restent identiques. Repli HD sous la pluie, sans zoom à l’ouverture ou en cas d’identité native incohérente.
- **Construction.** 351 variantes sur la base portable, dont 63 via le renderer et 288 via le pilote existant. 807 alias BIF pour les 63. WED de ces variantes conservés à l’octet près. AR0510 et AR1900N restent en HD. Génération ciblée `--area AR1000 --route2`, génération du lot `--route2`.
- **AR1000 de jour, 30 i/s.** Gouvernement, clic éloigné, Échap et réouverture. 99,96 % des 13 521 pixels discriminants de la carte suivent le témoin vanilla. Les 5 633 pixels discriminants du retour recentré suivent le témoin HD. Le shader utilise la même page, `q=0.4`, 72 phases à 30 i/s et le même blend sur les deux sols. Retour HD engagé 375 ms après Échap sur le passage en temps réel.
- **AR3000 de jour, 30 i/s.** Cinq slots WED occupés. Les quatre overlays Route 2 sont dessinés pendant l’affichage du sol vanilla. Bascule et retour HD observés après recentrage. Première rafale large à 67,75 ms, avec quatre pages d’eau de 4 096² chargées dans la même image. La fenêtre instrumentée complète atteint 166,55 ms. Qualification visuelle des autres variantes ouverte.
- **Vérification.** Registre 188/188 aux deux démarrages, `iee_tests` et 11 tests ciblés eau réussis. Copie d’essai, rapport, traces et captures dans `.tmp/ar1000-vanilla-route2-20261126-v1/`.

### Campagne en jeu des variantes jour/nuit — 27 novembre 2026

- **Décision utilisateur** — Généraliser la bascule vanilla en mode carte à toutes les zones, grandes ou petites. La prochaine intégration est suivie dans le [manifeste candidat](releases/BG2-HD-Upscale/manifests/map-opening-release-candidate.json).
- **Inventaire corrigé** — 369 zones et 31 variantes de nuit. Le générateur couvre 353 WED `AR` et 47 WED `OH`. Alias disjoints `ZV` et `XV`. OH6460 réutilise le TIS HD OH8100 et possède l’alias vanilla XV6460. 398 bascules préparées, deux replis HD et 2 786 alias BIF. Les ressources et l’index Route 2 des `AR` du lot précédent ont les mêmes empreintes.
- **Route 2 à sec** — 63/63. Ouverture avec sol vanilla, clic de recentrage, retour au sol HD. 60 variantes avec composition Route 2 instrumentée pendant la bascule. AR0300N, AR2000N et AR6300 utilisent aussi le passage `fpTone` sans composition Route 2 sur le témoin HD, au même cadrage et avec les mêmes paramètres de mélange relevés.
- **Route 2 en état pluie** — 24/24 variantes avec le bit météo de l’ARE. Terrain HD et identité d’eau humide dans les traces. AR0300 et AR2500 ont nécessité le maintien de la pluie via les compteurs natifs du profil d’essai. 22 parcours avec la pluie déclenchée par la console du jeu.
- **Autres cartes à sec** — 290/290 `AR` et 47/47 `OH`. Repli HD vérifié sur AR0510 et AR1900N. Le moteur charge AR1900 au Bosquet dans la configuration normale. Le WED AR1900N a été testé avec le bit de nuit étendue activé temporairement sur l’ARE de la copie d’essai. OH6460 et OH8100 reviennent au TIS OH8100 après fermeture.
- **Contrôle du candidat AR/OH** — DLL x64 Release recompilée, `iee_tests` réussi. AR0700 et AR1000 rejouées sur la copie étendue.
- **Preuves** — `.tmp/map-qa-20261127-v1/coverage.csv` référence les captures et traces par WED. Les comparaisons HD / vanilla sont dans `route2-temoins-v1/`.
- **Installation dev** — `config://bg2ee_game_root`, reçu `.tmp/map-opening-dev-20261127-v1/installed.json`, sauvegarde `backup/`. Le pilote AR0700/AR1000 est remplacé par le lot validé. Démarrage `startup.json` avec substitution chargée pour 63 WED. Registre eau dev à 8/188 avant et après, lié aux pages RDO déjà présentes. [Suivi eau](pipeline/water/VALIDATED_WATER_RECIPES.md)

| Lot | État au 24 novembre 2026 | Dernière décision |
|---|---|---|
| P0.0 · Référence AR1000 | Mesurée sur le poste de développement | Garder « Gouvernement » et le trajet zoom → carte de zone → carte du monde pour les comparaisons. |
| P0.1 · Référence eau Route 2 | À qualifier en jeu | Pages historiques identifiées et vérifiées. Validation visuelle selon le plan. |
| P0.2 · Préfiltre d’empreinte UI | Implémenté, validé localement sur AR1000 | Conserver le changement source. Premier affichage complet de la carte de zone **−25 %**. Qualification sur PC modeste ouverte. |
| P0.3–P0.5 · Démarrage | À réaliser | Comparaisons indépendantes des atlas, hooks et têtes d’effets. |
| P1.1 · Décompression PVRZ | Implémentée, validée localement sur AR1000 | Conserver en option. Premier affichage complet de la carte de zone **−42 %** par rapport au préfiltre seul. Qualification sur PC modeste ouverte. |
| P1.2 · Chargement des pages entre images | Sélection CPU E retenue pour AR1000 | Autre cadrage, quatre cœurs P. Pic à 19 s de 55 à 64 ms hors passage atypique. Inflate dominant. |
| P1.3 · Chargement progressif des décors animés | Pilote AR0700 validé sur la vue de la fontaine | Préparation synchrone **−91 %**, détour de chargement **−35 %**. Option conservée, qualification sur PC modeste ouverte. |
| P1.4 · Métadonnées et poses des acteurs | Pilote AR0700 mesuré en A/B | Attente du catalogue à l’entrée **−75 %**, pire intervalle **−53 %**. Option conservée pour « acteur ». |
| P1.5–P2 · Chargements et rendu | À réaliser | Priorité selon les pauses restantes et les mesures sur le matériel cible. |

## AR1000 · Référence initiale

- Sauvegarde « Gouvernement », BG2EE 2.7.3.0, installation existante avec télémétrie, cache Windows conservé, environ 60 présentations/s.
- Premier affichage complet de la carte de zone en **915–928 ms**, puis **334–378 ms** à la réouverture. 72–73 matérialisations de pages lors de l’expansion initiale et zéro sur la répétition dans la fenêtre instrumentée. Plus long intervalle de présentation **476–595 ms** au premier passage.
- Au troisième cran du zoom, **67–71 ms** jusqu’au changement visible, puis **24–39 ms**. Carte du monde, **51–55 ms** après relâchement du bouton, puis **27–34 ms**.
- [Protocole, empreintes et données initiales](.tmp/ar1000-perf-20261123-v1/MESURES_AR1000.md)

## P0.2 · Préfiltre d’empreinte UI — 23 novembre 2026

Le substituteur compare le format, les dimensions et la taille de l’envoi aux atlas prêts. Au plus un calcul FNV-1a par envoi avec un candidat. L’empreinte, la sélection d’atlas et le contenu du remplacement restent ceux du chemin existant. [Source](engine/InfinityEngine-Enhancer/source-patchee/src/iee/biglogo_ui_upscale.cpp#L332)

**Protocole.** Quatre nouveaux processus dans l’ordre `a2 → b2 → b3 → a3`. A et B compilés dans le même répertoire MSVC 2019 x64 Release. Seule unité recompilée pour la DLL B, `biglogo_ui_upscale.cpp`. Même sauvegarde « Gouvernement », même INI de développement (SHA-256 `5457AFFA56C78E8DE7D0845294C01F5FFC2B9355C8657AD99C6162F9D012938B`), même trajet, cache Windows conservé. Chronométrage visuel QPC sur captures du jeu toutes les ~12 ms. Les intervalles entre présentations et le temps cumulé de `CResPVR::Demand` viennent du journal du renderer.

| Mesure, médiane de deux essais par variante | A · Référence | B · Préfiltre | Delta |
|---|---:|---:|---:|
| Carte de zone initiale · entrée → affichage complet | 922 ms | 689 ms | **−233 ms (−25 %)** |
| Carte de zone initiale · pire intervalle dans les huit premières images de l’expansion | 502 ms | 292 ms | **−209 ms (−42 %)** |
| Carte de zone initiale · Demand cumulé dans les mêmes images | 861 ms | 616 ms | **−245 ms (−28 %)** |
| Carte de zone initiale · matérialisations / blocs compressés soumis dans les mêmes images | 73 / 292 Mio | 73 / 292 Mio | 0 |
| Carte de zone initiale · CPU dans les appels d’upload compressé | 25,16 ms | 24,47 ms | −0,69 ms |
| Carte de zone répétée · entrée → affichage complet | 371 ms | 360 ms | −11 ms |
| Carte de zone répétée · pire intervalle de l’expansion | 16,88 ms | 16,93 ms | +0,05 ms |
| Zoom terrain initial · entrée → changement au troisième cran | 74 ms | 52 ms | −22 ms |
| Zoom terrain répété · entrée → changement au troisième cran | 31 ms | 27 ms | −4 ms |
| Carte du monde initiale · relâchement du bouton → affichage | 56 ms | 50 ms | −6 ms |
| Carte du monde répétée · relâchement du bouton → affichage | 27 ms | 36 ms | +10 ms |

- **Reproductibilité du gain principal.** Temps jusqu’à la carte de zone complète, A 925/919 ms et B 675/703 ms. Demand cumulé du burst, A 852/871 ms et B 605/626 ms. Les deux paires gagnent environ 245 ms de Demand pour les mêmes 73 pages et les mêmes 292 Mio. Dans la fenêtre de compteurs plus large, les quatre essais comptent 76 matérialisations et 91 369 072 octets au compteur d’E/S de processus. Les petits écarts de l’écran du monde et des répétitions restent du même ordre que la résolution de capture et la dispersion.
- **Vérification visuelle et fonctionnelle.** `iee_menu_upscale_tests` accepte 71 payloads gameplay et 7 sélecteur. Le test vérifie l’isolation des options, le refus du mauvais hash/format/dimensions et l’état après libération. Les 73 pages du registre dynamique passent le test sur les PVRZ installés, y compris le rejet d’un octet modifié. Les quatre sessions remplacent les mêmes cinq atlas du monde. Sur deux paires de captures, la zone centrale de la carte du monde est identique pixel par pixel. Les différences de la carte de zone sont localisées dans le cadre central, déjà présentes entre les deux essais A.
- **Décision et suite.** Préfiltre retenu pour les essais suivants. La première carte affiche encore un blocage de **277–308 ms**. P1.1 devra mesurer l’inflation seule et le résidu de Demand sur cette même charge, puis P1.2 pourra viser le nombre de matérialisations par image. La qualification iGPU, 8 Go et HDD reste ouverte.
- **Retour arrière.** DLL d’origine restaurée et vérifiée après chaque essai (SHA-256 `C3934AD10D8FCA5AE41A338864A834EF392603F0A1587426AE3B9334C5886304`). Le changement source se limite au substituteur UI. Aucune intégration release effectuée.

**Identités des DLL d’essai.** A `8F6BD8C09769D1769D962ECCB33BF700040F966895D8D9939562AD4F47F049FE`. B `9E3AF1C8F6474F94E9BC44064C883492AC2C3C4DAC18A6C6DBFE1A27548CE6D8`.

[Résultats détaillés par essai](.tmp/ar1000-prefilter-20261123-v1/comparaison.csv) · [Analyse](.tmp/ar1000-prefilter-20261123-v1/analyser.py) · [Script de comparaison locale](.tmp/ar1000-prefilter-20261123-v1/mesurer.ps1)

## P1.1 · Décompression PVRZ avec libdeflate — 23 novembre 2026

- **Candidat.** libdeflate 1.26 lié statiquement avec `IEE_ENABLE_PVR_LIBDEFLATE=ON`, activation locale par `EnablePvrLibdeflate=true`. Activable uniquement au point de décompression validé de `CResPVR::Demand`, pour les buffers de la ressource active. Un décompresseur par thread, sortie dans le tampon alloué par le moteur. Les tailles, le checksum zlib et la consommation intégrale du flux déterminent l’admission. zlib native reprend les cas refusés. Les pages préparées déjà validées gardent la priorité. [Libdeflate 1.26](https://github.com/ebiggers/libdeflate/tree/92e6a0db9fa848d742f9eb286c92afc60f2c3dda) · [Décompresseur](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/pvr_fast_inflate.cpp)
- **Égalité binaire.** Le même décompresseur a été testé face à zlib 1.3.2 sur les **8 001 destinations PVRZ** de la version et les **103 pages AR1000 installées**. Les **26 376 945 184 octets** décompressés correspondent intégralement, en-têtes et blocs de texture compris. Le banc rejette aussi six entrées invalides ou hors contrat (flux tronqué, octet en trop, tailles de sortie trop courte/longue, checksum altéré, source nulle).
- **Temps CPU hors jeu.** 44,43 s sous zlib, 19,42 s sous libdeflate sur ce corpus. Chronométrage des appels seuls, E/S et allocations des tampons hors mesure. Le benchmark en jeu mesure séparément la zlib du moteur et le chemin complet libdeflate, contrôles inclus.

**Comparaison en jeu.** Préfiltre UI actif dans les deux variantes. Même DLL SHA-256 `495E10C8D37E7E142E9EA28E17121135649AC844309BE37E55363D4F597D8DB3`, seul `EnablePvrLibdeflate` varie. Quatre nouveaux processus dans l’ordre `z3 → l1 → l2 → z2`. Même sauvegarde « Gouvernement », même trajet, cache Windows conservé et mêmes sondes qu’en P0.2. Le prototype B1 existant n’a fourni aucune page sur AR1000.

| Mesure, médiane de deux essais par variante | Préfiltre + zlib native | Préfiltre + libdeflate | Delta |
|---|---:|---:|---:|
| Carte de zone initiale · entrée → affichage complet | 688 ms | **398 ms** | **−290 ms (−42 %)** |
| Carte de zone initiale · pire intervalle dans les huit images de l’expansion | 287 ms | **87 ms** | **−200 ms (−70 %)** |
| Carte de zone initiale · Demand cumulé dans les mêmes images | 620 ms | 315 ms | −305 ms (−49 %) |
| Carte de zone · décompression cumulée, fenêtre couvrant les 76 appels | 547 ms | **247 ms** | **−301 ms (−55 %)** |
| Carte de zone initiale · matérialisations / blocs compressés dans les huit images | 73 / 292 Mio | 73 / 292 Mio | 0 |
| Carte de zone répétée · entrée → affichage complet | 363 ms | 366 ms | +4 ms |
| Zoom terrain initial / répété · changement au troisième cran | 52 / 22 ms | 37 / 24 ms | −15 / +2 ms |
| Carte du monde initiale / répétée · relâchement → affichage | 80 / 32 ms | 49 / 30 ms | −31 / −3 ms |

- **Reproductibilité et attribution.** Carte de zone initiale 711/665 ms sous zlib, 392/404 ms avec libdeflate. Les deux essais rapides servent **76/76** décompressions dans la fenêtre large, sans repli natif. Les quatre essais chargent le même volume logique (91 369 072 octets au compteur d’E/S de processus). L’upload CPU des 73 pages instrumentées reste autour de 24 ms. Les résultats du zoom et de la carte du monde varient entre paires. Aucun gain stable quantifié pour ces gestes et les réouvertures.
- **Vérification visuelle.** Les 103 pages AR1000 repassent la comparaison avec le runtime C++ de la DLL. L’intérieur de la carte du monde est identique pixel par pixel dans les deux paires. Les captures de la carte de zone diffèrent localement dans le cadre central, où l’affichage varie aussi entre essais de même variante. Le contrôle intégral des PVR confirme l’identité du contenu des textures.
- **Décision et suite.** Option retenue pour les essais suivants. Le pic subsistant est de 86–87 ms sur ce poste. P1.2 peut viser la répartition des chargements entre images. Avant activation par défaut, valider sur matériel modeste et avec le profil de jeu sans sondes.
- **Retour arrière.** `EnablePvrLibdeflate=false` rétablit la zlib native. DLL et INI d’origine restaurés et vérifiés après chaque essai. L’activation par défaut et la distribution restent au niveau de la dernière version livrée.

[Comparaison par essai](.tmp/ar1000-libdeflate-20261123-v1/comparaison.csv) · [Mesure et analyse](.tmp/ar1000-libdeflate-20261123-v1/analyser.py) · [Vérification binaire](.tmp/ar1000-libdeflate-20261123-v1/verify_pvr.cpp). Traces et captures dans `E:/BG2HD-tests/ar1000-libdeflate-20261123-v1/captures`.

## P1.2 · Chargement des pages entre images — 23 novembre 2026

**Pilote.** Plan privé de 31 pages BC3 2 048², pris dans l’ordre des premiers dessins de terrain observés à l’ouverture de la carte de zone sur « Gouvernement ». Chaque liaison est vérifiée contre le WED/TIS vivant d’AR1000 de jour. Le worker prépare les copies hors rendu, avec 64 Mio de mémoire réservée au maximum. Après une présentation stable, l’ordonnanceur demande au moteur une seule page prête, sous budget souple de 8 ms à 60 Hz. Il conserve 32 places libres dans le cache natif avant toute tentative et plafonne les pages préparées soumises par le pilote à 128 Mio de PVR décodés. Les contrôles natifs d’identité et de CRC autorisent le transfert des octets exacts. Le moteur garde la main sur les autres pages et sur le rendu. Le plan est lié à une vue étroite dans cette zone. [Préparation](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_prepare.cpp) · [Ordonnanceur](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_preload.cpp)

**Comparaison.** Même DLL `C4B0711894D7C03A118399B88CC934C1C59D4FD4F7684B9D026E68AEBC167C21`, préfiltre et libdeflate dans les deux variantes. A garde le plan AR0900 existant, inactif sur la sauvegarde. B pointe sur les fichiers privés AR1000. Quatre processus neufs, ordre `a3 → b1 → b2 → a2`, cache Windows conservé. Même suite d’entrées AR1000, carte ouverte environ 19 s après le clic « Charger ». Le test inclut la première vue, le zoom, la carte de zone et la carte du monde avec répétitions.

| Mesure, médiane de deux essais par variante | A · Préfiltre + libdeflate | B · + préchargement | Delta |
|---|---:|---:|---:|
| Carte de zone initiale · pire intervalle dans les fenêtres renderer couvrant l’ouverture | 79,53 ms | **50,34 ms** | **−29,19 ms (−37 %)** |
| Carte de zone initiale · entrée → affichage complet | 401,94 ms | 396,46 ms | −5,48 ms |
| Carte de zone · matérialisations pendant l’ouverture, fenêtre large | 76 | **45** | −31 |
| Carte de zone · Demand cumulé, même fenêtre | 314,59 ms | 183,24 ms | −131,35 ms |
| Entrée de zone · clic « Charger » → première vue du terrain | 494,35 ms | 500,09 ms | +5,75 ms |
| Carte de zone répétée · entrée → affichage complet | 363,74 ms | 359,13 ms | −4,61 ms |
| Zoom terrain initial · changement au troisième cran | 37,34 ms | 37,22 ms | −0,12 ms |
| Carte du monde initiale · relâchement → affichage | 46,70 ms | 49,04 ms | +2,34 ms |

- **Attribution.** Pics complets de 80,36/78,71 ms en A et 52,78/47,91 ms en B. Les huit premiers intervalles de l’expansion en B culminent à 16,50/16,71 ms, puis le reste de l’expansion matérialise d’autres pages. Les fenêtres renderer de cinq secondes couvrent aussi des images adjacentes et donnent un plafond sur le pic complet. Les écarts de délai total et des autres gestes restent du même ordre que la résolution de capture (~12 ms) et la variabilité. Les deux B soumettent 31 pages validées avant l’ouverture, sans éviction lors des soumissions. Les plus longs appels de préchargement durent 3,30/2,66 ms. Les plus longs intervalles immédiatement après une soumission durent 20,33/17,80 ms.
- **Coût et qualité.** Le worker atteint 62,44 Mio réservés. Le moteur reçoit 124 Mio de blocs BC3 plus tôt. Les copies privées représentent 39,14 Mio sur disque, avec une lecture de préparation en plus de la lecture native. Les 31 copies ont le SHA-256 des PVRZ installés. Les captures intermédiaires montrent l’expansion native continue. Dans les comparaisons du rendu final, les différences de la carte de zone ont lieu dans le cadre central, où elles existent aussi entre contrôles. La zone centrale de la carte du monde est identique pixel par pixel dans les deux paires.
- **Décision et retour arrière.** Garder le pilote privé comme option de développement pour réduire les à-coups. L’ouverture immédiate après l’entrée, les variantes de nuit/pluie, les autres caméras et les PC modestes restent à qualifier. Les limites actuelles privilégient la scène testée. Pour revenir au préfiltre + libdeflate, rétablir les deux chemins de plan existants ou désactiver ensemble `EnableMapPagePrepare` et `EnableMapPagePreload`. DLL et INI installés d’origine restaurés et vérifiés.
- **Tests.** `iee_tests` passe en Release x64, y compris les liaisons historiques AR0900, les rejets hors périmètre et l’admission à 60 Hz après une image stable.

[Mesures par essai](.tmp/ar1000-viewport-20261123-v1/comparaison.csv) · [Contrôle visuel](.tmp/ar1000-viewport-20261123-v1/carte-controle.png) · [Générateur du plan](.tmp/ar1000-viewport-20261123-v1/prepare_plan.py). Traces et captures dans `E:/BG2HD-tests/ar1000-viewport-20261123-v1/captures`.

### P1.2 · Ouverture précoce et répartition des pages — 24 novembre 2026

- **Diagnostic.** Quatre premières ouvertures d’AR1000 de jour sur « Gouvernement » (`a3`, `b1`, `b2`, `a2`). Les traces de tuiles, recoupées avec les liaisons WED/TIS, couvrent les mêmes 72 pages de l’atlas de terrain. Les deux ouvertures avec le pilote s’étendent à 13 groupes de dessins. Leurs groupes tardifs contiennent jusqu’à 10 et 9 pages de terrain encore à charger. La sonde passe de 8 à 24 présentations pour mesurer ces groupes directement lors du prochain essai.
- **Candidat.** Sélectionner 31 pages pour réduire le plus gros groupe restant, puis ordonner les pages pour obtenir un gain dès les premières soumissions. Rejeu hors jeu ci-dessous. Sur deux traces tenues à l’écart de la sélection, la variante à 31 pages donne au plus 7 pages restantes par groupe. Les limites de 64 Mio côté worker, 128 Mio soumis au moteur et une soumission par présentation restent celles du pilote. Les 31 PVRZ copiés ont le SHA-256 de leurs correspondants installés. [Liaisons candidates](docs/measurements/ar1000-map-20261124-v1/ar1000-priority.bindings.txt)

| Pages déjà résidentes à l’ouverture | Plan du 23 novembre, maxima `a3/b1/b2/a2` | Plan candidat, mêmes traces |
|---|---:|---:|
| 0 | 16 / 10 / 9 / 16 | 16 / 10 / 9 / 16 |
| 8 | 16 / 10 / 9 / 16 | 13 / 8 / 8 / 12 |
| 16 | 16 / 10 / 9 / 16 | 10 / 7 / 7 / 10 |
| 31 | 16 / 10 / 9 / 16 | 6 / 6 / 6 / 6 |

- **Décompression du worker.** `EnableMapPagePrepareFastInflate=true` dans une DLL compilée avec libdeflate active le chemin rapide du plan AR1000 V2. Banc natif ABBA sur 31 pages, **237,44/237,20 ms** sous zlib et **119,07/118,46 ms** sous libdeflate. Les **130 025 036 octets** préparés correspondent octet pour octet. La durée inclut allocation, décodage, CRC et validation d’en-tête. Les fichiers sont déjà en mémoire au début du chronométrage. `iee_tests` passe en Release x64, y compris le repli zlib lorsque le décodeur rapide refuse un flux après avoir écrit dans la sortie. L’option est désactivée par défaut. [Mesures du worker](docs/measurements/ar1000-map-20261124-v1/worker.csv) · [Code de préparation](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/map_page_shadow.cpp)

[Détail des maxima](docs/measurements/ar1000-map-20261124-v1/prefix-replay.csv) · [Rejeu et validation sur deux traces tenues à l’écart](docs/measurements/ar1000-map-20261124-v1/replay.csv). Scripts locaux dans `.tmp/ar1000-map-20261124-v1/`, données de travail dans `E:/BG2HD-tests/ar1000-map-20261124-v1/`.

**Comparatif en jeu.** AR1000 de jour, « Gouvernement », processus neuf par essai, cache Windows conservé, aucun zoom intermédiaire. DLL `B49EC9B6A05C5A5F017E1A1E420969D2B4B019EFB34E2BAAE5F3F7CD88B668EF`. Préfiltre et libdeflate sur le chemin natif pour tous les essais. Comparaison des plans avec libdeflate dans les deux workers. `M` envoyé 8–11 ms après la première vue détectée ou 19,00 s après « Charger ». Délai visuel mesuré par capture QPC, pic en temps entre présentations sur les 24 images de l’expansion, CPU de soumission mesuré autour des appels OpenGL.

| Mesure, médiane des essais indiqués | A · Plan historique | B · Plan candidat |
|---|---:|---:|
| Ouverture immédiate · `M` → carte complète (`ae2–4` / `be1–3`) | 438,63 ms | **403,99 ms** |
| Ouverture immédiate · pire intervalle, mêmes essais | 79,42 ms (78,79–83,24) | 89,46 ms (62,88–91,63) |
| Ouverture immédiate · `Demand` / soumission OpenGL CPU, mêmes essais | 253,47 / 25,11 ms | 272,48 / 25,00 ms |
| Ouverture tardive réussie · `M` → carte complète (`al1–2` / `bl2–3`) | 385,08 ms | 374,38 ms |
| Ouverture tardive réussie · pire intervalle, mêmes essais | 49,60 ms | 40,89 ms |
| Ouverture tardive réussie · matérialisations pendant l’expansion | 44 | 41 |

- **Ouverture immédiate.** Six essais sur sept soumettent zéro page avant la sortie de vue étroite, le septième en soumet une. Sur les essais `ae2–4` et `be1–3`, la carte complète apparaît environ 35 ms plus tôt en B, avec un pic médian supérieur de 10 ms. Le premier essai `ae1` est isolé dans ce calcul, car l’entrée de zone a pris 1 085 ms contre 417–515 ms dans les autres A. Il donne 592,91 ms jusqu’à la carte complète et un pic de 191,61 ms. En l’incluant, A donne 448,13 ms pour la carte complète et 81,33 ms pour le pic.
- **Ouverture tardive.** Les cinq essais soumettent 31 pages. Les deux ouvertures réussies en B ont un pic médian inférieur de 8,71 ms et chargent trois pages de moins pendant l’expansion. En `bl1`, la capture du jeu devient noire et le reste jusqu’à la fin de la fenêtre d’observation (~2,2 s), tandis que la télémétrie enregistre 24 présentations, 49 matérialisations et un pic de 156,93 ms. Le défaut ne s’est pas reproduit dans `bl2` et `bl3`. Cause ouverte. Sur toutes les captures finales réussies, le recadrage de 401 760 pixels est identique hors du cadre central animé, dont le contenu varie aussi entre essais A. `al1` et `bl2` ont été réanalysés à partir des captures et événements d’origine après un échec d’écriture du JSON par le script.
- **Worker seul.** Sur le plan historique à l’ouverture immédiate, le retour à zlib côté worker (`ze1`, `ze2`) donne 412,75/430,28 ms jusqu’à la carte complète et 85,95/91,74 ms de pic. Le contrôle libdeflate encadré par ces deux essais (`ae4`) donne 419,21 ms et 78,79 ms. La baisse de `Demand` et du pic justifie de garder le pilote CPU en option. Le délai jusqu’à la carte complète est dans la dispersion de cette série.
- **Décision.** Garder le plan P1.2 historique et écarter le nouvel ordre. Les liaisons candidates restent archivées avec les mesures pour reproduire l’écran noir. Prochain axe, mesurer les rafales du premier affichage immédiatement après l’entrée, où le préchargement GPU a trop peu de temps pour agir. Le retour à `EnableMapPagePrepareFastInflate=false` rétablit le worker zlib. Qualification iGPU, 8 Go et stockage lent ouverte. DLL et INI installés d’origine restaurés et vérifiés après les 14 essais. [Liaisons historiques](docs/measurements/ar1000-map-20261124-v1/ar1000-historical.bindings.txt) · [Index historique `pages.index`](docs/measurements/ar1000-map-20261124-v1/ar1000-historical.pages.index)

[Données par essai, écran noir inclus](docs/measurements/ar1000-map-20261124-v1/comparaison-en-jeu.csv). Script et captures dans `.tmp/ar1000-map-20261124-v1/`.

### P1.2 · Phases de `Demand` à l’ouverture de la carte — 24 novembre 2026

- **Sonde.** `EnableMapPvrPhaseDiagnostics=true` avec `PerformanceLogs` et le pilote AR1000 historique. Journal `Map PVR loading phases` en fin de fenêtre de 24 présentations. Ouverture via `CRes::Demand+0xE2`. Lecture de l’override via `CRes::Demand+0x11E` → `0x4085D0` → `KERNEL32!ReadFile`, vérifiée sur l’exécutable Steam BG2EE 2.7.3.0. Les temps des appels imbriqués s’additionnent une seule fois. La lecture inclut le cache système. Les temps OpenGL couvrent la création de texture et la soumission côté CPU. Le reste de `CRes::Demand` et de la matérialisation est compté séparément. `iee_tests` valide la conservation des 24 images, la somme des phases, le rejet des durées incohérentes et la réinitialisation de la zone. La sonde est désactivée par défaut. [Appels corrélés](engine/InfinityEngine-Enhancer/source-patchee/src/iee/hooks.cpp) · [Calcul des phases](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/pvr_demand_telemetry.cpp)
- **Protocole.** DLL `C6655E6383A63C251086922CCFC53E15A63DE2C0238C9857ED1427A4308296A8`, plan historique « Gouvernement », les deux chemins libdeflate activés, cache Windows conservé, un processus neuf par essai. `ae1 → be1 → be2 → ae2` ouvre 6–11 ms après la première vue, A avec la sonde désactivée, B avec la sonde active. `bl1 → al1` ouvre à 19 s après « Charger ». `be3` et `be4` rejouent l’ouverture immédiate avec `EnableTilePageDiagnostics=false`. DLL et INI installés d’origine restaurés et vérifiés après les huit essais.

| Phase, bornes sur les quatre ouvertures immédiates instrumentées | Cumul dans les 24 images | Sur l’image la plus lente de chaque essai |
|---|---:|---:|
| Intervalle de présentation | | **78,53–84,50 ms** |
| `CResPVR::Demand` | 253,06–265,39 ms | **59,40–64,63 ms** |
| Décompression libdeflate synchrone | 154,74–161,76 ms | **47,29–50,68 ms** |
| Ouverture / lecture de l’override | 6,12–6,48 / 25,28–26,20 ms | 1,16–1,30 / 4,31–4,71 ms |
| CRC / copie des pages préparées | 5,62–6,57 / 18,85–20,14 ms | 0 / 0 ms |
| Appels OpenGL côté CPU | 26,78–31,21 ms | 4,31–6,62 ms |

- **Attribution.** Couverture complète, 77 matérialisations et 96 792 374 octets lus par ouverture immédiate instrumentée. 14–16 matérialisations sur l’image la plus lente, sans consommation de page préparée. Le chemin natif lit les octets compressés avant la vérification d’identité et la copie des pages préparées. Sur `be1` et `be2`, le recoupement des dessins avec WED/TIS retrouve 16 et 13 pages de terrain sur ces deux images. Aucune de ces pages ne figure dans le plan historique. Les cinq pages communes sont `A100079` à `A100083`. [Groupes d’atlas](docs/measurements/ar1000-demand-20261124-v1/pages-par-image.csv)
- **Contrôles A/B et rendu.** À l’ouverture immédiate, pics A de 77,42/78,09 ms, B de 82,96/78,87 ms. `M` → carte complète, A 418,90/405,60 ms, B 406,78/416,70 ms. À 19 s, 31 pages soumises dans les deux essais et des pics de 46,54/46,99 ms. Les huit cartes s’affichent. Les écarts sur le recadrage de 401 760 pixels restent confinés au cadre central, déjà variable entre les contrôles. Les deux ouvertures sans traces de tuiles confirment la décompression comme coût dominant.
- **Suite.** Prototyper une priorité du worker CPU pour les pages des groupes lents, découplée de l’ordre des soumissions GPU. Mesurer la disponibilité et l’utilisation effective des pages ciblées. Viser un pic médian inférieur à 55 ms sur l’ouverture immédiate et vérifier l’entrée de zone, le délai de carte complète, le budget de 64 Mio du worker, le rendu et l’ouverture à 19 s. La qualification du stockage lent reste ouverte.

[Comparatif par essai](docs/measurements/ar1000-demand-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-demand-20261124-v1/par-image.csv). Scripts, journaux et captures dans `.tmp/ar1000-demand-20261124-v1/`.

### P1.2 · Ordre de préparation CPU des pages d’AR1000 — 24 novembre 2026

- **Pilote.** Plan privé `IEE_PRIVATE_PVRZ_V3`, limité à AR1000. Douze pages BC3 de 2 048², sélectionnées sur les groupes lents de `be1` et `be2`, ajoutées à la liste CPU historique de 31 pages. Les douze copies ont le SHA-256 des fichiers natifs. Le worker suit l’ordre de l’index sous le plafond de 64 Mio. Les entrées `PRIORITY` peuvent être consommées par `Demand` et sont retirées après deux secondes si inutilisées. Le délai s’applique à la génération active. La soumission GPU utilise les mêmes 31 liaisons historiques et le chemin natif de vérification. Le plan V2 historique reste la référence. [Empreintes des copies](docs/measurements/ar1000-cpu-priority-20261124-v1/priority-sha256.json) · [Sélection hors jeu](docs/measurements/ar1000-cpu-priority-20261124-v1/replay.csv)
- **Protocole.** Vingt nouveaux processus, « Gouvernement », cache Windows conservé, libdeflate natif et worker actifs, sonde de phases active, traces de tuiles coupées, aucun zoom intermédiaire. `M` est envoyé entre 6 et 11 ms après la première vue ou à ~19 s après « Charger ». Première série `ae1 → be1 → be2 → ae2 → bl1 → al1`, DLL `55D2F1FF75C73E66AE0FFEA27C828C319064FE2397FDC89B6E4595BBAD3A2AC9`. Séries suivantes sur la DLL `DDA7ED9A4E1165B4E03E1D7F78644D6F60A3F7EF2416FA48C83BF90BE0AA3DD6`, qui autorise d’intercaler les entrées dans l’index. Ordre `ae3 → ce1 → ce2 → ae4 → cl1 → al2 → de1 → ae5 → de2 → dl1 → de3 → ae6 → ae7 → de4`.

| Ouverture immédiate | Essais | Pic médian et plage | `M` → carte complète, médiane | Copies préparées consommées, médiane | Décompression synchrone cumulée, médiane |
|---|---:|---:|---:|---:|---:|
| A · 31 pages historiques | 7 | 78,28 ms (47,75–85,35) | 416,13 ms | 30 | 157,10 ms |
| B · 12 supplémentaires en premier | 2 | 96,62 ms (90,90–102,34) | 413,78 ms | 22 | 191,02 ms |
| C · 20 historiques, 12 supplémentaires, 11 historiques | 2 | 88,40 ms (86,79–90,00) | 427,52 ms | 32,5 | 155,80 ms |
| D · 12 supplémentaires après les 31 historiques | 4 | **62,74 ms (36,39–89,30)** | **387,73 ms** | 41 | **119,07 ms** |

- **Attribution.** B copie les douze pages supplémentaires dans les deux essais. Elles prennent du budget aux pages nécessaires plus tôt. Le nombre maximal de matérialisations par image monte à 22–23, contre 14 en médiane chez A. C copie également les douze pages et concentre jusqu’à 19 matérialisations par image. D copie 11/12/12/12 pages supplémentaires et exploite les emplacements libérés au fil de l’expansion. Les pics D sont 89,30/63,61/61,87/36,39 ms. `ae5` et `de4` ont une page déjà soumise lors du passage en vue large. Sans ces deux essais, les médianes de pic A et D sont **80,50 et 63,61 ms**. Les quatre D et les sept A atteignent la même réservation CPU maximale, **65 289 995 octets**. La médiane de « Charger » → première vue passe de 503,93 à 507,12 ms, un écart de 3,19 ms dans la dispersion constatée.
- **Contrôle tardif et rendu.** Les cinq ouvertures à 19 s comptent 31 pages déjà soumises et aucune page supplémentaire encore consommée. Pic D de 53,80 ms, témoins A de 49,31 et 56,00 ms. Réservation worker à zéro avant ces ouvertures. Les 20 cartes s’affichent. Dans le recadrage de 401 760 pixels, les différences restent confinées au cadre central, déjà variable dans A. `iee_tests` passe, y compris le retrait de pages jusqu’à une génération donnée et le recyclage sans attente côté moteur. DLL et INI installés d’origine restaurés et vérifiés après chaque essai.
- **Décision.** Écarter B et C. Conserver D comme pilote optionnel pour continuer, avec le plan historique comme témoin. D améliore le pic médian d’environ 20 %, avec un pire cas supérieur au témoin et la cible de 55 ms encore ouverte. Rejouer les rafales D au-delà de 55 ms et affiner le choix des douze pages avec le même plafond. Un déclenchement plus précoce seul ne résout pas la concurrence dans la file observée en B et C. Le retour au `pages.index` V2 d’origine désactive les pages supplémentaires. Qualification PC modeste ouverte.

[Données par essai](docs/measurements/ar1000-cpu-priority-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-cpu-priority-20261124-v1/par-image.csv) · [Index D](docs/measurements/ar1000-cpu-priority-20261124-v1/historical-then-extra.pages.index). Scripts et captures dans `.tmp/ar1000-cpu-priority-20261124-v1/`.

### P1.2 · Sélection des pages à partir des demandes réelles — 24 novembre 2026

- **Sonde.** `Map PVR loading pages` ajoute à `EnableMapPvrPhaseDiagnostics` l’ordre réel des matérialisations par image et par RESREF, avec voie de chargement, temps de décompression, CRC et copie. Tampon de 48 pages par image, émission à la fin de la fenêtre de 24 présentations. Les tests natifs couvrent l’identité, la voie préparée, le dépassement du tampon et la réinitialisation de zone. [Code](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/pvr_demand_telemetry.cpp)
- **Sélection.** Quatre premières ouvertures sur D, pics 61,72 / 67,04 / 65,16 / 68,10 ms. Rejeu du coût mesuré par texture en conservant les groupes de demandes observés. Minimise le pic estimé sur `de1–3`, avec `de4` réservé au contrôle. Sur ce dernier, estimation 68,10 → 64,13 ms. E remplace `A100081`, `A100082`, `A100092`, `A100093` par `A100000`, `A100071`, `A100074`, `A100087`. Les 31 premières entrées, les liaisons GPU, le plafond de 64 Mio et la durée de conservation des 12 pages restent ceux du pilote D. Les 43 copies ont été comparées aux octets installés. Le rejeu suppose les nouvelles pages prêtes au moment retenu et fige le découpage des demandes entre images. [Sélection et empreintes](docs/measurements/ar1000-cpu-refine-20261124-v1/selection.json) · [Index E](docs/measurements/ar1000-cpu-refine-20261124-v1/refined.pages.index)
- **Variante F.** Dans les quatre premiers E, `A100003`, `A100004` et `A100064` à `A100068` sont toujours décompressées sur l’image la plus lente. Une première simulation sur trois E dégrade le quatrième. F minimise donc le pire pic simulé sur les quatre E, puis passe un nouvel A/B en jeu. Elle remplace `A100000`, `A100097`, `A100087` par `A100064`, `A100072`, `A100092`. E et F gardent les mêmes 31 entrées initiales. [Rejeu F et empreintes](docs/measurements/ar1000-cpu-refine-20261124-v1/selection-balanced.json) · [Index F](docs/measurements/ar1000-cpu-refine-20261124-v1/balanced.pages.index)
- **Protocole.** 21 processus neufs, AR1000 « Gouvernement », cache Windows conservé, libdeflate natif et worker, sonde de phases active, traces de tuiles coupées. DLL `C6FFC1A74751A811DCC9189FA9D94E9BD5A4A93CCDC5488E238724FA8F3560AC`. Ouverture 6–13 ms après la première vue, contrôle à 19 s après « Charger » et aucun zoom intermédiaire. `de1–4` servent au choix de E, puis séries `de5 → ee1 → ee2 → de6 → de7 → ee3 → ee4 → de8 → el1 → dl1` et `fe1 → ee5 → ee6 → fe2 → fe3 → ee7 → fl1`.

| Ouverture immédiate | Essais | Pic médian et plage | `M` → carte complète, médiane | « Charger » → première vue, médiane |
|---|---:|---:|---:|---:|
| Première série · D | 4 | 63,65 ms (36,94–68,00) | 386,21 ms | 513,18 ms |
| Première série · E | 4 | **60,53 ms (50,58–62,94)** | 396,54 ms | 506,88 ms |
| Seconde série · E | 3 | **58,36 ms (28,59–58,51)** | 389,13 ms | 501,89 ms |
| Seconde série · F | 3 | 62,91 ms (60,00–71,54) | 401,31 ms | 501,54 ms |

- **Contrôles.** Dans la première série, `de7` et `ee1` soumettent chacun une page avant la vue large. Hors de ces deux essais, pics médians D/E de 66,16/61,05 ms et délais jusqu’à la carte complète de 388,69/398,22 ms. Dans la seconde série, `ee7` soumet aussi une page et atteint 28,59 ms. Les deux autres E donnent 58,36/58,51 ms. À 19 s, les trois variantes ont soumis 31 pages et la réservation CPU est revenue à zéro. Pics D/E/F de 46,13/50,67/51,24 ms, une mesure chacun. Toutes les réservations restent sous 64 Mio. Les 21 cartes s’affichent. Sur le recadrage de 401 760 pixels, les différences restent dans le cadre central déjà variable entre témoins. 1 496 matérialisations attribuées par nom sur 504 images, zéro entrée perdue ou invalide. DLL et INI installés d’origine restaurés et vérifiés à chaque essai.
- **Décision.** Retenir E pour les prochains essais, écarter F. E réduit le pire pic de 5,06 ms face à D. Le délai médian de carte complète est supérieur de 10,33 ms dans le même lot, du même ordre que le pas des captures et la dispersion. La cible de 55 ms reste ouverte. Parmi les cinq E au-dessus de 55 ms, les images de pic contiennent 7–9 décompressions synchrones. Dans un rejeu additif qui garde les mêmes groupes, étaler une à deux demandes mesurées sur une autre image suffirait à absorber le dépassement. Vérifier ce budget lors d’un essai de cadence d’expansion, avec délai de carte complète et contrôle visuel.

[Données par essai](docs/measurements/ar1000-cpu-refine-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-cpu-refine-20261124-v1/par-image.csv) · [Demandes par texture](docs/measurements/ar1000-cpu-refine-20261124-v1/par-texture.csv). Scripts et captures dans `.tmp/ar1000-cpu-refine-20261124-v1/`.

### P1.2 · Pas de zoom à l’ouverture d’AR1000 — 24 novembre 2026

- **Mécanisme.** EEex interpole le zoom et la position sur 333,33 ms à partir du temps réel. Une présentation lente laisse avancer davantage l’interpolation sur la suivante. Vérifié sur le binaire `EEex.dll` SHA-256 `ADC09B72951A28FED7B56CA1EBA530F54C90505A495432F97401EA3C9B19A4C9`, routine `0x36570`, lecture QPC et mise à jour des compteurs `0x131738/0x131740`. À l’ouverture d’AR1000, le facteur de largeur en pixels monde va de 1,0400 à 5,6863. Les trois calibrations (`ae1`, `be1`, `ce1`) documentent cette vérification. La première condition de sens était inversée, avec zéro pas limité. Les calibrations sont exclues des comparatifs. [Source EEex](https://github.com/Bubb13/InfinityLoader/blob/master/EEex-Core-Shared-Files/source/uncap_fps.cpp#L2837)
- **Pilote.** `MapAreaZoomMaxStepMs` limite l’avance du zoom et de la position ensemble, sur l’ouverture de la carte locale d’AR1000, avec signatures de code et données vérifiées. EEex garde le contrôle du zoom final et des coordonnées. `EnableMapAreaZoomCatchUp` teste la récupération des microsecondes différées sur un pas dont le temps réel est inférieur ou égal aux deux tiers du plafond. `MapAreaZoomMaxStepMs=0` désactive l’essai. [Code et contrôles](engine/InfinityEngine-Enhancer/source-patchee/src/iee/hooks.cpp)
- **Protocole.** AR1000 « Gouvernement », cache Windows conservé, sélection CPU E et liaisons GPU historiques, les deux chemins libdeflate actifs, aucune molette entre « Charger » et `M`. Sonde de phases active, traces de tuiles coupées. Série fixe sur DLL `1F1ED6ECD17E880E96AD1A12D0C0E678033B365F15B78BEB671B80CB56F1D851`, ordre `ae2 → be2 → ce2 → ce3 → be3 → ae3 → ae4 → be4 → ce4`. Série de rattrapage sur DLL `88F67C5B9074F93E73CA15A54D310338C4E3B424548788C6A66A0166480DD4A9`, ordre `ae5 → be5 → de1 → de2 → be6 → ae6 → bl1 → dl1 → al1`. Les suffixes `e` ouvrent dès la première vue et `l` à 19 s.

| Ouverture immédiate | Essais | Pic médian et plage | `M` → carte complète, médiane | Plus grand saut de largeur médian |
|---|---:|---:|---:|---:|
| Série fixe · A, natif | 3 | 61,19 ms (59,58–61,69) | 403,42 ms | 1 232 px monde |
| Série fixe · B, 32 ms | 3 | **53,28 ms (28,96–55,31)** | 430,82 ms | **641 px monde** |
| Série fixe · C, 24 ms | 3 | **47,13 ms (47,07–48,95)** | 506,66 ms | 481 px monde |
| Série rattrapage · A, natif | 2 | 47,84 ms (30,18–65,50) | 395,87 ms | 942 px monde |
| Série rattrapage · B, 32 ms | 2 | 44,58 ms (37,22–51,93) | 412,88 ms | 641 px monde |
| Série rattrapage · D, 32 ms avec récupération | 2 | 47,78 ms (45,53–50,03) | 429,95 ms | 641 px monde |

- **Attribution.** Dans la série fixe, A monte à 13–14 matérialisations par image et B à 8–11. `be3` a une page déjà soumise avant la vue large et son horloge ne dépasse jamais le plafond. Les deux B où le plafond intervient limitent le saut à 641 px, avec des pics de 53,28/55,31 ms et des délais de carte complète de 430,82/439,87 ms. Leur pic médian est de 54,30 ms. C respecte 55 ms dans les trois essais et ajoute 103,24 ms au délai médian. Dans la seconde série, une page est déjà soumise dans `ae5` et `be5`. D diffère environ 47 ms dans chaque essai et récupère 0/11,50 ms. Le bénéfice du rattrapage sur le délai complet reste à démontrer.
- **Contrôles.** À 19 s, pics A/B/D de 46,32/47,53/47,75 ms et carte complète en 377,20/394,36/385,39 ms, une mesure chacun. Les trois ont déjà soumis 31 pages, avec un pic de réservation worker de 65 471 566 octets. Les 21 essais atteignent la vue finale de 8 165 × 4 367 px monde et reviennent au terrain après fermeture. Les différences de pixels sur le recadrage de la carte locale restent dans la zone centrale animée. Les trois essais tardifs ouvrent également la carte du monde avec un recadrage central identique pixel par pixel. Tests natifs en réussite. BG2 fermé et empreintes de l’installation vérifiées après restauration.
- **Décision.** Retenir 32 ms sans rattrapage comme option de fluidité du pilote AR1000. Dans la série fixe, la médiane baisse de 7,91 ms et la carte complète arrive 27,40 ms plus tard. Le pire pic B est de 55,31 ms. Écarter 24 ms pour son impact sur la durée. Garder la cadence native comme défaut et poursuivre la qualification sur PC modeste, notamment à 30 Hz.

[Données par essai](docs/measurements/ar1000-zoom-pacing-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-zoom-pacing-20261124-v1/par-image.csv) · [Détail par texture](docs/measurements/ar1000-zoom-pacing-20261124-v1/par-texture.csv). Scripts, journaux et captures dans `.tmp/ar1000-zoom-pacing-20261124-v1/`.

### P1.2 · Qualification du pas de 32 ms à 30 images/s et avec une autre caméra — 24 novembre 2026

- **Protocole.** « Gouvernement » (AR1000), un processus par passage, cache Windows conservé. DLL `88F67C5B9074F93E73CA15A54D310338C4E3B424548788C6A66A0166480DD4A9`, sélection CPU E, liaisons GPU historiques, libdeflate, rattrapage désactivé. A utilise l’horloge EEex native, B applique `MapAreaZoomMaxStepMs=32`. `m` ouvre à la première vue, `l` à 19 s après « Charger », `p` après déplacement de la caméra. Limiteur EEex à 30 pour `m/l`, à 60 pour `p`. Les intervalles viennent des 24 premières présentations instrumentées, le délai de carte complète des captures. Les essais à 30 images/s simulent cette cadence sur le poste de développement. La qualification iGPU, 8 Go et stockage lent reste ouverte.

| Condition | A/B | Pic des 24 premières présentations, médiane (min–max) | `M` → carte complète, médiane |
|---|---:|---|---|
| 30 images/s · immédiat | 3/3 | 37,84 (36,85–38,44) → **45,26 (42,22–46,35) ms** | 392,01 → **420,58 ms** |
| 30 images/s · à 19 s | 1/1 | 54,08 → 55,07 ms | 383,22 → 447,01 ms |
| 60 images/s · caméra déplacée | 3/3 | 33,96 (32,68–34,50) → 32,82 (28,30–33,08) ms | 377,95 → 371,63 ms |

- **À 30 images/s.** Cadence stabilisée de 30,00 à 30,27 images/s. En ouverture immédiate, B ajoute 7,42 ms au pic médian et 28,57 ms au délai de carte complète. E fournit ses 12 copies prioritaires dans les six ouvertures immédiates. À 19 s, leur durée de conservation de 2 s est dépassée et les deux passages demandent environ 151–152 ms de décompression libdeflate cumulée sur les 24 premières présentations, dont 37 ms sur la présentation de pic. La paire tardive reste un contrôle unique.
- **Blocage GPU à 30 images/s.** Aucune soumission anticipée dans les huit passages, même à 19 s. Le pilote AR1000 calibre l’admission sur 60 images/s. La dernière présentation doit durer au plus `1000/60 + 2 = 18,67 ms`, ce que ne permet pas une cadence stable à environ 33,33 ms. [Initialisation du pilote](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_preload.cpp#L232) · [Condition d’admission](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/map_page_preload_policy.cpp#L50)
- **Autre caméra à 60 images/s.** Glisser au bouton du milieu, puis ouvrir à 381 ms environ après la première vue. Translation mesurée de (−67, +32) px dans les six captures réduites de 384 × 200. La corrélation après filtrage des alias de capture valide également `ap1/bp1`, signalés par le contrôle brut initial. Le pilote avait déjà soumis 11–22 pages, médiane 14 dans chaque groupe. B intervient une fois dans deux essais et zéro fois dans `bp2`. Écarts médians de 1,14 ms sur le pic et 6,32 ms sur le délai complet, dans la dispersion. Le délai avant `M` laisse agir le préchargement. Comparer A et B à l’intérieur de cette série.
- **Contrôles.** Ordre `am1 → bm1 → bm2 → am2 → am3 → bm3 → bl1 → al1 → ap1 → bp1 → bp2 → ap2 → ap3 → bp3`. 14 retours au terrain validés, cartes de zone à la largeur finale de 8 165 px monde. Au plus 697 pixels différents sur 401 760 dans le recadrage de la carte locale, tous dans la zone centrale animée. Recadrage de la carte du monde identique sur les deux ouvertures tardives. 969 demandes attribuées sur 336 présentations. Pic de réservation CPU inférieur à 64 Mio. DLL, INI et `Baldur.lua` d’origine restaurés et vérifiés par SHA-256.
- **Décision.** Garder E et le zoom natif comme référence. Écarter 32 ms à 30 images/s. À 60 images/s, réserver 32 ms au pilote d’ouverture immédiate du cadrage initial, où le bénéfice a été mesuré. Retour au zoom natif par `MapAreaZoomMaxStepMs=0`.
- **Suite.** Isoler un A/B d’admission GPU à 30 images/s avec zoom natif. Adapter le seuil à la cadence stable, conserver une soumission par présentation et les budgets du pilote. Mesurer l’ouverture immédiate et à 19 s, les intervalles pendant le préchargement, l’arrivée au terrain, la mémoire et le rendu. Viser au moins −15 % sur la médiane des pics tardifs, sans allonger l’entrée ou dégrader la cadence du terrain. Repasser le contrôle à 60 images/s. Retour au seuil actuel si les pauses se déplacent vers le terrain. Qualifier ensuite sur iGPU et stockage lent.

[Données par essai](docs/measurements/ar1000-zoom-qualification-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-zoom-qualification-20261124-v1/par-image.csv) · [Détail par texture](docs/measurements/ar1000-zoom-qualification-20261124-v1/par-texture.csv). Scripts, journaux et captures dans `.tmp/ar1000-zoom-qualification-20261124-v1/`.

### P1.2 · Admission du préchargement GPU à 30 images/s sur AR1000 — 24 novembre 2026

- **Pilote.** `EnableAr1000MapPreload30Fps=true` utilise une cible de 30 images/s pour le seul plan AR1000. L’option, désactivée par défaut, suppose le limiteur EEex réglé à 30. Le seuil de présentation précédente passe de 18,67 à 35,33 ms. Limites du pilote gardées à une page prête par présentation, 8 ms de budget souple, 32 slots natifs libres, 128 Mio de PVR soumis et 64 Mio de réservation CPU. Les contrôles natifs d’identité et de cache sont conservés. [Ordonnanceur et télémétrie](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_preload.cpp) · [Seuil d’admission](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/map_page_preload_policy.cpp#L50)
- **Protocole.** « Gouvernement », déplacement nul, cache Windows conservé, un processus par passage, DLL `4F1A9829747FDFBC27D6EDFB3E522E69AE62ED70DE2477437552EE6E65085993`, libdeflate et sélection CPU E, zoom EEex natif. A conserve le seuil historique, B utilise l’option. `m` ouvre à la première vue, `l` à 19 s après « Charger », `s` ouvre à 19 s à 60 images/s avec le seuil historique. Pic sur les 24 premières présentations de l’ouverture. Cadence du terrain mesurée sur les intervalles dont les deux images appartiennent à la vue étroite de la même génération et du même contexte GL. Suite native en réussite depuis `engine/InfinityEngine-Enhancer/source-patchee/`.

| Condition · médianes A → B | Pic à l’ouverture (min–max) | `M` → carte complète | `Charger` → terrain |
|---|---|---|---|
| 30 images/s · première vue · 3/3 | 40,75 (39,93–45,47) → **47,14 (39,03–47,61) ms** | 402,07 → 400,85 ms | 509,60 → 520,18 ms |
| 30 images/s · à 19 s · 3/3 | 61,13 (50,38–71,99) → **56,99 (51,08–58,58) ms** | 401,13 → 410,86 ms | 505,97 → 499,87 ms |

- **Terrain et mémoire.** Dans les trois passages B tardifs, 31 soumissions validées en 1,038–1,039 s à partir du démarrage du plan, contre zéro dans A. 124,00 Mio de PVR décodés soumis plus tôt au cache natif. La VRAM résidente reste à mesurer. La réservation CPU maximale culmine à 62,44 Mio. P95 terrain à 19 s, 33,89 → 34,08 ms, zéro intervalle >55 ms. Le plus long intervalle après une soumission B tardive vaut 34,74 ms. À la première vue, B soumet 0–2 pages avant le passage en vue large. La sonde terrain n’a que deux intervalles par essai immédiat.
- **Attribution.** À 19 s, la médiane des matérialisations pendant l’ouverture passe de 77 à 46. Les images les plus lentes cumulent encore 34,85–41,46 ms de décompression libdeflate dans B. `A100001`, `A100002`, `A100097`, `A100067–70` sont décompressées sur l’image de pic des trois B tardifs. Les 12 entrées prioritaires E ont expiré avant l’ouverture tardive. La baisse du pic médian de 6,8 % reste sous l’objectif de 15 %, avec la carte complète 9,73 ms plus tard. À la première vue, le pic médian augmente de 6,39 ms.
- **Contrôles.** À 60 images/s avec le seuil historique, 31 soumissions en 706–714 ms. Pics de 51,71–52,29 ms et carte complète en 371,65–373,01 ms. Ordre `al1 → bl1 → am1 → bm1 → bl2 → al2 → bm2 → am2 → al3 → bl3 → am3 → bm3 → as1 → as2`. 14 retours au terrain validés, largeur finale de 8 165 px monde. Différences de recadrage de la carte locale limitées à la zone centrale animée. Recadrage de la carte du monde identique sur les huit essais tardifs. 903 demandes attribuées sur 336 présentations. DLL, INI et `Baldur.lua` restaurés et vérifiés par SHA-256.
- **Décision.** Garder le seuil historique comme référence et l’option `EnableAr1000MapPreload30Fps` à `false` par défaut. Réserver B aux essais. Refaire la qualification sur iGPU/8 Go si un candidat reprend cette approche.
- **Suite.** Tester la conservation pendant 20 s de quatre pages prioritaires E déjà sélectionnées (`A100001`, `A100002`, `A100069`, `A100097`), soit 16 Mio environ dans le budget existant de 64 Mio. Les huit autres expirent après 2 s. A/B avec zoom natif et seuil GPU historique à 30 images/s. Abandonner si le pic médian à 19 s baisse de moins de 15 %, si les pages conservées pénalisent l’entrée ou si les intervalles de terrain se dégradent. Revenir aux 2 s sur toutes les entrées pour annuler le changement.

[Données par essai](docs/measurements/ar1000-gpu30-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-gpu30-20261124-v1/par-image.csv) · [Détail par texture](docs/measurements/ar1000-gpu30-20261124-v1/par-texture.csv). Scripts, journaux et captures dans `.tmp/ar1000-gpu30-20261124-v1/`.

### P1.2 · Conservation de quatre textures CPU d’AR1000 — 24 novembre 2026

- **Pilote.** `Ar1000MapPriorityHoldSeconds=0` utilise l’ordre E et le délai de 2 s (A). Les valeurs expérimentales `20` (B) et `2` (C) font préparer en premier `A100001`, `A100002`, `A100069`, `A100097`, si elles figurent comme `PRIORITY` dans l’index privé V3 d’AR1000. B conserve ces quatre pages jusqu’à 20 s ou à leur consommation. Les autres priorités expirent à 2 s. Les échéances suivent la génération. Une sortie de zone invalide toutes les pages préparées. C mesure l’effet de l’ordre seul. L’ordre E peut saturer le budget avec les pages ordinaires avant la préparation de ces quatre textures. [Ordre et expiration](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_prepare.cpp) · [File et budget](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/map_page_prepare_queue.cpp)
- **Protocole.** « Gouvernement » (AR1000), 30 images/s via EEex, un processus par passage, cache Windows conservé, zoom natif, libdeflate et index E `486AEDEBB2569A38F89C0F319199FF83DF4123DE9A443669213560D262EFE311`. Admission GPU historique (seuil de 18,67 ms). Une seule DLL pour A/B/C `A2541A713CFA63AB227D2112AB265B79CABF1977AF3FD83D55FEE85F156EE5F3`. `m` ouvre à la première vue, `l` à 19 s après « Charger », `x` à 23 s pour vérifier l’expiration. Le worker journalise la disponibilité des quatre pages. Le chemin `H` dans les traces par texture atteste leur consommation par le moteur. Suite native en réussite.

| Ouverture et réglage | Essais | Pic médian (min–max) | `M` → carte complète, médiane | `Charger` → terrain, médiane |
|---|---:|---|---|---|
| Immédiate · A, E | 3 | 39,48 (37,59–46,36) ms | 397,83 ms | 495,92 ms |
| Immédiate · B, 20 s | 3 | **47,34 (37,61–56,80) ms** | 391,24 ms | 497,06 ms |
| À 19 s · A, E | 3 | 59,17 (53,71–62,93) ms | 388,24 ms | 515,27 ms |
| À 19 s · C, ordre B et 2 s | 3 | 59,35 (53,25–62,55) ms | 414,09 ms | 534,07 ms |
| À 19 s · B, 20 s | 3 | **49,49 (48,70–56,90) ms** | 417,12 ms | 507,80 ms |

- **À 19 s.** Les trois B utilisent les quatre pages préparées. Les six A/C utilisent zéro copie prioritaire. La décompression libdeflate sur l’image de pic baisse de 42,25 à 31,80 ms (médiane A → B). Le cumul de libdeflate sur les 24 premières images passe de 154,04 à 159,06 ms. Le pic médian B baisse de 16,4 % contre A et de 16,6 % contre C. Le délai jusqu’à la carte complète augmente de 28,88 ms contre A et de 3,03 ms contre C. Le P95 terrain passe de 34,03 à 33,95 ms. Zéro intervalle terrain >55 ms.
- **À la première vue.** Les six essais utilisent les douze copies prioritaires. Le pic médian B augmente de 7,86 ms (+19,9 %) et un B dépasse 55 ms. La médiane d’entrée en zone varie de 1,14 ms. Les deux intervalles terrain par passage renseignent uniquement la transition. L’ordre intervient dès le chargement, avant la séparation des deux durées de conservation.
- **Mémoire.** Le lot de quatre pages représente 16 777 424 octets décodés. Les instantanés précédant l’ouverture tardive réservent 62 915 340 octets dans les trois groupes. B affecte quatre places aux textures prioritaires dans le budget de 64 Mio, avec un pic de réservation de 62,35 Mio. Les autres pages se partagent la capacité restante.
- **Contrôles.** À 23 s, les quatre pages précédemment prêtes dans B ont expiré et aucune n’est copiée. Ordre `al1 → bl1 → cl1 → am1 → bm1 → bl2 → cl2 → al2 → bm2 → am2 → al3 → cl3 → bl3 → am3 → bm3 → bx1`. 16 cartes de zone à 8 165 px monde et 16 retours au terrain validés. Différences du recadrage de carte locale confinées à la zone animée. Recadrage de carte du monde identique sur les dix passages tardifs. 1 231 demandes sur 384 présentations. DLL, INI et `Baldur.lua` restaurés et vérifiés par SHA-256. Qualification 8 Go/iGPU ouverte.
- **Décision.** B atteint la cible tardive de −15 % et pénalise le pic d’ouverture immédiate. Garder B comme pilote optionnel et E comme défaut (`Ar1000MapPriorityHoldSeconds=0`).
- **Suite.** Prototyper une priorité différée après environ 500 ms de terrain stable, seulement si la carte reste fermée. Conserver l’ordre E pendant l’entrée et l’ouverture immédiate, puis recycler au besoin quatre réservations ordinaires de faible impact avant la préparation des quatre pages. Les mesures par texture servent à choisir les réservations. Comparer à l’entrée, près du déclenchement et à 19 s. Retenir si le pic immédiat revient au témoin et si le gain tardif reste d’au moins 15 %, dans 64 Mio et avec le même rendu.

[Données par essai](docs/measurements/ar1000-cpu-hold-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-cpu-hold-20261124-v1/par-image.csv) · [Détail par texture](docs/measurements/ar1000-cpu-hold-20261124-v1/par-texture.csv). Scripts, journaux et captures dans `.tmp/ar1000-cpu-hold-20261124-v1/`.

### P1.2 · Priorité CPU différée sur AR1000 — 24 novembre 2026

- **Pilote.** `EnableAr1000MapDeferredPriority=true` conserve l’ordre E. Une génération AR1000 V3 peut promouvoir `A100001`, `A100002`, `A100069`, `A100097` après 500 ms cumulés d’intervalles consécutifs ≤37 ms en vue étroite avec monde actif. La première sortie de cette vue ferme la fenêtre de préchargement. Une admission worker par présentation stable, quatre remplacements au maximum, budget total 64 Mio. L’éviction concerne les copies préparées de pages ordinaires. L’allocation et les vérifications natives restent prises en charge par le chemin habituel. Les quatre priorités sélectionnées expirent à 20 s si la promotion a démarré, et toutes expirent à 2 s sinon. [Déclenchement et worker](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_prepare.cpp) · [Remplacement et budget](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/map_page_prepare_queue.cpp)
- **Choix des pages remplaçables.** `A100010`, `A100012`, `A100048`, `A100050`, puis `A100011`, `A100047`, `A100049`, `A100013` si nécessaire. Sur les trois E tardifs précédents, les demandes de ces pages se situent dans les images d’offset 1–2, dont les intervalles plafonnent à 33,29 ms. Le worker ne remplace qu’une copie prête et libre d’emprunt, dans la génération active. Tests natifs en réussite, remplacement sous budget et refus d’un emprunt actif ou d’un déclenchement la génération suivante inclus.
- **Protocole.** « Gouvernement » (AR1000), 30 images/s via EEex, libdeflate, zoom natif, index E, cache Windows conservé, un processus par passage. A désactive la promotion et B l’active, même DLL finale `B72D586D115BF7D312C6F9BA75A5B6C8F8B1331C587A3FEB350FA9384E969148`. `m` ouvre à la première vue, `t` 550 ms après la première vue visible, `l` à 19 s après « Charger ». L’admission GPU utilise le seuil historique de 18,67 ms. Les six passages de calibration en `v1` sont conservés à part. La DLL finale exclut les pages marquées `PRIORITY` de la liste de remplacement et arrête la surveillance quand le worker termine la promotion ou atteint son échéance.

| Condition · médianes A → B | Pic à l’ouverture (min–max) | `M` → carte complète |
|---|---|---|
| Première vue · 3/3 | 40,87 (39,34–46,01) → **46,36 (38,75–47,35) ms** | 400,33 → 398,37 ms |
| 550 ms après la première vue · 3/3 | 40,73 (38,74–48,17) → **47,08 (38,73–49,73) ms** | 381,84 → 396,59 ms |
| 19 s après « Charger » · 3/3 | 55,65 (55,55–55,99) → **47,94 (47,25–48,06) ms** | 380,30 → 390,54 ms |

- **À la première vue.** Aucun travail différé avant ou après l’ouverture dans les trois B. Hausse observée du pic médian de 5,49 ms avec dispersion et chevauchement des plages. L’attribution au pilote reste ouverte. `Charger` → terrain 502,09 → 508,21 ms.
- **À 550 ms.** Deux B produisent leurs premiers résultats à `M` +4 et +32 ms, alors que le moteur conserve encore la vue étroite. Le troisième B ne promeut aucune page. Les six passages utilisent les quatre copies prioritaires au cours de l’ouverture, préparées soit au fil des demandes, soit par anticipation. Le pic médian augmente de 6,35 ms (+15,6 %). P95 terrain 41,58 → 41,20 ms sur des fenêtres de 18–19 intervalles.
- **À 19 s.** Quatre pages prêtes et utilisées dans chaque B. Réservation avant `M` de 60 Mio dans les deux groupes. P95 terrain 34,03 → 33,93 ms. Pic médian −13,9 %, sous la cible de −15 %, et carte complète 10,24 ms plus tard. Les trois B restent sous 49 ms. La décompression des copies ordinaires remplacées se retrouve dans les images d’offset 1–2. Les pics restants sont plus tardifs.
- **Contrôles.** Ordre `at1 → bt1 → bl1 → al1 → am1 → bm1 → bt2 → at2 → al2 → bl2 → bm2 → am2 → at3 → bt3 → bl3 → al3 → am3 → bm3`. 18 cartes de zone complètes et retours au terrain validés. Différences du recadrage de carte locale confinées à la zone animée. Recadrage identique de la carte du monde sur les six passages tardifs. 1 383 demandes sur 432 présentations. Pic de réservation CPU 62,36 Mio. Zéro intervalle terrain >55 ms dans B. DLL, INI et `Baldur.lua` restaurés et vérifiés par SHA-256.
- **Décision.** Garder E et le zoom natif comme référence, `EnableAr1000MapDeferredPriority=false`. Le délai de 500 ms dégrade le pic et le délai complet autour du déclenchement dans ce lot. Le gain tardif reste inférieur à la cible.
- **Suite.** Qualifier E sur iGPU/8 Go à 30 images/s avant de modifier à nouveau le délai. Reprendre les trois fenêtres et un cadrage différent. Mesurer les phases de décompression, lecture et envoi GL, ainsi que la mémoire. Choisir la prochaine optimisation selon la phase dominante sur ce poste.

[Données par essai](docs/measurements/ar1000-cpu-deferred-20261124-v2/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-cpu-deferred-20261124-v2/par-image.csv) · [Détail par texture](docs/measurements/ar1000-cpu-deferred-20261124-v2/par-texture.csv). Scripts, journaux et captures dans `.tmp/ar1000-cpu-deferred-20261124-v2/`.

### P1.2 · Rejeu hors jeu des remplacements CPU d’AR1000 — 24 novembre 2026

- **Entrées.** 1 383 demandes sur 432 présentations tirées des 18 passages `cpu-deferred-v2` pour calibrer les coûts. Neuf passages A pour sélectionner les plans, trois par fenêtre. Contrôle séparé sur 16 passages A de trois lots antérieurs à 30 images/s (7 tardifs et 9 immédiats). Même sauvegarde et même poste. Commande `python -B docs/measurements/ar1000-cpu-replay-20261124-v1/rejouer.py` (NumPy). Les empreintes des entrées sont dans `resultats.json`.
- **Modèle.** 15 pages ordinaires supposées prêtes dans l’ordre E (60 Mio observés à 19 s). Énumération de 1 à 4 promotions parmi les 12 priorités et remplacement dans ces 15 pages. Une admission à la fois, réserve du compressé, du décompressé et de 1 Mio de scratch, plafond 64 Mio. Les `L` promues échangent le coût observé d’inflate contre CRC et copie. Les `P/H` évincées paient l’inflate. Coûts alternatifs médian et P90 par page, ou pool des pages E si l’autre chemin manque. Lecture et GL au coût observé. Groupes de demandes figés. Cas défavorable aux ouvertures rapides, toutes les évictions payées avant tout gain, avec pénalités ajoutées même aux images cadencées à 30 images/s. Le rejeu estime les pics de présentation. Le délai jusqu’à la carte complète et le coût de préparation concurrente nécessiteraient un passage en jeu.

| Stress sur les ouvertures rapides | Plans sous 64 Mio | Plans à au moins −15 % tardif, coûts P90 | Réussite sur les quatre lots tardifs |
|---|---:|---:|---:|
| Jusqu’à +2 ms par essai | 36 | 0 | 0 |
| Jusqu’à +4 ms par essai | 12 885 | 12 | 0 |
| Sans seuil rapide | 782 885 | 5 460 | 0 |

- **Résultats.** Meilleur plan sous +2 ms, `A100002` préparée à la place de `A100010`. Pic tardif estimé de 55,65 à 52,79 ms (−5,1 %). Meilleur plan sous +4 ms, −15,2 % sur le lot principal, −14,2 % et −9,6 % dans les deux lots de contrôle à trois passages. Sur les 5 460 plans atteignant la cible principale, meilleur gain minimal de 9,6 % sur les quatre lots tardifs. Cas optimiste séparé, quatre pages parmi 47 identités du chemin synchrone et des priorités, espace gratuit sans éviction. Meilleur gain minimal de 10,1 % au coût médian et 9,9 % au P90.
- **Vérification du modèle.** Pour le pilote déjà essayé, le rejeu P90 estime le pic tardif à 48,54 ms contre 47,94 ms mesurés. À 550 ms, il donne 41,48 ms contre 47,08 ms mesurés. Le regroupement des demandes, l’instant réel de préparation et le coût terrain peuvent changer entre exécutions. Les contrôles historiques reproduisent l’ouverture tardive et immédiate. La fenêtre de 550 ms est couverte par le seul lot principal.
- **Décision.** Garder E. Aucun candidat de quatre promotions au plus ne justifie un nouvel essai. Suite praticable sur le poste actuel, tracer E à 30 images/s sur un autre cadrage, puis répéter avec une marge CPU réduite et comparer lecture, inflate et envoi des textures. La qualification iGPU/8 Go reste ouverte.

[Script de rejeu](docs/measurements/ar1000-cpu-replay-20261124-v1/rejouer.py) · [Résultats et empreintes](docs/measurements/ar1000-cpu-replay-20261124-v1/resultats.json) · [Comparatif par essai](docs/measurements/ar1000-cpu-replay-20261124-v1/par-essai.csv).

### P1.2 · AR1000 avec caméra déplacée et affinité CPU réduite — 24 novembre 2026

- **Protocole.** « Gouvernement », i7-13700KF, RTX 5090, même DLL `B72D586D115BF7D312C6F9BA75A5B6C8F8B1331C587A3FEB350FA9384E969148`, même INI en A/B. E, libdeflate, zoom natif, paramètres de promotion CPU et d’admission GPU historiques, limite EEex à 30 images/s. A laisse les 24 processeurs logiques accessibles. B restreint le seul processus du jeu aux processeurs logiques `0, 2, 4, 6`, un thread par cœur P identifié par les masques de cœurs physiques Windows. Affinité appliquée au menu, contrôlée avant et après `M`. Cache Windows conservé, un processus par passage. Cette comparaison porte sur la disponibilité des cœurs du poste actuel.
- **Cadrage.** Glisser au bouton du milieu de `(655, 320)` à `(471, 408)` dans les coordonnées logiques du jeu. Contrôler le déplacement par corrélation des captures de terrain (384 × 200). `t` ouvre après 550 ms de terrain visible, `l` à 19 s après « Charger ». Les temps de lecture et d’envoi GL sont mesurés côté CPU dans `CResPVR::Demand`, avec le cache disque en régime chaud. Temps d’exécution GPU et accès disque physiques à mesurer séparément.

| Ouverture · médianes A → B | Essais | Pic sur les 24 premières présentations | `M` → carte complète |
|---|---:|---|---|
| Après 550 ms | 3/3 | 42,95 (41,18–50,91) → 42,00 (39,34–48,52) ms | 395,53 → 405,97 ms |
| À 19 s · série complète | 4/3 | 54,98 (50,24–156,53) → **63,59 (55,53–66,65) ms** | 396,01 → 410,02 ms |
| À 19 s · sensibilité à `al1` | 3/3 | 54,65 (50,24–55,31) → **63,59 (55,53–66,65) ms** | 389,51 → 410,02 ms |

- **Phases au pic, hors `al1`.** À 550 ms, inflate 22,33 → 25,56 ms, ouverture/lecture 4,45 → 4,02 ms, appel GL 3,80 → 3,50 ms. À 19 s, inflate **37,47 → 42,54 ms**, ouverture/lecture 4,36 → 4,45 ms, appel GL 3,44 → 4,47 ms. À texture identique, différence médiane d’inflate B−A de −0,203 ms à 550 ms (33 textures) et +0,151 ms à 19 s (46 textures), au moins deux observations par masque. Le nombre maximal de matérialisations par image monte de 11 à 12 en médiane tardive, jusqu’à 16 dans `bl3`.
- **Travail préparé.** À 550 ms, 41 copies préparées médianes dans les deux groupes, 11–12 prioritaires. À 19 s hors `al1`, 29 → 27 copies préparées médianes sur les 24 images, 60 Mio réservés juste avant `M` et zéro copie prioritaire dans les deux groupes (échéance de 2 s). Les données montrent une légère baisse des copies consommées tardivement avec quatre cœurs. Le P95 terrain à 550 ms passe de 35,44 à 43,99 ms sur 18–19 intervalles. À 19 s hors `al1`, 34,03 → 34,89 ms. Zéro intervalle terrain >55 ms. Pic de réservation CPU 62,30 Mio.
- **Passage atypique `al1`, affinité complète.** Limiteur configuré à 30, terrain à 33,52 ms de moyenne. Cadence de 23 images/s dans les dernières images stabilisées de la fenêtre d’ouverture. Pic de 156,53 ms, dont `CResPVR::Demand` 127,29 ms, inflate 98,76 ms, ouverture/lecture 12,24 ms et appel GL 10,98 ms. 27 matérialisations sur cette image, 29,24 ms hors `Demand`. Saut de largeur de 2 718 px monde. Cause initiale du décrochage non isolée. Témoin supplémentaire `al4` pour la sensibilité, avec pic 55,31 ms et carte complète 402,51 ms.
- **Contrôles.** Ordre `at1 → bt1 → bl1 → al1 → bt2 → at2 → al2 → bl2 → at3 → bt3 → bl3 → al3 → al4`. Déplacement mesuré de (−67, +32) px, 13 cartes de zone complètes et retours au cadrage déplacé, différences confinées à la zone animée, recadrage de carte du monde identique sur les sept passages tardifs. 982 matérialisations attribuées sur 312 présentations. DLL, INI et `Baldur.lua` restaurés et vérifiés par SHA-256. L’affinité B prend fin avec le processus du jeu.
- **Décision et suite.** Garder E et l’affinité normale. Tester hors jeu des encodages DEFLATE compatibles sur les PVRZ les plus coûteuses. Mesurer taille et temps d’inflate, comparer les PVR décodées par SHA-256, retenir une variante seulement si le gain sur les groupes de pic compense le volume lu. La qualification iGPU/8 Go reste ouverte.

[Données par essai](docs/measurements/ar1000-cpu-affinity-20261124-v1/comparaison-en-jeu.csv) · [Phases par image](docs/measurements/ar1000-cpu-affinity-20261124-v1/par-image.csv) · [Détail par texture](docs/measurements/ar1000-cpu-affinity-20261124-v1/par-texture.csv) · [Contrôles et sensibilité](docs/measurements/ar1000-cpu-affinity-20261124-v1/resume.json). Scripts, journaux et captures dans `.tmp/ar1000-cpu-affinity-20261124-v1/`.

## P1.3 · Chargement progressif des décors animés — 23 novembre 2026

- **Pilote.** `EnableProgressiveAreaAnimation=true` active la stratégie pour AR0700 avec une archive indexée, dans la limite de 128 images et 32 Mio RGBA. Charger le premier emplacement de chaque cycle natif et temporisé, puis déclencher le worker à la première liaison HD réussie. Ordre du worker par premier rang dans les cycles. Si le dessin devance la préparation, le renderer lit exactement l’image demandée. Lecteurs séparés, même expansion et mêmes CRC. Le rendu conserve les phases, positions, et uploads GL existants. Publication CPU bornée à la génération active. [Chargement et rendu](engine/InfinityEngine-Enhancer/source-patchee/src/iee/area_animation_x4_registry.cpp) · [Index et CRC](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/area_animation_archive.h)
- **Contrôles hors jeu.** MSVC 2019 x64 Release, `iee_tests` passe (contrat de génération inclus). Les 85 images installées d’AR0700, soit 25 977 600 octets, sont identiques à la référence x2 de la recette en lecture séquentielle et en lecture indexée dans l’ordre inverse. Les six images initiales totalisent 1 854 016 octets RGBA. [Recette de référence](pipeline/recipes/area-animation-x2-20261122-v1/build.py) · [Catalogue AR0700](.tmp/ar0700-decor-20261123-v1/catalogue.txt)
- **Banc en jeu.** A et B utilisent la même DLL SHA-256 `747644E86159124CFF40FAB6887C76E8AE25745EC2C6DEDF76AE92887DA36872`, préfiltre et libdeflate actifs. Seule l’option P1.3 varie. Quatre nouveaux processus `a4 → b1 → b2 → a5`, cache Windows conservé, même sauvegarde `000000040-test2` et caméra fixe. « Promenade » écartée, fontaine hors champ. Premier affichage mesuré depuis le relâchement sur « Charger », par QPC renderer et captures écran. Statistiques de cadence sur les trois secondes après la première présentation HD.

| Mesure, médiane de deux essais par variante | A · Complet | B · Progressif | Delta |
|---|---:|---:|---:|
| Préparation synchrone du pack | 19,92 ms | 1,70 ms | **−18,22 ms (−91 %)** |
| `LoadArea` moteur | 33,44 ms | 32,71 ms | −0,73 ms |
| `LoadArea` détour complet | 53,68 ms | 34,69 ms | **−18,99 ms (−35 %)** |
| Relâchement → première présentation HD | 341,66 ms | 243,97 ms | −97,70 ms observés |
| Relâchement → première vue capturée | 346,25 ms | 253,58 ms | −92,68 ms observés |
| Cadence après la première présentation HD · p95 / max | 16,90 / 22,90 ms | 17,15 / 22,65 ms | +0,25 / −0,25 ms |
| Images / RGBA en fin de préparation synchrone | 85 / 24,77 Mio | 6 / 1,77 Mio | −79 / −23,01 Mio |

- **Attribution.** Préparation A 20,41/19,42 ms, B 1,76/1,63 ms. Première vue A 419/274 ms, B 251/256 ms. L’écart entre les deux A limite l’attribution des gains visuels. 0 intervalle de plus de 25 ms sur les trois secondes dans les quatre essais. Dans chaque B, une image exacte de rattrapage (0,27–0,29 ms), puis 78 images chargées par le worker (15,56–15,76 ms, zéro échec). La résidence CPU converge à 24,77 Mio. Le worker a un tampon transitoire d’une image au maximum.
- **Rendu.** `AM0700A` liée en HD dans la première présentation et sur une image différente dès la suivante dans les quatre essais, sans échec d’upload. La première vue montre l’eau dans les deux B. Les 14 états capturés sur le recadrage de la fontaine correspondent pixel par pixel entre les quatre essais. Les cinq autres ressources sont couvertes par la comparaison RGBA hors jeu. Leurs occurrences sont hors du contrôle visuel de cette entrée.
- **Décision et retour arrière.** Pilote désactivé par défaut. `EnableProgressiveAreaAnimation=false` rétablit le chargement complet. DLL et INI installés d’origine restaurés et vérifiés après chaque essai. Avant extension, mesurer à froid, sur iGPU/8 Go/HDD et lors d’allers-retours rapides. Écarter le mode si une animation visible manque à la première présentation, si les pics augmentent ou si l’ancien pack publie après permutation.

[Mesures par essai](docs/measurements/ar0700-decor-20261123-v1/comparaison.csv). Scripts locaux dans `.tmp/ar0700-decor-20261123-v1/`, traces et captures dans `E:/BG2HD-tests/ar0700-decor-20261123-v1/captures`.

## P1.4 · Métadonnées et poses des acteurs — référence du 23 novembre 2026

- **Parcours.** Sauvegarde `000000097-acteur`, AR0700, six membres. Sélection de Gaurox, deux armes rapides, marche ouest → nord-est → sud, puis `C:CreateCreature("OGRE01")` et observation du combat. Deux processus neufs (`ref1`, `ref2`), environ 4 060 présentations par essai, cache Windows conservé, catalogue x2 v2 avec 331 animations. Préfiltre et libdeflate actifs. DLL de mesure SHA-256 `0877A4B95399C3C173B6A1F0774BBF2D3490E0491F3D802A9286EE93A263B834`. [Coordonnées et délais](docs/measurements/p14-actors-20261123-v1/parcours.json)
- **Sonde.** `EnableCreaturePosePerformance=true` relève les attentes du travailleur de catalogue, les prises de verrou instrumentées, les lectures de plans, SHA-256, décompressions, défauts de cache et liaisons HD. Intervalles post-présentation QPC, fenêtres d’environ 2 s. Les phases de plan sont incluses dans le coût du défaut de cache. Les fenêtres d’action ci-dessous durent 1,5 s après l’entrée. [Source](engine/InfinityEngine-Enhancer/source-patchee/src/iee/creature_sprite_x2.cpp)

| Mesure | ref1 | ref2 |
|---|---:|---:|
| Entrée de zone · plus long intervalle | 288,01 ms | 312,21 ms |
| Attentes du catalogue dans la première fenêtre | 206,75 ms / 19 | 207,46 ms / 18 |
| Attentes du catalogue sur le parcours · cumul / maximum | 628,23 / 24,08 ms | 617,72 / 28,23 ms |
| Défauts de cache pixels sur le parcours · cumul / maximum | 55,92 / 0,42 ms | 61,17 / 0,46 ms |
| Lectures de plans / SHA-256 / décompression · cumuls | 11,37 / 7,71 / 17,11 ms | 11,75 / 8,55 / 19,31 ms |
| Premier changement d’arme / second · plus long intervalle | 18,17 / 18,37 ms | 19,68 / 18,28 ms |
| Premier changement de direction · plus long intervalle | 23,85 ms | 24,58 ms |
| Apparition de l’ogre · plus long intervalle | 52,11 ms | 49,93 ms |
| Entrée CLUA → première liaison HD de l’ogre (`MOGRG1`) | 72,11 ms | 53,31 ms |
| P99 de présentation du parcours | 18,31 ms | 18,21 ms |

- **Attribution.** Le catalogue domine les pauses mesurées côté sprites. L’attente unitaire maximale correspond à un intervalle de présentation de 36,03/35,40 ms. La pause d’entrée inclut également le moteur et le terrain. Le coût des verrous mesurés hors attente explicite du catalogue reste inférieur à 0,1 ms par acquisition sur ce poste. Les E/S de plans correspondent à des appels de lecture et incluent les effets du cache Windows. Le cumul peut changer sur HDD. Les captures confirment les deux sélections d’arme, les déplacements et l’ogre visible. Les marqueurs HD proviennent des liaisons renderer.
- **Décision.** Premier candidat à mesurer en A/B sur la même sauvegarde. Mettre en file les métadonnées exactes du corps et des couches équipées quand ces cellules deviennent connues avant leur premier dessin, via le travailleur existant. Borner la file et donner la priorité à la demande du dessinateur. Conserver l’authentification, les générations et la composition atomique. Mesurer aussi le lancement → menu pour détecter un déplacement de la pause. Sortir les pixels du verrou uniquement si un second essai reproduit un coût significatif sur stockage lent.
- **État.** Sondes désactivées par défaut. Tests `iee_tests` Release x64 passés. DLL et INI d’origine restaurés entre les essais. Empreintes du `BALDUR.gam` et du `BALDUR.SAV` de la sauvegarde identiques avant/après.

[Référence par essai](docs/measurements/p14-actors-20261123-v1/reference.csv). Scripts locaux dans `.tmp/p14-actors-20261123-v1/`. Traces, captures et marqueurs QPC dans `E:/BG2HD-tests/p14-actors-20261123-v1/captures`.

### Pilote de préchargement P1.4

- **Déclencheur.** `CreaturePoseMetadataPlan` est vide par défaut. Le pilote accepte un plan AR0700 lié à l’empreinte du répertoire du catalogue V2. Une mise en file avant le premier `LoadArea` d’AR0700, sur le build BG2EE 2.7.3 validé. Maximum 20 fragments, 32 Mio de fichiers et un seul fragment en cours par le travailleur existant. Les demandes de dessin passent devant les anticipations en attente. Un appel vers une autre zone annule les anticipations encore en file. Le plafond de résidence de 128 Mio et les contrôles d’identité, de génération et de composition du catalogue restent en vigueur. [Plan acteur](docs/measurements/p14-actor-prefetch-20261123-v1/acteur.plan)
- **Données.** Ressources du corps et de l’équipement listées dans les traces avant la première présentation. Phase initiale variable entre les deux références. Au-delà de la liste, la demande du renderer reprend le chemin normal. L’ogre ajouté en jeu sert de témoin sans entrée dans le plan.
- **Banc.** Quatre nouveaux processus `a1 → b3 → b2 → a2`, même DLL SHA-256 `8E5E8D1E87D916B3C0D7C1D833CBD3AF0454DB54A372A9B8E58C9914BB434150`, cache Windows conservé, même sauvegarde et même parcours. En B, seul le chemin `CreaturePoseMetadataPlan` est renseigné. `b1` est écarté après perte du focus. Le premier intervalle HD est mesuré depuis l’appui sur « Charger » jusqu’à la première présentation qui suit une liaison HD du groupe.

| Mesure, médiane de deux essais par variante | A · À la demande | B · Préchargé | Delta |
|---|---:|---:|---:|
| Entrée · cumul des attentes catalogue, première fenêtre de ~2 s | 214,08 ms | 53,73 ms | **−160,34 ms (−75 %)** |
| Entrée · pire intervalle de présentation | 309,11 ms | 145,19 ms | **−163,92 ms (−53 %)** |
| « Charger » → première présentation HD | 520,69 ms | 363,21 ms | **−157,48 ms (−30 %)** |
| `LoadArea` moteur / détour complet | 27,36 / 47,08 ms | 27,37 / 47,09 ms | +0,02 / +0,01 ms |
| Catalogue · attente cumulée sur le parcours | 533,36 ms | 355,42 ms | −177,94 ms |
| Changements d’arme 1 / 2 · pire intervalle par geste | 18,32 / 17,59 ms | 18,60 / 18,06 ms | +0,28 / +0,47 ms |
| Premier changement de direction · pire intervalle | 22,87 ms | 23,37 ms | +0,51 ms |
| Apparition de l’ogre · pire intervalle | 30,98 ms | 29,30 ms | −1,68 ms |
| Entrée CLUA → première liaison HD de l’ogre | 42,44 ms | 48,97 ms | +6,53 ms |
| P99 de présentation du parcours | 18,27 ms | 17,83 ms | −0,44 ms |
| Lancement → menu principal reconnu | 12,79 s | 13,01 s | +0,22 s |

- **Attribution.** Dans l’ordre A/A puis B/B, attentes initiales 217,91/210,25 ms et 59,37/48,09 ms. Pires intervalles à l’entrée 314,18/304,05 ms et 150,30/140,09 ms. Toutes les valeurs B d’entrée sont inférieures aux valeurs A. Un des deux B met 0,45 s de plus à atteindre le menu, l’autre correspond aux A. Reconnaissance du menu par sondage toutes les ~0,3 s. Les écarts sur les gestes et l’ogre restent du même ordre que la dispersion.
- **Résidence et rendu.** Vingt fragments préchargés dans chaque B (19,94 Mio de fichiers et 14,04 Mio de métadonnées comptabilisées). Douze résolutions de fragments préparés sans attente durant la première fenêtre, quinze sur tout le parcours. Les vingt ressources font l’objet d’une liaison HD pendant chaque B. La première présentation HD contient 17–18 premières liaisons dans les deux variantes. Captures vérifiées pour le groupe, les armes et l’ogre. Même travailleur d’authentification, même résolution des frames et même composition GPU. Les phases d’animation peuvent varier entre passages.
- **Décision et retour arrière.** Pilote conservé en option pour cette sauvegarde. Vider `CreaturePoseMetadataPlan` revient au chargement à la demande. Avant généralisation, vérifier à froid sur HDD/8 Go et les transitions rapides, puis remplacer le plan de la scène par des indices issus du jeu. Revenir au chargement à la demande si une première pose manque ou si le gain d’attente est absorbé par la contention ou la pression mémoire. Tests natifs passés, dont le refus d’une empreinte différente et la préparation de métadonnées sans matérialisation des pixels. DLL, INI et fichiers de la sauvegarde vérifiés après les essais.

[Comparaison par essai](docs/measurements/p14-actor-prefetch-20261123-v1/comparaison.csv). Scripts locaux dans `.tmp/p14-actor-prefetch-20261123-v1/`. Traces et captures dans `E:/BG2HD-tests/p14-actor-prefetch-20261123-v1/captures`.
