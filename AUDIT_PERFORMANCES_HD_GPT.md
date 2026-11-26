# BG2 HD Visual Project — audit indépendant des performances

**23 novembre 2026 · Candidat 0.1.0-alpha.16 · BG2EE Steam 2.7.3.0, Windows x64, OpenGL**

## Diagnostic et ordre d’intervention

| Priorité | Constat décisif | Première intervention à évaluer |
|---|---|---|
| P0 · Référence visuelle | Le renderer local valide **0 des 188 entrées d’eau Route 2**. Les 188 pages d’overlay livrées diffèrent des empreintes attendues. Un parcours aquatique dans cet état mesure le chemin de repli. | Rétablir un couple registre/pages visuellement qualifié et mesurer les deux chemins séparément. |
| P0 · Première vue | Sur AR1000, une image de **54,78 ms** contient **51,26 ms** de matérialisation de trois pages. Les sept images suivantes durent 16,40 à 17,05 ms. | Éliminer le hachage UI des pages incompatibles, puis préparer en priorité les pages visibles à l’entrée. |
| P0 · Démarrage et RAM | Sur neuf lancements locaux, la barrière du renderer dure **4,381 s en médiane**, jusqu’à **15,928 s**. Sur le dernier, il prépare **2 052 Mio** d’atlas UI avant de rendre la main, dont seulement **160 Mio** apparaissent avant la première zone. | Limiter les lectures anticipées aux premiers écrans, déplacer la préparation des effets et grouper les activations compatibles des hooks natifs. |
| P1 · Entrée de zone | La préparation du décor animé ajoute **231,26 ms sur AR0700** dans une transition observée. L’archive indexée reconstruit toutes les images de la zone dans le chemin de chargement. | Préparer les images initiales avant l’affichage, puis les suivantes selon leur échéance. |
| P1 · Combats et machines modestes | Le dessin d’une créature peut attendre les métadonnées jusqu’à **5 s**. Le cache d’effets a déjà rempli **256 Mio** de premières images avant le premier effet dans une trace. | Donner la priorité aux acteurs et effets imminents. Mesurer les attentes, le renouvellement des textures et la pression mémoire. |

Les deux symptômes signalés correspondent à plusieurs coûts distincts. Le meilleur premier essai sur les cartes est un changement local et réversible du filtre des atlas UI. Il se mesure sur les mêmes pages, sans changer un seul bloc de texture. La campagne sur iGPU, 8 Go de RAM et HDD reste à réaliser avant de conclure sur la fluidité de ces configurations.

## Périmètre et valeur des preuves

- **Mesure en jeu** désigne une observation extraite directement du journal brut de l’installation de développement. **Mesure de banc** désigne une opération rejouée sur les octets livrés. **Établi par le code** désigne un chemin ou une limite vérifiable. Les gains projetés sont des hypothèses, sauf lorsque l’unité est explicitement un nombre d’octets ou d’opérations évitables.
- Révision examinée `0eeecc5fdc090bb788221dbfe512ba7d7a4ecfa8`. Le SHA-256 de la DLL livrée et de la DLL installée est `C3934AD10D8FCA5AE41A338864A834EF392603F0A1587426AE3B9334C5886304`. Le binaire du jeu correspond à l’empreinte du contrat. Les quatre empreintes de sources enregistrées pour effets, sous-couche native, sprites et animations de zone concordent. [Contrat runtime](releases/BG2-HD-Upscale/manifests/runtime-compatibility.json) · [Empreintes de construction](releases/BG2-HD-Upscale/manifests/optimization-release.json)
- Chemin suivi depuis le lanceur Steam, EEex et `InitBindings` jusqu’à `LoadArea`, `CResPVR::Demand`, la composition, les appels OpenGL et la présentation. Sont inclus les données installables, les composants optionnels, l’INI géré, les graphiques d’interface, cartes, eau, décors, créatures, équipements, effets, projectiles, icônes et vidéos. Les recettes d’upscale, l’expansion de l’installateur et les copies WeiDU s’exécutent hors jeu. Le moteur commercial, le pilote et le décodeur du jeu sont observables à leurs interfaces. [Installation WeiDU](releases/BG2-HD-Upscale/bg2hd/bg2hd.tp2) · [Entrée du renderer](engine/InfinityEngine-Enhancer/source-patchee/src/iee/dll_main.cpp)
- Journal primaire `config://bg2ee_game_root/InfinityEngine-Enhancer.log`, SHA-256 `599A3FAE0473603F973EB9AEEAE6BE39DD75CFB387C9D35FC9A9EEABF9F3D4B4C`. Les heures ci-dessous sont celles du journal du 23 novembre. Hôte de mesure du banc local, i7-13700KF, adaptateur RTX 5090 référencé par Windows, 63,76 Gio de RAM physique visible. L’INI local active notamment `PerformanceLogs`, les diagnostics de pages, les sondes d’occlusion et de paperdolls, les dumps shaders et le prototype AR0900. La distribution gère `PerformanceLogs=false`, active le bridge d’occlusion et a des valeurs par défaut distinctes pour les sondes. Les mesures locales comprennent leur surcharge. La présence d’une DLL identique ne rend pas les installations équivalentes.
- L’analyse et les calculs proviennent des sources, des binaires, des ressources et des traces du moteur. Le rapport du premier auditeur et ses recommandations n’ont pas été consultés. Aucun lancement contrôlé avant/après, chronométrage complet depuis le clic Steam ou test matériel sur iGPU/HDD n’est disponible dans ces mesures. Aucun code ni fichier installé n’a été modifié pour les obtenir.

## Ressources effectivement en jeu

Le manifeste contient 24 906 entrées. En appliquant `install_order` et en conservant la dernière destination sans distinction de casse, l’installation complète représente **24 902 chemins et 20 738 474 639 octets (19,31 Gio)**, hors moteur, sauvegardes WeiDU et emballage. La source des 24 902 destinations existe et sa taille correspond au manifeste. Les contrôles de contenu approfondis portent sur les formats et empreintes précisés par domaine. Parmi ces chemins, 9 584 vont dans `override` et 15 281 dans `iee-assets`. Une installation partielle a un autre ensemble actif. [Manifeste de contenu](releases/BG2-HD-Upscale/manifests/content.json) · [Composants](releases/BG2-HD-Upscale/manifests/components.json)

| Domaine | Destinations | Mio installés | Unité de travail du renderer |
|---|---:|---:|---|
| Cartes et overlays | 8 566 + 26 | 7 039,38 + 3,99 | Page PVRZ, table TIS, géométrie WED et variante jour/pluie |
| Créatures et paperdolls | 14 331 + 81 | 4 294,27 + 2,02 | Catalogue, registre par composant, frame indexée et palette native |
| Effets, sorts et porteurs | 791 | 3 641,42 | Frame logique, stockage physique partagé, reconstruction RGBA et upload |
| UI et HUD | 362 | 2 115,77 | 155 atlas DXT5 finaux totalisant **2 096 Mio**, ressources natives et index |
| Décors animés | 703 | 1 270,59 | 234 index de zone et une archive commune de 1 255,07 Mio |
| Cinématiques | 40 | 912,13 | 37 films, plus fichiers associés et variantes localisées |
| Icônes | 2 | 498,18 | Registre de descriptions indexé et registre des objets au sol |

