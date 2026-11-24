# Suivi des optimisations — Baldur’s Gate 2 HD

[Plan et critères de qualification](PLAN_OPTIMISATION_HD.md)

| Lot | État au 24 novembre 2026 | Dernière décision |
|---|---|---|
| P0.0 · Référence AR1000 | Mesurée sur le poste de développement | Garder « Gouvernement » et le trajet zoom → carte de zone → carte du monde pour les comparaisons. |
| P0.1 · Référence eau Route 2 | À qualifier en jeu | Pages historiques identifiées et vérifiées. Validation visuelle selon le plan. |
| P0.2 · Préfiltre d’empreinte UI | Implémenté, validé localement sur AR1000 | Conserver le changement source. Premier affichage complet de la carte de zone **−25 %**. Qualification sur PC modeste ouverte. |
| P0.3–P0.5 · Démarrage | À réaliser | Comparaisons indépendantes des atlas, hooks et têtes d’effets. |
| P1.1 · Décompression PVRZ | Implémentée, validée localement sur AR1000 | Conserver en option. Premier affichage complet de la carte de zone **−42 %** par rapport au préfiltre seul. Qualification sur PC modeste ouverte. |
| P1.2 · Chargement des pages entre images | Pilote historique retenu. Nouvel ordre testé en jeu sur AR1000 | 0–1 page préchargée à l’ouverture immédiate. Nouvel ordre plus rapide à afficher, pics immédiats persistants et un écran noir tardif. Worker libdeflate gardé en option. |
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