**Cartes.** Les en-têtes des **7 928 PVRZ** de type carte/overlay ont été ouverts aux chemins sources du manifeste. Tous présentent un conteneur PVR v3 et un niveau. On compte 5 405 DXT1/BC1 et 2 523 DXT5/BC3. Dimensions par page carrée, 7 525 en 2 048, 93 en 2 112 et 310 en 4 096. Après inflation de l’enveloppe, les blocs représentent 24 645,61 Mio pour ces destinations prises ensemble. Le moteur peut envoyer ces blocs directement à OpenGL. Un atlas BC3 de 4 096² pèse 16 Mio de blocs. Une conversion en RGBA8 porterait cette page à 64 Mio. Les 73 PVRZ d’interface sont comptés dans l’UI.

| Groupe du manifeste | Pages carte/overlay | Enveloppes sur disque, Mio | Blocs des pages du groupe, Mio |
|---|---:|---:|---:|
| AR0021 | 2 | 1,59 | 4 |
| AR0602 | 45 | 29,36 | 90 |
| AR1000 | 103 | 124,14 | 436 |
| AR0900 | 28 | 135,44 | 448 |
| AR0500 | 109 | 113,48 | 460 |

Ces sommes décrivent les fichiers attribués au groupe par le manifeste. La consommation au même instant dépend du viewport, du zoom, de la météo, des pages partagées entre composants, des évictions et du pilote. Le nombre de pages seul sous-estime notamment le travail d’AR0900.

## Démarrage — travail effectué avant le premier écran

`InitBindings` lance un thread puis attend sa fin. `InitThread` lit la configuration, identifie le moteur, réserve les trampolines, prépare les ressources CPU activées, installe les hooks puis celui de présentation. La barrière garantit que la première page UI HD rencontre le bon hook. Le thread ne permet donc pas au démarrage du jeu de progresser en parallèle sur cette phase. [Cycle de vie, préparation et attente](engine/InfinityEngine-Enhancer/source-patchee/src/iee/dll_main.cpp)

| Début du renderer | Initialisation → barrière | Premier → dernier atlas préparé | Catalogue créatures prêt → barrière |
|---|---:|---:|---:|
| 00:48:56.489 | **15,928 s** | **5,059 s** | 3,785 s |
| 00:55:41.268 | 4,003 s | 1,308 s | 2,323 s |
| 01:12:51.741 | 5,280 s | 1,813 s | 2,931 s |
| 01:22:43.343 | 4,237 s | 1,360 s | 2,480 s |
| 01:33:26.730 | 7,371 s | 2,762 s | 3,307 s |
| 01:45:05.722 | 4,532 s | 1,418 s | 2,723 s |
| 01:54:36.527 | 4,303 s | 1,293 s | 2,630 s |
| 01:57:55.883 | 4,381 s | 1,380 s | 2,622 s |
| 02:00:11.679 | 4,286 s | 1,292 s | 2,631 s |

Médiane de la barrière **4,381 s**. Neuf séquences complètes obtenues en joignant le journal courant à sa rotation `InfinityEngine-Enhancer.1.log` (SHA-256 `70092295B69696D3495E3F6B494BCA120DF5788B29F2D2E14CBE0513D6B702AC`). Les neuf préparent 150 atlas. L’état du cache OS au départ est inconnu. Les deux sous-intervalles sont délimités par des messages. Le premier exclut la lecture du premier atlas. Le second inclut l’installation et les sondes activées. Ces données ne chronomètrent ni Steam et EEex avant l’entrée DLL, ni compilation du pilote, ouverture du menu et traitement des entrées après la barrière. Dans le dernier lancement, OpenGL est annoncé à 02:00:16.216 et le premier remplacement UI à 02:00:17.523, après la barrière à 02:00:15.965.

**UI.** `biglogo::prepare` alloue et remplit un vecteur par atlas demandé sous mutex. Les octets restent disponibles jusqu’à la libération du pack. Dans le dernier run, 150 lectures réussies, 121 × 16 Mio et 29 × 4 Mio. Le journal de premier remplacement identifie 13 atlas avant le premier WED, 21 sur toute la session. **1 892 Mio de lectures et d’allocations CPU initiales** correspondent à des atlas sans utilisation observée avant le WED. Ce volume est un potentiel de report propre à ce parcours. Le RSS et la VRAM ont d’autres composantes. [Préparation, conservation et remplacement des atlas](engine/InfinityEngine-Enhancer/source-patchee/src/iee/biglogo_ui_upscale.cpp)

**Intervention.** Charger l’index et le jeu minimal d’atlas du splash/sélecteur/HUD initial, conditionné par les composants installés. Anticiper les autres écrans à leur transition sur un worker, ou mapper les fichiers en lecture seule avec prélecture des plages nécessaires. Borner les octets résidents, garantir la durée de vie du tampon jusqu’au retour de l’upload et la disponibilité du premier dessin HD. Le simple transfert d’une lecture de 16 Mio au premier dessin du menu déplacerait la saccade. À 100 Mio/s effectifs, lire 2 052 Mio prendrait **20,52 s** si toutes les données venaient du stockage à ce débit. C’est un modèle de volume pour HDD, sans mesure de débit de cette machine.

**Hooks et journalisation.** Les appels `.enable()` individuels se répètent pour les familles de créatures, effets, terrain et frame. Le dernier lancement montre des intervalles voisins de 58–59 ms entre plusieurs installations de familles. Le code dispose déjà de `queue_enable` et `MH_ApplyQueued` pour les sondes GL. Préparer tous les trampolines d’un groupe avant son activation et appliquer le groupe en une fois. Publier l’état seulement après succès et annuler le groupe entier en cas d’échec. Conserver l’ordre EEex, l’installation anticipée du hook UI et la fermeture concurrente. La fenêtre de 2,62–2,72 s borne le potentiel dans ces traces. Seul un A/B isolera le gain natif. Le logger synchrone fait un flush par INFO, même avec `VerboseLogs=false`. Agréger les succès par phase, conserver erreurs et marqueurs de démarrage, mesurer les écritures sur HDD. [Hooks natifs](engine/InfinityEngine-Enhancer/source-patchee/src/iee/hooks.cpp) · [Activation groupée déjà employée](engine/InfinityEngine-Enhancer/source-patchee/src/iee/shader_probe.cpp) · [Logger](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/logger.cpp)

## Carte froide — attribution jusqu’à l’image

**1. Transition de zone.** Le hook appelle le chargement natif, reconstruit le WED et prépare le pack animé de la zone sur le chemin de retour. Le ZIP utilise un index de plages. Pour chaque frame de la zone, le lecteur lit le masque et les pixels utiles, vérifie leurs CRC et reconstruit une surface RGBA complète. Les images de l’ancien pack peuvent coexister avec celles du nouveau jusqu’à la permutation. Les textures sortantes sont retirées sur le thread GL. [Hook LoadArea](engine/InfinityEngine-Enhancer/source-patchee/src/iee/hooks.cpp) · [Lecteur de plages](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/area_animation_archive.h) · [Chargement et cache du décor](engine/InfinityEngine-Enhancer/source-patchee/src/iee/area_animation_x4_registry.cpp)

| Zone et échantillon | Chargement natif | Préparation du décor | Durée totale du hook, phases incluses |
|---|---:|---:|---:|
| AR0700, 01:33:43.693 | 107,05 ms | 231,26 ms, dont 213,75 ms de lecture/reconstruction des frames | 338,89 ms |
| AR0602, trois lancements | 33,96 à 46,81 ms | 23,68 à 32,22 ms pour 392 frames | 57,90 à 79,33 ms |
| AR1000, 02:00:21.736 | 37,44 ms | 37,53 ms pour 10 frames, dont 26,36 ms dans la lecture du registre | 75,80 ms |

Les 234 index binaires de release décrivent **19 390 frames**. Somme par zone de `largeur_physique × hauteur_physique × 4` et médiane par zone de **2,32 Mio**. Maximum **110,34 Mio pour AR3017** (602 frames), puis OH8100 107,46 Mio et AR0516 90,99 Mio. Le plafond de sécurité du parseur est 512 Mio par pack. Une politique uniforme de lecture intégrale pénalise surtout la queue de distribution. Préparer sous l’écran de transition les premiers slots de chaque occurrence visible, ordonnancer le reste à partir des cycles natifs et du sens de lecture, regrouper les plages proches. Annuler à la génération suivante et conserver une version compatible des pixels jusqu’à la fin des dessins en attente. Un second passage dans la même zone prête bénéficie déjà d’un court-circuit pour le pack. Le hook réinitialise néanmoins d’autres états avant de classer l’appel. AR1000 affiche six lectures WED et cinq appels finalement classés sans changement significatif. Distinguer un même WED réellement réutilisable d’un rechargement ou d’une variante avant de mutualiser ces travaux.

**2. Première matérialisation d’une page.** Le chemin natif sélectionne la ressource, traite son enveloppe PVRZ et crée/alimente une texture compressée OpenGL. Un cache natif chaud conserve la texture. Le premier élargissement de vue journalisé sur AR1000 permet d’isoler le coût commun au chargement et aux vues encore inexplorées. Il ne reproduit pas à lui seul le geste d’ouverture de l’écran de carte, qui demande son propre scénario.

| AR1000, événement 1, image 283 | Observation |
|---|---:|
| Vue précédente → vue déclenchante | 861 × 460 → 1 148 × 614 |
| Intervalle entre frontières de présentation | **54,78 ms** |
| Appels Demand / pages matérialisées | 350 / 3 |
| Durée des trois matérialisations | **51,264 ms** |
| Création des noms GL / appels d’upload compressé | 0,023 ms / 0,947 ms |
| Résidu CPU chronométré autour de Demand | **50,295 ms** |
| Octets lus au compteur d’E/S du processus / blocs S3TC soumis | 3 984 038 / 12 582 912 |
| Hook de dessin des tuiles | 223 dessins, 0,76 ms |
| 7 images immédiatement suivantes | 350 appels Demand par image, 0 matérialisation, 16,40 à 17,05 ms |

Les lignes 4275–4276 de la trace portent le même numéro d’image. La page la plus lente, `A100035`, prend **17,919 ms**. La fenêtre de cinq secondes qui contient l’entrée de zone monte à **474,38 ms**. L’attribution détaillée de l’image 283 s’applique aux 54,78 ms et ne décompose pas ce maximum de fenêtre. Les événements suivants 2 à 4 ne soumettent aucune nouvelle grande page dans leurs huit images. Leurs maxima sont respectivement 17,01, 17,32 et 16,64 ms.

Le résidu inclut recherche de ressource, lecture, décompression, copies et traitement CPU des hooks avant l’appel GL. Les compteurs d’E/S sont à l’échelle du processus, les durées d’appel GL à l’échelle du CPU. La complétion physique du GPU et les lectures disque physiques requièrent une trace distincte. Les 0,947 ms suffisent à écarter le temps passé **dans l’appel d’upload mesuré** comme explication principale de cette image. [Décomposition des temps](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/pvr_demand_telemetry.cpp) · [Frontière SDL/GDI](engine/InfinityEngine-Enhancer/source-patchee/src/iee/frame_hook.cpp)

**3. Hachage UI facturé aux cartes.** Lorsque la substitution UI est active, le hook des uploads compressés appelle `biglogo::try_replacement`. Pour chaque niveau zéro BC3 admissible, celui-ci calcule FNV-1a sur **tout le buffer** avant de comparer la largeur, la hauteur et le nombre d’octets. Les atlas UI natifs reconnus ici mesurent au plus 1 024 par axe. Toutes les pages de cartes inventoriées ont au moins 2 048 par axe. Le chronomètre de l’upload démarre **après** cette recherche. Les pages BC1 sortent déjà avant le hash. [Ordre de la substitution et du timer](engine/InfinityEngine-Enhancer/source-patchee/src/iee/shader_probe.cpp) · [Calcul et comparaison des empreintes](engine/InfinityEngine-Enhancer/source-patchee/src/iee/biglogo_ui_upscale.cpp)

**Banc sur octets réels.** Sources installées vérifiées contre le SHA-256 de release. Tampons en RAM, .NET 10.0.14, un thread, deux tours de chauffe puis médiane de onze, inflation zlib puis FNV-1a 64 bits optimisé équivalent à la boucle C++. Allocation des tampons et E/S hors chronomètre. Banc indépendant de l’implémentation native du jeu.

| Page BC3 | Octets du fichier | Blocs | Inflation | FNV seul |
|---|---:|---:|---:|---:|
| A100035 | 1 346 601 | 4 Mio | 5,26 ms | 3,24 ms |
| A100039 | 1 312 292 | 4 Mio | 5,13 ms | 3,26 ms |
| A100051 | 1 325 145 | 4 Mio | 5,09 ms | 3,22 ms |
| A090000 | 6 480 498 | 16 Mio | 25,27 ms | 13,14 ms |

Les trois premières tailles totalisent exactement les 3 984 038 octets du pic journalisé. Leurs empreintes demandent ensemble **9,71 ms sur le banc** (avant arrondi des lignes). C’est un ordre de grandeur pour le premier correctif. Soustraire 9,71 ms de la trace jeu produirait une fausse précision. Construire un ensemble immuable des tuples autorisés `(format, niveau, largeur, hauteur, taille)` depuis la table et l’index UI actifs. Rejeter les tuples absents avant toute lecture des pixels. Conserver le hash intégral et la vérification exacte pour les vrais candidats, y compris les fichiers d’autres mods de mêmes dimensions.

**4. Préchargement et cache.** Le prototype `map_page_prepare` accepte explicitement AR0900, ses overlays et un index de fichiers privés. Un worker prépare les données avec un budget de 128 Mio. Le consommateur conserve la validation de la source, du CRC et de la génération, puis copie le résultat dans le tampon attendu par le moteur. Le préchargeur après présentation traite au plus une demande native monolithique par image, avec budget souple de 8 ms, référence 30 Hz, réserve de 32 sur 128 emplacements et arrêt sur dépassement ou éviction. Ce prototype n’a préparé aucune page dans le run AR1000. Les chemins privés du poste de développement ne conviennent pas à une distribution. [Préparation](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_prepare.cpp) · [Soumission après swap](engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_preload.cpp) · [Politique d’admission](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/map_page_preload_policy.cpp)

Généraliser d’abord la prédiction du **premier viewport** à partir du WED/TIS réellement résolu, du point d’entrée, du zoom et des overlays actifs. Étendre ensuite à une couronne dans le sens du déplacement. Dédupliquer les demandes, garder un plafond en **octets et emplacements**, adapter l’admission aux 16,67 ou 33,33 ms visés et au temps disponible. Un upload de 16 Mio déjà soumis ne peut pas être interrompu par un budget de 8 ms. CPU et E/S peuvent être préparés hors thread de rendu, le contexte GL et le cache natif restent sous leur propriétaire. Faire passer la première vue complète sous l’écran de transition si nécessaire, mesurer aussi le délai total jusqu’au contrôle du joueur. À défaut d’un résultat prêt et exact, conserver le chemin natif de la page HD. Un cache persistant de blocs devrait être versionné par empreinte du PVRZ effectif et borné sur disque. Déployer un tel cache uniquement si la mesure dépasse son coût de double lecture, de CRC et de copie.

## Eau — écart de compatibilité à traiter avant toute mesure de gain

Le générateur désigne `registry-v3.json`, SHA-256 `BC1EB12DB3B8FD112A77182C0C7405B57B9E2949312C49FCD0C6F537BC8577F1`. Le contrat `IEE_WATER_ROUTE2_V1:E582C7879B50C0765DAC7918EF80AD9CE3CC17E884FAE6E599E81796FF635471:3:188` est présent dans la DLL distribuée et dans l’en-tête généré. Le code valide taille et SHA-256 des TIS/PVRZ, l’identité du WED et les règles de chaque slot. Il écarte toute entrée qui échoue. [Registre réellement sélectionné](pipeline/water/requests/ar6300-water-30fps-20260929-v4/registry-v3.json) · [Validation runtime](engine/InfinityEngine-Enhancer/source-patchee/src/iee/water_route2_registry.cpp)

- **Comparaison exhaustive.** Chaque entrée a au moins une empreinte d’overlay PVRZ incompatible avec `content.json`. Deux entrées ont aussi un écart de page de base. Les 188 fichiers d’overlay distincts, relus aux chemins sources **et** dans le jeu de développement, ont tous le SHA-256 annoncé par le manifeste de distribution.
- **Exemple.** Pour AR2100, le registre attend `Y8K4700.PVRZ`, 1 509 282 octets, SHA-256 commençant par `EBA91B30639C`. Le contenu livré mesure 1 105 745 octets et commence par `0FCD4827A843`. Le rejet est conforme au code.
- **Conséquence observée.** Neuf lancements indiquent `WATER_ROUTE2 registry version=3 validated=0/188`. Les 188 entrées décrivent une chronologie d’overlay, dont 50 avec une intensité strictement positive. Le rendu de repli et une scène sans masque liquide comme la trace AR1000 ne qualifient ni le coût GPU de l’eau attendue, ni ses transitions temporelles.
- **Correction à qualifier.** Confronter la sortie décodée des pages candidates aux pixels et à la chronologie acquis. Selon le résultat, rétablir les pages acceptées ou qualifier visuellement la nouvelle paire pages/registre avant de lier ses empreintes au renderer. Maintenir le rejet en cas de remplacement tiers réel. Sur installation complète exiger 188/188 et, sur installation partielle, exactement les identités prévues. Refaire le profil avant de modifier le shader. Une simple mise à jour de la liste de hash n’établit aucune équivalence visuelle.
- **Effet sur le démarrage.** Si tous les contrôles aboutissent avec les tailles actuelles du manifeste complet, les parcours WED/TIS/PVRZ représentent environ **560,88 Mio** de contenu à valider, **467,51 Mio** après déduplication par fichier. Le code ouvre le fournisseur SHA et alloue un tampon de 1 Mio à chaque hachage de fichier. Mémoïser la validation des fichiers répétés dans une même génération et préparer les autres zones en arrière-plan, avec identité effectivement résolue et invalidation lors d’un remplacement. Rechronométrer le chemin de succès, car les échecs rapides actuels sous-estiment son travail.

## Créatures, effets, interface et rendu soutenu

| Chemin | Comportement vérifié et risque | Intervention compatible à tester |
|---|---|---|
| Créatures et équipements Q3m | Catalogue V2, 331 animations et **14 330 registres physiques** portant tous l’en-tête `IEECSZN\0` version 10. Chargement à la demande. Les identités déjà validées sous Windows utilisent des handles conservés en lecture. En cas d’absence, le dessin appelle `resolve_frame(WaitForRegisteredMetadata)` et peut attendre le worker jusqu’à 5 s pour une requête avant mise en quarantaine. Plusieurs corps et équipements deviennent prêts dans la même première vue AR1000. La trace ne mesure pas la durée de chaque attente. | Anticiper les identités visibles et les équipements lors du chargement du groupe, des apparitions et des changements d’équipement. Préparer une pose HD complète avant son premier dessin. Mesurer temps en file, lecture/vérification du registre, inflation des plans et attente effective sur le thread de rendu. Conserver couleurs, silhouette, ordre des couches, centres, cycles et générations. |
| Composition de créatures | Les caches de métadonnées et de plans d’indices ont chacun un budget de 128 Mio. Le cache de textures concerné autorise 128 entrées/128 Mio. Les composites en couches ont un cache CPU de 32 entrées/4 Mio mais le chemin transitoire crée et alimente une nouvelle texture pour le dessin, même si les pixels composés sont disponibles. | Évaluer un petit pool de backings immuables jusqu’à consommation du dessin différé. Clé complète par couches, frame, palette, encodage, filtre et contexte. Recyclage après retraite effective, sans écraser couleur ou masque d’un autre acteur. |
| Effets, sorts et projectiles | **733 ressources, 71 971 frames logiques et 65 849 frames physiques** dans la trace. Les index, le blob de 2 838,14 Mio et le dictionnaire de 572,41 Mio sont mappés. Les pages touchées et les canvases RGBA pèsent sur la RAM. Deux lecteurs préparent les frames. `warm(heads)` sélectionne jusqu’aux deux premiers slots de chaque cycle et **attend** la fin des têtes admises. À 02:00:18, **2 786 lectures, 268 435 232 octets prêts**, zéro dessin d’effet. Sur le lancement de 15,928 s, **5,344 s** séparent le message d’index de tuiles partagé du message de pack prêt, contre 0,103 s sur le dernier. Cet intervalle englobe le préchauffage et sa finalisation. | Sortir les têtes non imminentes de la barrière. Donner priorité aux propriétaires réellement annoncés (projectile, VVC, séquence), avec échéance et prélecture bornée. Conserver la première apparition HD exacte, tester rafales/effets simultanés. Ne réduire le budget qu’avec mesure des échecs de premier dessin et des relectures. |
| Budgets des effets | Plafond CPU 768 Mio, dont 256 Mio de têtes et 32 Mio en vol. Métadonnées configurées à 32 Mio, 32 518 742 octets annoncés. GPU 288 Mio et 64 slots, avec suivi du scratch et des destructions différées. Incident possible par épuisement des slots avant le plafond en octets. Une séquence réelle de 4 975 dessins a atteint 41 slots, 41 uploads et zéro `drawMiss`, sur deux premiers envois suivis. | Observer occupation, `firstSubmitMisses`, `deadlineMisses`, refus de scratch et évictions sur une vraie bataille. Utiliser ce cas comme témoin positif d’un effet déjà servi à temps. Préserver recadrage, pixels partagés, filtrage LINEAR, cadence et sous-couche native. |
| Occlusion et shaders | Le bridge de visibilité capture/restaure l’état GL, définit des textures de sortie et de masque, dessine dans un FBO et peut générer des niveaux supplémentaires selon la branche. Le shader d’eau lit masque, normales, distorsion et écume sur ses branches actives. Le profil créature Nearest conserve l’anticrénelage de silhouette. FXAA et SSAA plein écran sont désactivés dans le profil livré examiné. | Mesurer sur iGPU la durée GPU différée par passe, les tailles de cibles et le nombre d’uploads/allocations. Réutiliser masque/FBO de même format si le moteur a terminé leur usage. Préserver occlusion native, silhouettes, UV et ordre de composition. |
| Tuiles et appels à haute fréquence | Dans une fenêtre AR1000 stabilisée, 43 767 dessins traités en cinq secondes, moyenne CPU du hook 0,59 ms/image, P95 0,86 ms, 14 787 appels `VirtualQuery`. Le cache de configuration texture et la réutilisation des uniforms existent déjà. Avec la substitution UI active, `dispatch_pvr_demand` retente l’installation du hook menu avant sa sortie rapide. Même quand le hook est prêt, `install_menu_upload_hook` vérifie le contexte puis prend le mutex. | Instrumenter le coût **des succès de cache** et des interrogations GL sur CPU lent. Un état prêt atomique, lié au contexte et invalidé au remplacement, peut supprimer des prises de mutex. Conserver les protections de lecture et la restauration GL. |
| Descriptions, objets au sol et paperdolls | Le registre de descriptions de 496,60 Mio est indexé au lancement. Un miss de la LRU de huit images rouvre le fichier, lit une plage, inflète vers RGBA puis envoie la texture. Au sol, le renderer compose d’abord les pixels, puis compare aux pixels des 24 entrées. Les paperdolls décodent une palette modifiée, vident les dessins natifs en attente et réutilisent des textures. | Anticiper la description sélectionnée ou voisine à l’ouverture de l’inventaire. Pour le sol, vérifier une clé de couches, position, éclairage, surbrillance et visibilité avant composition, avec vérification exacte. Tester palettes divergentes sur deux acteurs, survol répété et pile de butin. |
| Cinématiques et audio | `ffprobe` sur les 37 WBM trouve 37 VP8 1 920 × 1 080, dont 32 à 30 Hz, quatre à 30 000/1 001 Hz et un à 15 Hz. 36 pistes Vorbis, débit moyen du conteneur selon fichier 2,91–3,60 Mbit/s. Banc local FFmpeg, une thread de décodage vidéo sur les 30 premières secondes de `movies/intro15f.wbm`, 900 images en 1,212 s vers sortie nulle. | Vérifier dans le lecteur réel cadence, première image, son, sous-titres et fin du film. Le banc exclut conversion finale à l’écran, horloge audio et pilote du jeu. Priorité inférieure aux coûts déjà constatés. Conserver le codec et les octets acceptés pour les essais de chargement. |

Sources d’exécution des chemins ci-dessus. [Créatures](engine/InfinityEngine-Enhancer/source-patchee/src/iee/creature_sprite_x2.cpp) · [Limites des registres](engine/InfinityEngine-Enhancer/source-patchee/src/iee/creature_sprite_x2.h) · [Effets](engine/InfinityEngine-Enhancer/source-patchee/src/iee/effect_animation_x4_registry.cpp) · [Cache des frames d’effets](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/effect_frame_cache.cpp) · [Fichiers mappés](engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/effect_shared_tile_index.h) · [Bridge d’occlusion](engine/InfinityEngine-Enhancer/source-patchee/src/iee/native_occlusion_bridge.cpp) · [Shader d’eau livré](releases/BG2-HD-Upscale/bg2hd/renderer/override/fpSEAM.glsl) · [Descriptions](engine/InfinityEngine-Enhancer/source-patchee/src/iee/item_description_x4.cpp) · [Objets au sol](engine/InfinityEngine-Enhancer/source-patchee/src/iee/ground_icon_x2.cpp) · [Paperdolls](engine/InfinityEngine-Enhancer/source-patchee/src/iee/paperdoll_q3m.cpp)

**Interprétation mémoire et GPU.** Sur AR1000 à 02:00:46.851, le processus affiche **2,97 Gio de working set et 3,40 Gio de mémoire privée**. Les compteurs GL cumulés indiquent 28 797 appels non compressés pour 1 455 492 812 octets connus, 41 uploads compressés pour 214 765 568 octets et 12 406 noms supprimés. Ils mélangent les propriétaires et les réutilisations. On peut en déduire un renouvellement réel des textures, sans imputer 1,46 Go de VRAM résidente à un composant. Sur le même parcours, l’animation de décor AR1000 ne retient que dix textures, 592 000 octets de niveau de base, 1 058 succès pour 1 068 demandes. Augmenter ce cache ne traite pas le pic de la carte.

**Recherche sur le thread critique.** Sur un échec du cache CPU de frames de créatures, `read_lazy_shard_range_locked` lit les plans du registre et leur décodage intervient dans le chemin verrouillé. Un worker limité à la vérification des métadonnées laisse donc des lectures au premier mouvement, changement d’arme ou changement de direction. Profiler séparément la première pose, une nouvelle frame dans un registre déjà ouvert et la répétition exacte d’une pose. À 02:00:46, la zone totalise 423 679 appels Demand pour 41 matérialisations. À l’autre extrémité de l’échelle, l’installation consacre environ 15 ms à atteindre la réservation des trampolines lors du dernier lancement. Cela donne la priorité aux coûts répétés et aux ressources effectivement chargées devant une réécriture du scanner de signatures.

## Risques matériels et choix de format

| Configuration | Risque et indice discriminant | Essai à qualité constante |
|---|---|---|
| 8 Go de RAM, iGPU à mémoire partagée | OS, pages de fichiers, buffers CPU et allocations graphiques se disputent de la mémoire physique. Têtes d’effets et atlas conservés réduisent la marge avant pagination. Les défauts de page ordinaires incluent des défauts mineurs. | Relever mémoire physique disponible, commit et limite système, working set privé, défauts matériels ETW et octets relus, mémoire graphique partagée et évictions. Réduire d’abord ce qui est chargé sans usage et borner chaque file. |
| HDD 5 400/7 200 tr/min ou SSD SATA lent | Les fichiers multiples des sprites, les lectures dispersées de frames d’animation/effets et les lectures UI en concurrence peuvent allonger l’attente. Le cache Windows masque ces accès lors d’un deuxième lancement. | Mesurer latence et profondeur de file disque par fichier. Grouper les plages à l’intérieur du budget, limiter les lecteurs en compétition, servir d’abord la prochaine image visible. Comparer sur le même PC avec deux supports. |
| GPU dédié 2–4 Gio et iGPU | Les gros uploads BC3, surfaces RGBA transitoires, changements de FBO, largeur d’affichage et remplissage des passes d’eau peuvent créer des pics même à CPU libre. | Mesurer temps GPU par passe, pression du budget graphique local/non local, transferts et files de présentation. Comparer 720p/1080p à vue du monde identique comme diagnostic, puis qualifier la résolution cible avec les mêmes pixels HD. |
| CPU à peu de cœurs ou portable à puissance limitée | Décompression, FNV, assemblage, authentification de shards et rendu partagent le temps CPU. Des workers supplémentaires peuvent retarder le thread du jeu. | Identifier cœurs occupés, fréquence soutenue, temps prêt mais non planifié et temps réellement bloqué. Tester après 15 min de chauffe. Donner priorité par échéance et limiter les travaux spéculatifs. |

Les PVRZ actuels contiennent déjà des blocs BC1/BC3. Garder les blocs, l’ordre des tuiles, le padding et les UV permet une prélecture ou une modification de l’emballage **sans perte supplémentaire**. À volume décodé identique, changer le niveau de compression zlib agit surtout sur le stockage, la distribution et parfois le temps d’inflation. Mesurer chaque effet. Le moteur attend l’enveloppe native PVRZ et le lecteur de décors recherche des offsets dans des membres ZIP stockés. Une compression globale de l’archive ou un changement de codec imposerait un lecteur et des contrats nouveaux. Si le HDD reste limitant après les essais P0, évaluer un conteneur secondaire indexé par plages, avec octets identiques, priorité des mods conservée et repli sur la ressource effective. Le découpage spatial des très gros atlas peut réduire les lectures inutiles mais augmente les pages, les rebords et la pression sur les slots. Le réserver à un essai P2 avec comparaison de toutes les bordures, variantes et références partagées.

## Plan d’optimisation priorisé

| Rang | Lot isolable | Gain potentiel ou critère de poursuite | Risque principal et retour arrière |
|---|---|---|---|
| P0.1 | Qualifier le couple pages/registre d’eau et figer une référence correcte | Rendre mesurable le vrai rendu de 188 entrées. Relever aussi le surcoût du chemin valide. | Une liaison permissive masquerait une régression de pixels. Versionner la paire et conserver les contrôles de fichiers substitués. |
| P0.2 | Rejeter les tuples UI impossibles avant FNV | Supprimer la lecture de 12 Mio pour les trois pages du pic. Ordre de grandeur synthétique 9,71 ms. Vérifier temps Demand par page et image. | Conserver l’empreinte et le test négatif d’une autre texture des mêmes dimensions. |
| P0.3 | Charger les atlas UI par écran et préparer les têtes d’effets par imminence, en deux A/B indépendants | Jusqu’à 1 892 Mio UI différables dans la trace étudiée. Éviter une part de la fenêtre d’effets atteignant 5,344 s sur le lancement lent. | Une première image ou un sort peut disparaître si le disque arrive trop tard. Garder un noyau obligatoire et tester le tout premier affichage. |
| P0.4 | Grouper l’installation des hooks natifs | Ramener les activations répétées à une application par groupe compatible. Mesurer le temps réellement retiré de la fenêtre catalogue → barrière. | Activation partielle et conflits EEex. Retour à l’installation séquentielle si une étape échoue, après retrait complet du groupe. |
| P1.1 | Préparer les pages du viewport puis la couronne, avec quotas d’octets et cache natif | Réduire le P99/max de la première vue et du premier pan. Borne locale observée pour les trois matérialisations, 51,26 ms au total. Une partie du travail restera nécessaire. | Concurrence HDD, double lecture, éviction d’une page visible, upload monolithique. Désactiver la spéculation sous pression et respecter les ressources de la génération courante. |
| P1.2 | Préparer les frames de décor urgentes et les métadonnées des acteurs avant dessin | Cibler les 231 ms de préparation observés sur AR0700 et les attentes documentées des sprites. Vérifier le délai entrée → contrôle, le premier sort et toute la séquence après entrée. | Décor déphasé ou équipement natif visible pendant une frame. Publier les ensembles cohérents par génération. |
| P1.3 | Réutiliser les backings de composition et profiler le masque d’occlusion sur iGPU | Réduire octets soumis, noms créés/supprimés et temps GPU des scènes à six personnages. Cibler le propriétaire dominant après traçage. | Dessins différés partageant une texture encore en usage. Valider palette, transparence et contexte GL. |
| P2 | Améliorer la localité des fichiers, le cache des objets au sol/descriptions, le journal et les chemins chauds WED/état GL selon les traces | Prioriser par ms ou E/S économisées sur matériel cible. En dernier lieu seulement, étudier réorganisation d’atlas ou de conteneurs. | Invalidation des caches, compatibilité mods et compression qui déplace le coût vers le CPU. Réintroduire un seul changement par comparaison. |

Les potentiels se recouvrent. Par exemple, préparer une page en avance déplace aussi son coût d’inflation. Les économies synthétiques, les fenêtres du journal et les octets différés ne s’additionnent pas en secondes gagnées.

## Benchmarks reproductibles et décision avant/après

### Préparer la comparaison

1. Utiliser des installations de test distinctes. **V** = jeu officiel, **E** = même jeu avec EEex/loader seuls, **A** = patch de référence avec inventaire, **B** = A plus un seul lot proposé. Comparer V/E/A pour attribuer le démarrage au bon composant. Pour les optimisations, comparer A et B avec les mêmes images actives. Pour l’eau, conserver A historique, puis définir une référence supplémentaire avec Route 2 effectivement validée et pixels qualifiés. Consigner version, hash DLL/INI, composants WeiDU, manifeste, mods et ordre de priorité.
2. Préparer une sauvegarde commune compatible avec V pour les comparaisons V/E/A, puis des copies immuables identiques A/B par scène. Garder groupe, équipements, caméra, heure, météo, zoom, position, cadence de simulation, limite de présentation, pilote, VSync, résolution, mode fenêtre et plan d’alimentation. Archiver la sauvegarde et son SHA-256, plus les entrées souris/clavier horodatées et les captures de cadrage du premier parcours.
3. Distinguer **froid OS** (redémarrage complet de Windows, démarrage du jeu une fois après stabilisation, aucun outil ne relit les assets avant la capture), **processus neuf, OS chaud** (quitter puis relancer sans reboot) et **revisite dans le même processus**. Pour le cache du pilote, noter s’il s’agit du premier lancement après installation du pilote ou d’une répétition. Alterner AB/BA sur les mêmes scènes, au moins cinq paires par état et machine. Pour les extrêmes, conserver chaque valeur individuelle et étendre à dix paires si les écarts changent de signe ou dépendent d’un seul essai.
4. Machines minimales proposées pour la campagne : iGPU avec 8 Go et HDD, même machine avec SSD pour isoler le stockage, GPU dédié 2–4 Gio et SSD, puis machine de référence. Relever modèle et pilote GPU, modèle/disque de jeu, RAM réellement disponible, fréquence CPU soutenue, mémoire partagée et éventuel pagefile. Viser 30 images/s sur la configuration modeste et 60 sur la référence comme **objectifs d’essai**. Une limitation artificielle sur le PC de référence peut aider à reproduire un symptôme mais ne remplace pas la mesure de l’iGPU et du disque physique.

### Parcours et marqueurs

| Scénario | Action à répéter | Mesures principales |
|---|---|---|
| D0 · Démarrage | Lancer par le même raccourci Steam. Envoyer à cadence fixe une action inoffensive qui met en surbrillance un bouton du menu une fois prêt. Relever création du lanceur, de BaldurReal, entrée DLL, barrière, premier swap, première image correcte du menu et première réponse visible. | Temps muraux lancement → menu utilisable et par étape, CPU/file I/O par phase, pics mémoire, nombre et octets des atlas préparés avant interaction. |
| D1 · Entrée de zone | Charger la sauvegarde fixe d’AR1000. Ne toucher à rien cinq secondes puis reproduire le même zoom par crans jusqu’aux cadrages repérés. Revenir au point initial et répéter. Faire aussi AR0021 (petite zone), AR0900 (grosses pages), AR0700 et AR3017 (décor animé). | Début LoadArea → première image complète contrôlable, durée native/détour, pack, pire image pendant les dix premières secondes et premier pan, pages neuves, attente et décomposition Demand, CPU/GPU. |
| D2 · Écrans de carte | Depuis le même état jouable, ouvrir, fermer puis rouvrir la carte de zone, ensuite la carte du monde. Comparer séparément à un chargement de zone et à un zoom du viewport. | Touche → premier écran de carte complet, premier survol réactif, pages MOS/UI réellement substituées, E/S par chemin. Ce scénario tranche l’ambiguïté sur « ouverture de carte ». |
| D3 · Eau | Sur AR0500 et sa variante nuit, ou AR2100, démarrer d’une sauvegarde aux bords de l’eau. Répéter au sec, sous pluie, puis revenir en zone après une transition. Fixer caméra, tick et phase de l’animation pour le contrôle d’image. | Entrées attendues/validées, identités WED/TIS/PVRZ, eau active, P95/P99/max CPU et GPU, différences aux raccords, chronologie, masque et alpha de l’eau. |
| D4 · Combat et foule | Sur AR1000, six personnages équipés, même parcours 60 s, sélectionner le groupe et passer derrière un obstacle. Rejouer ensuite la même séquence de sorts et projectiles sur cibles fixes pendant 60 s, avec premiers lancers et répétitions. | Attente des shards, premier dessin HD, deadlines des effets, uploads et suppressions par propriétaire, pics mémoire, masques, palette, P99 et fenêtres > 50/100 ms. |
| D5 · Inventaire, transitions et films | Ouvrir le sac, parcourir alternativement neuf descriptions puis revenir à la première (LRU de huit). Changer deux équipements/palettes, survoler un tas au sol. Lire INTRO15F et MELISSAN dans la langue testée. | Latence des ouvertures/réouvertures, pics après éviction, premier pixel HD, accélérations de lecture, images vidéo en retard, dérive son/sous-titres au début et à la fin. |
| D6 · Endurance | Alterner AR3017, AR1000 et une zone sans pack, répéter 20 transitions, avec inventaire et un combat sur chaque boucle. Refaire après perte/recréation du contexte GL si disponible. | Valeur stabilisée et pic de working set/commit, budget et évictions GPU, handles/noms en retraite, pente de mémoire après échauffement, réutilisation indue d’une ancienne génération. |

### Capturer sans confondre les compteurs

- **Passe utilisateur.** Conserver l’INI de distribution, les sondes de pages et les dumps désactivés. Capturer intervalles présentés avec un collecteur de présentations vérifié sur WGL ou via ETW GPU/présentation. Vérifier que le PID et le nombre d’images correspondent au jeu. Relever l’interaction par enregistrement externe horodaté si les événements du jeu ne donnent pas le premier écran utilisable.
- **Passe d’attribution.** Même sauvegarde et même parcours, `PerformanceLogs=true` dans l’installation de test uniquement, autres sondes ajoutées une à une. Aligner `Map load telemetry`, `Map wide-view burst telemetry`, `Map PVR demand phase telemetry`, `Area-animation pack telemetry` et `Effect streaming CPU/GPU` par génération, frame et horloge. Pour le code futur, minuter séparément vérification d’empreinte UI, ouverture, lecture, inflate, copie, attente du worker et soumission GL. Mesurer le temps GPU avec requêtes différées ou activité ETW. Une synchronisation forcée à chaque dessin déformerait la mesure.
- **Windows.** Pour un parcours court, vérifier les profils via `wpr -profiles`, puis `wpr -start GeneralProfile -start GPU` avant le lancement et `wpr -stop D:\Traces\BG2HD-A-D1-01.etl` après le parcours (répertoire de test existant et accessible). Dans WPA, isoler le PID du moteur, CPU échantillonné et attentes du thread de rendu, hard faults, fichiers et E/S disque physiques, file GPU et événements de présentation. Ajouter le profil `FileIO` dans une capture distincte si les chemins manquent. Sur HDD, écrire les traces sur un autre support ou arrêter la capture après la fenêtre mesurée.
- **Agrégation.** Conserver les intervalles bruts, puis calculer médiane, P95, P99, maximum, nombre d’images > 33,33, > 50 et > 100 ms par scénario, ainsi que la durée cumulée au-dessus du budget. Un seuil absolu de 33,33 ms est près de la cadence nominale à 30 Hz. Rapporter aussi les dépassements de 1,5 et 2 budgets par profil. Les compteurs cumulés d’une zone se comparent par **différence** entre deux relevés. Les centiles de fenêtres de cinq secondes ne se moyennent pas. Pour D0 et les petites séries D1, publier les valeurs appariées A/B, leur médiane et leur étendue.

### Critères proposés de validation

| Dimension | Décision pour un changement donné |
|---|---|
| Démarrage | Cible initiale pour le lot UI/hooks/effets, **au moins 20 % de gain médian lancement → menu utilisable** sur 8 Go. Vérifier aussi cache chaud et premier accès inventaire/zone. Une amélioration limitée à la barrière doit être annoncée comme telle. |
| Première vue | Cible de réduction d’au moins **30 % du pire intervalle médian des premières vues froides** (prendre le max de chaque essai, puis la médiane des maxima). Sur la référence à 60 Hz, première cible du cas AR1000, passer sous 33,33 ms pour le pic reproduit. Sur 30 Hz modeste, viser l’absence de pause > 100 ms après la première vue contrôlable. Suivre séparément les pauses pendant le chargement et l’entrée → contrôle. |
| Rendu soutenu | Sur les séquences jouables de 60 s, cible P99 ≤ 1,25 budget (20,83 ms à 60 Hz, 41,67 ms à 30 Hz). Examiner toute régression répétable > 5 % du P95/P99 ou toute nouvelle série d’images > 2 budgets. Si la référence dépasse déjà le seuil, publier le delta et le reste à gagner. |
| Mémoire/stockage | Exiger une baisse réelle du travail ciblé (octets UI initiaux, E/S, hauts niveaux d’occupation ou créations GL). Aucun nouveau cycle d’éviction/relecture provoquant des pauses répétées. Sur D6, vérifier qu’objets vivants, mémoire et handles se stabilisent sur le plateau chaud. |
| Qualité et compatibilité | Comparer les buffers de ressources par hash des blocs BC ou des pixels RGBA décodés quand le changement porte sur stockage/cache. Comparer ensuite les captures de **mêmes frames** à réglages identiques, zooms, contours, filtres, ordre, occlusion, lumière, eau jour/nuit/pluie, équipement et cycle des effets. Pour différences de pilote ou de phase, comparer sur le même matériel à tick fixé et inspecter chaque différence localisée. Premier menu, première frame d’animation et premier sort doivent être HD. Tester composant absent, installation partielle, ressource tierce homonyme, rechargement, changement de contexte et arrêt pendant une préparation. |
| Adoption | Un résultat de banc favorable motive un A/B jeu. Adopter un lot quand le parcours cible s’améliore de façon répétée sur le matériel concerné, que le ralentissement ne migre pas vers l’action suivante et que la qualité reste celle de la référence qualifiée. Versionner le lot expérimental pour revenir au couple antérieur. |

### Rejouer les mesures indépendantes

Depuis la racine du dépôt, PowerShell 7 et Python 3. Les commandes suivantes lisent les sources et les logs. Les lignes de journal sont rotatives, leurs empreintes et numéros d’image figurent ci-dessus.

```powershell
$paths = Get-Content config/workspace-paths.local.json -Raw | ConvertFrom-Json
$gameDir = $paths.paths.bg2ee_game_root
$logs = 'InfinityEngine-Enhancer.1.log','InfinityEngine-Enhancer.log' |
    ForEach-Object { Join-Path $gameDir $_ }
Select-String -LiteralPath $logs -Pattern '^\[2026-11-23 .*?(initializing\.\.\.|startup barrier released|registry version=3 validated=)'
Select-String -LiteralPath $logs -SimpleMatch '0:283,350,3,3,3','0:283,1148.00x614.00'
Get-FileHash -LiteralPath (Join-Path $gameDir 'InfinityEngine-Enhancer.dll')
```

Calcul des volumes installés et du nombre de pages. Pour reproduire la ventilation BC et dimensions, lire les quatre octets de taille puis décompresser les 52 octets d’en-tête avec `zlib.decompressobj().decompress(flux,52)`. Lire le format sur 8 octets à l’offset 8 et la hauteur/largeur sur 4 octets aux offsets 24/28, little-endian. Retirer les 52 octets d’en-tête et la taille de métadonnées (offset 48) de la taille décompressée avant de compter les blocs.

```powershell
@'
import json
from collections import Counter
from pathlib import Path
manifest = Path("releases/BG2-HD-Upscale/manifests/content.json")
entries = json.loads(manifest.read_bytes())["entries"]
installed = {e["destination"].lower(): e for e in sorted(entries, key=lambda e: e["install_order"])}
print(len(entries), len(installed), sum(e["bytes"] for e in installed.values()))
print(Counter(e["kind"] for e in installed.values()))
pages = [e for p, e in installed.items() if p.endswith(".pvrz") and e["kind"] in ("map", "overlay")]
print(len(pages))
'@ | python -B -
```

Contrôle indépendant du désaccord Route 2 sur les fichiers de release. Le premier compteur compte les entrées dont au moins une page d’overlay a changé. Le second compte les pages distinctes relues qui ont bien les octets du manifeste. Résultat attendu sur cette révision, **188 et 188**.

```powershell
@'
import hashlib, json
from pathlib import Path
root = Path("releases/BG2-HD-Upscale")
rows = json.loads((root / "manifests/content.json").read_bytes())["entries"]
current = {r["destination"].lower(): r for r in sorted(rows, key=lambda r: r["install_order"])}
water = Path("pipeline/water/requests/ar6300-water-30fps-20260929-v4/registry-v3.json")
failed, checked = 0, {}
for entry in json.loads(water.read_bytes())["entries"]:
    different = False
    for page in entry["overlay"]["pages"]:
        name = "override/" + page["resref"].lower() + ".pvrz"
        selected = current[name]
        if name not in checked:
            checked[name] = hashlib.sha256(Path(selected["source"]).read_bytes()).hexdigest().upper()
        assert checked[name] == selected["sha256"].upper()
        different |= checked[name] != page["sha256"].upper()
    failed += different
print(failed, len(checked))
'@ | python -B -
```

Banc PVRZ reproductible dans une session PowerShell 7 récente (.NET avec `ZLibStream` et `ReadExactly`). Reprendre `$gameDir` ci-dessus. Les hashes de sortie permettent de vérifier que la page et les limites du calcul correspondent. Pour le film, utiliser `ffmpeg -nostdin -benchmark -threads 1 -i <source_WBM> -t 30 -map 0:v:0 -an -f null NUL`.

```powershell
Add-Type -TypeDefinition @'
public static class HdPageBench {
    public static ulong Hash(byte[] pvr) {
        ulong h = 14695981039346656037UL;
        for (int i = 52; i < pvr.Length; i++)
            h = unchecked((h ^ pvr[i]) * 1099511628211UL);
        return h;
    }
}
'@ -CompilerOptions '/optimize+'
foreach ($id in 'A100035','A100039','A100051','A090000') {
    $src = [IO.File]::ReadAllBytes((Join-Path $gameDir "override/$id.PVRZ"))
    $dst = [byte[]]::new([BitConverter]::ToInt32($src,0))
    $inflateMs = @()
    $hashMs = @()
    for ($i=0; $i -lt 13; $i++) {
        $inStream = [IO.MemoryStream]::new($src,4,$src.Length-4,$false)
        $t = [Diagnostics.Stopwatch]::StartNew()
        $z = [IO.Compression.ZLibStream]::new($inStream,[IO.Compression.CompressionMode]::Decompress)
        $z.ReadExactly($dst,0,$dst.Length)
        $z.Dispose()
        $t.Stop()
        if ($i -ge 2) { $inflateMs += $t.Elapsed.TotalMilliseconds }
        $inStream.Dispose()
        if ([BitConverter]::ToUInt32($dst,48) -ne 0) { throw 'Unexpected metadata' }
        $t.Restart()
        $h = [HdPageBench]::Hash($dst)
        $t.Stop()
        if ($i -ge 2) { $hashMs += $t.Elapsed.TotalMilliseconds }
    }
    [PSCustomObject]@{ page=$id; bytes=$src.Length; S3TC=$dst.Length-52
        inflateMs=($inflateMs | Sort-Object)[5]; hashMs=($hashMs | Sort-Object)[5]
        fnv=$h.ToString('X16'); sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($src)) }
}
```
