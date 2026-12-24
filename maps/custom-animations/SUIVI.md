# Suivi des animations personnalisées de carte

[Documentation](README.md) · [Index de production](index.json) · [Inventaire du 29 novembre](inventaire-candidats-20261129.html)

Mettre à jour la ligne de l’asset au changement d’état. Le statut **Validé** indique une acceptation utilisateur dans le périmètre du reçu QA. L’index référence la production et, selon l’asset, le candidat release.

Candidat local [alpha.20 r16](../../releases/BG2-HD-Upscale/manifests/local-archive-alpha.20-r16.json) · Adalon, quatre VINE x4 et parasites H.264 · test du paquet sur Steam en attente.
Candidat local [alpha.20 r19](../../releases/BG2-HD-Upscale/manifests/local-archive-alpha.20-r19.json) · 26 entrées de l’index, 16 zones, 35 MP4. Contrôle du ZIP · 161 médias et assets concordent avec les règles WeiDU et les SHA-256 du contrat runtime.

- **Animations personnalisées** · Kalah, Promenade, naufrage, bassin (6100 à 6130).
- **Cartes HD** · ponts AR0204 (2130) et AR1300 (1200) · pièges AR1504 (3290), AR1512 (3370), AR1514 (3390) et AR2100 (2650) · Adalon AR2102 (2670) · grille AR2800 (2840) · branches et parasites AR2806 (2900) · yeux AR2900 (2920) · cloche AR3017 (3920) · capsules AR3021 (3960).
- **Installation complète** · tous les composants ci-dessus. Qualification du paquet sur Steam en attente.

[r20](../../releases/BG2-HD-Upscale/manifests/local-archive-alpha.20-r20.json) affiche les 16 cartes
dans la rubrique **Animations personnalisées** de l’installateur et dans le menu en jeu.

## Validés en jeu

| Zone | Objet WED | Périmètre validé | QA utilisateur |
|---|---|---|---|
| AR0204 | `BRIDGE01` | Tablier, son, blocage du déplacement, cadrage et HUD | [Vidéo](../AR0204/qa/ar0204-bridge-video-20261129-v1.json) · [Déplacement](../AR0204/qa/ar0204-bridge-movement-20261129-v1.json) · [Cadrage](../AR0204/qa/ar0204-bridge-framing-20261129-v1.json) |
| AR0606 → AR0607 | `CUT86A` | Kalah v14 ×2 · 1920 × 1280, 24 i/s · fondus de 1 s sur place au départ et aux positions réelles après le recadrage · dissipation des sprites non transférés · bruitage unique sur Effets sonores | [QA ×2](../AR0606/qa/ar0606-kalah-v14-x2-20261201-v1.json) · [QA ×1 historique](../AR0606/qa/ar0606-kalah-20261201-v13.json) |
| AR0603 → AR0700 | `CUT01` | Sortie du donjon · embuscade, incantation longue, impact de Comète, effondrement et retrait des quatre assaillants sous la fumée · reprise `CUT01A` | [QA Steam dev v5](../AR0700/qa/ar0700-promenade-20261203-v5.json) |
| AR1300 | `BRIDGE01` | Pont-levis de de’Arnise v5 · MiniMax `00551` sans Veda Sparse Attention (aucun flash) · jour et nuit via `m_rgbGlobalLighting` (DLL `414267b26`) · [Candidat release v2](../../releases/BG2-HD-Upscale/manifests/ar1300-bridge-release-candidate-v2.json) | [QA v5](../AR1300/qa/ar1300-bridge-video-20261212-v5.json) · [QA nuit](../AR1300/qa/ar1300-bridge-night-lighting-20261212-v1.json) · [QA v2 historique](../AR1300/qa/ar1300-bridge-video-20261128-v2.json) |
| AR1304 | `BRIDGE01` | Pont-levis de de’Arnise, variante worldmap · médias AR1300 v5 réutilisés, tuiles relevées 4853–4898 (DLL `6192651b5`) · jour et nuit · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar1304-bridge-release-candidate.json) | [QA](../AR1304/qa/ar1304-bridge-video-20261212-v1.json) |
| AR1504 | `TRAP01` | Ouverture et fermeture du mur | [QA](../AR1504/qa/ar1504-trap-video-20261129-v1.json) |
| AR1512 | `TRAP01` | Fermeture et ouverture des deux rangées de blocs · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar1512-trap-release-candidate.json) | [QA](../AR1512/qa/ar1512-trap-video-20261129-v1.json) |
| AR1514 | `TRAP01` | Fermeture et réouverture du mur via la console · [Production v1](../AR1514/runs/ar1514-trap-video-20261129-v1/media.json) · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar1514-trap-release-candidate.json) | [QA](../AR1514/qa/ar1514-trap-video-20261129-v1.json) |
| AR1607 → AR2300 | `CUT41R` | Naufrage de Saemon · H.264 2560 × 1440 · écume devant les sprites · fondu au noir sur les 8 dernières images (0,33 s) avant `SCRTXT03` | [QA du fondu](../AR1607/qa/ar1607-shipwreck-fondu-20261202-v2.json) · [QA initiale](../AR1607/qa/ar1607-shipwreck-20261201-v1.json) |
| AR2100 | `TRAP` | Fermeture du piège de l’Ombreterre v2, cadrage et HUD · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar2100-shaft-release-candidate.json) | [QA](../AR2100/qa/ar2100-trap-video-20261129-v2.json) |
| AR2102 | `UDSILVER` | Métamorphose sous les autres sprites · raccord direct au sprite humain après la dernière image | [QA](../AR2102/qa/ar2102-adalon-20261201-v1.json) |
| AR2300 | `FALL1` | Cascade gauche en boucle v2, MiniMax `00026` · pack de zone ×2, 54 images en 2,27 s, BAM `FALL1A`/`FALL1B` de 34 images dans `override` · occlusion par l’alpha des tuiles HD · sans modification du moteur · [Candidat r7](../../releases/BG2-HD-Upscale/manifests/ar2300-cascades-release-candidate.json) · [Recette](../AR2300/runs/ar2300-fall1-video-20261224-v2/build.py) | [QA](../AR2300/qa/ar2300-fall1-video-20261224-v2.json) |
| AR2300 | `FALL2` | Cascade droite en boucle v2, MiniMax `00041` · pack de zone ×2, 36 images en 0,6 s (60 i/s), même vitesse que `FALL1` · pente éclaircie de 9 % · `FALLA1` et `FALLA2` masquées · [Candidat r7](../../releases/BG2-HD-Upscale/manifests/ar2300-cascades-release-candidate.json) · [Recette](../AR2300/runs/ar2300-fall2-video-20261224-v2/build.py) | [QA](../AR2300/qa/ar2300-fall2-video-20261224-v2.json) |
| AR2800 | `GATE02` | Grille du palais v2 · nuit (AR2800N) : rapport par pixel dans la DLL `8e1eb2cc1`, validé avec réserve · [Candidat nuit](../../releases/BG2-HD-Upscale/manifests/ar2800-gate02-night-release-candidate.json) | [QA](../AR2800/qa/ar2800-gate02-video-20261129-v2.json) · [QA nuit](../AR2800/qa/ar2800-gate02-night-20261212-v1.json) |
| AR2804 → AR2805 | `CUT55A` | Vidange du bassin · tremblement d’origine, cadrage conditionnel, fondus des sprites déplacés · raccord sans cadres noirs · curseur Effets sonores | [QA](../AR2804/qa/ar2804-basin-20261201-v1.json) |
| AR2806 | `VINE 2` | SeedVR2 vidéo x4, 4096 × 1792 à 24 i/s, 7,98 Mo avec WAV, fondus 0,5 s · Steam dev | [QA](../AR2806/qa/ar2806-vine2-x4-20261130-v1.json) |
| AR2806 | `VINE 3` | Croissance de la branche-pont · version du 29 novembre | [QA](../AR2806/qa/ar2806-vine3-video-20261129-v1.json) |
| AR2806 | `CREAT 1`, `CREAT 2`, `CREAT 3` | Six séquences d’attente et de mort en H.264 · 26,12 Mo vidéo · PCM conservé · [Candidat release](../../releases/BG2-HD-Upscale/manifests/custom-animation-h264-release-candidate-v2.json) | [QA H.264 du 1er décembre](../AR2806/qa/ar2806-parasites-h264-20261201-v1.json) |
| AR2900 | `EYE01` à `EYE05` | Lot accepté, traces moteur pour `EYE01` à `EYE04` · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar2900-eyes-release-candidate.json) | [QA](../AR2900/qa/ar2900-eyes-video-20261130-v1.json) |
| AR3017 | `GLASS01` | Bris de la cloche de Carston | [QA](../AR3017/qa/ar3017-glass01-video-20261129-v1.json) |
| AR3021 | `EGG01`, `EGG02` | Ouverture des capsules sous les sprites, Huile rouge (`PLOT04B`) · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar3021-eggs-release-candidate.json) | [QA](../AR3021/qa/ar3021-eggs-video-20261129-v1.json) |

## Sélectionnés pour la prochaine release

| Zone | Scène | Production et contrôle |
|---|---|---|
| AR0408, AR0703 | Jet des temples d’Ilmater | [Candidat v4](../../releases/BG2-HD-Upscale/manifests/ilmater-jet-release-candidate.json) · BGRA partagé, 80 × 144, 36 images à 30 i/s · installé sur Steam dev, projection et QA v4 à consigner |
| AR0606 → AR0607 | Fin de l’illusion de Kalah | [Candidat v14 ×2](../../releases/BG2-HD-Upscale/manifests/ar0606-kalah-release-candidate-v2.json) · [recette avec reçu Steam dev épinglé](../AR0606/recipes/ar0606-kalah-runtime-20261202-x2-v1.json) · r18 WeiDU 6100, carte 2180 |
| AR0603 → AR0700 | Effondrement de la Promenade | [Candidat v5](../../releases/BG2-HD-Upscale/manifests/ar0700-promenade-release-candidate.json) · r18 WeiDU 6110, carte 1050 · `CUT01` |
| AR1607 → AR2300 | Naufrage de Saemon | [Candidat v2 avec fondu](../../releases/BG2-HD-Upscale/manifests/ar1607-shipwreck-release-candidate-v2.json) · r18 WeiDU 6120, carte 4070 |
| AR2804 → AR2805 | Vidange du bassin de Suldanessalar | [Candidat](../../releases/BG2-HD-Upscale/manifests/ar2804-basin-release-candidate.json) · r18 WeiDU 6130, carte 2880 · H.264 1664 × 1664, 24 i/s, 141 images |
| AR2806 | `VINE 1` à `VINE 4` | SeedVR2 vidéo x4 · H.264, GOP 24 · fondus 0,5 s · [Lecture x4 observée](../AR2806/qa/ar2806-vines-x4-playback-20261201-v1.json) · [Candidat](../../releases/BG2-HD-Upscale/manifests/custom-animation-h264-release-candidate-v2.json) |
| AR2806 | `VINE 1` à `VINE 4`, `CREAT 1` à `CREAT 3` | Nuit : teinte moteur `m_rgbGlobalLighting` dans la DLL `0c98ffbf6`, médias inchangés · [Candidat nuit](../../releases/BG2-HD-Upscale/manifests/ar2806-night-lighting-release-candidate.json) | [QA nuit](../AR2806/qa/ar2806-night-lighting-20261212-v1.json) |

## Pistes du dernier relevé

| Zone | Objet ou scène | Déclencheur et piste d’animation |
|---|---|---|
| AR2900 | `DOOR01` · porte des Larmes de Bhaal | `TearDoor = 5` → `AR2900.BCS` → `CUT85A.BCS` · caméra `(2009, 513)`, éclair, `OpenDoor("Door01")` à l’écran · rétraction de l’obstacle strié · priorité du relevé |
| AR2201 | Invocation au temple d’Ust Natha | `AR2201.BCS` · caméra `(820, 473)`, portail `SPSUMGTE`, feu `SPFIREPI`, apparition de `UDDEMON` · relier les trois temps · portail et feu déjà validés en HD |
| AR0413 | Redémarrage du moteur de la Sphère planaire | `POWEROBS.BCS` + cœur de démon `MISC6M` · éclairs `AMCALL` et effet `ICMAGICH` avant le fondu · visualiser la circulation de l’énergie vers le noyau |
| AR5201 | `ICEWAL01` et `ICEWAL02` | Panneaux marteau et crâne → `ITIWALL1/2.BCS` · ouverture WED et désactivation du voile `AM5201A` · panneaux éloignés, voile [déjà validé en HD](../../animations/index/qa-decisions/AM5201A/2026-09-22-accepted-am5201a-reboutcx-apo8-selection-accepted-20260922.json), gain faible |

## Candidats à examiner · 2026-12-01

Relevé dans les ressources Steam vanilla. Les cinq premières pistes sont prioritaires. Décision de revue par scène · **Retenu** ou **Écarté**.

| État | Zone | Scène | Déclencheur et piste d’animation |
|---|---|---|---|
| À analyser | AR2400 | Capsules d’isolement illithids | `EGG01` à `EGG03` · deux poses WED comparées · déployer les coques et révéler l’ombre des roches, le nain et le prêtre kuo-toa · précédent [`AR3021`](../AR3021/qa/ar3021-eggs-video-20261129-v1.json) |
| À analyser | AR6000 | Draconis devient dragon | `BAZDRA01.DLG` → `CUT226A.BCS` · caméra sur Draconis, remplacement du sprite sous fondu · déployer le corps et les ailes · [Capture](https://www.youtube.com/watch?v=Bisj8aRJDfM) |
| À analyser | AR0411 | Assemblage du golem gardien | Bras, tête et fourneaux → `GOLEM.BCS` → `CUT22A.BCS` · apparition de `OBSGOL01` sous fondu en `(434, 1224)` · verrouiller les pièces, mettre sous tension, redresser le golem · [Capture](https://www.youtube.com/watch?v=d4I7ne7G77o) |
| À analyser | AR6108 | Statues de Sendaï | `CUT239A.BCS` place les sept statues · `AR6108.BCS` active les doubles successivement en combat · fissurer la pierre sur chaque socle |
| À analyser | AR2803 | Rituel de Rillifane | Trois offrandes → `SUSTATUE.BCS` → `CUT54A.BCS` · faire converger l’énergie vers `SUAVATAR` en `(343, 447)` · [Capture](https://www.youtube.com/watch?v=WymID6jFQ0g) |
| À analyser | AR1514 | Première transformation en Écorcheur | `PPBODHI4.DLG` → `SlayerTimer` → `AR1514.BCS` → `SLAYER_ENEMY` · transformer le protagoniste face à Bodhi · apparence, équipement et orientation variables |
| À analyser | AR2900 | Irenicus devient l’Écorcheur | `CUT85C.BCS` · effet de feu puis `HELLJON` → `HELLSLAY` avant l’apparition des démons · raccord sur deux sprites fixes · [Capture](https://www.youtube.com/watch?v=l4n2D-JJgvI) |
| À analyser | AR6003 | Dépétrification de Bondari et de ses compagnons | `BAZPAT01` à `BAZPAT03` · le premier aventurier libéré déclenche la dépétrification des deux autres · faire tomber la pierre avant le dialogue |
| À analyser | AR6005 | Abazigal devient dragon | `ABAZIGAL.BCS` → `ABZAWAY` + `JWSP02` (`DRAGBLUE`) · déployer le dragon bleu dans la caverne · position variable en combat |
| À analyser | OH6000 | Deux écureuils deviennent des ogres | `OHNCUT42.BCS` place les écureuils · `OHNCUT43.BCS` les remplace par des ogres · animer la métamorphose au passage du piège |
| À analyser | OH7300 | Hexxat redevient mortelle | `OHHMORTL.BCS` · caméra sur Hexxat, remplacement de son apparence dans une branche de la quête de Korkorran · dissiper les traits vampiriques |
| À analyser | AR1404 → AR1400 | Retour de la lumière aux ruines du temple | Mort du Seigneur de l’Ombre → `CUT30A.BCS` · changement de carte et d’heure sous fondu · faire reculer l’obscurité à l’échelle de la scène |
| À analyser | OH6000 | Dissipation de l’illusion du pont de Neera | `OHNBRIDG.BCS` ou `OHNGRAVL.BCS` ouvre le passage · `BRIDGE` couvre zéro cellule WED de jour comme de nuit · créer la pose révélée et raccorder à l’eau animée |

## Candidats à examiner · deuxième relevé SoA du 2026-12-01

Campagne SoA, quêtes EE de SoA incluses. Déclencheurs recoupés dans les ressources Steam vanilla. Revue prioritaire · Kangaxx.

| État | Zone | Scène | Déclencheur et piste d’animation |
|---|---|---|---|
| À analyser | AR0331 | Kangaxx, du crâne à la liche puis à la demi-liche | `CRYPT331.BCS` et `HLSKULL.DLG` · restitution des os, apparition de `HLKANG` en `(633, 518)` après quatre secondes · `HLKANG.BCS` déclenche `SPIN806` vers `HLDEMI` · assembler le corps, puis le désagréger autour du crâne · [Capture](https://www.youtube.com/watch?v=a0LEYJsgoAY) |
| À analyser | OH7200 | Les statues de Zakhara s’éveillent | `OHHWIZ.BCS` et `OHHFIGHT.BCS` · déclencheurs distincts pour huit mages et six combattants · éclair de dépétrification le long de la galerie · le déclencheur des mages révèle aussi `HIDCHEST` via `OH7200.BCS` |
| À analyser | AR0602 | Libération du cambion | `DEMONWHL.BCS` avance `DemonWheel` au deuxième clic · `DEMON01.BCS` remplace `IDEMON01` par `IDEMON02` en `(2592, 1037)` · déstabiliser le champ au premier cran, puis le rompre au deuxième · [Capture à 08:35](https://www.youtube.com/watch?v=EmS4r9hus0I&t=515s) |
| À analyser | AR1401 | Résurrection à l’autel d’Amaunator | Corps du compagnon et cœur de Bodhi dans le réceptacle → `CLEANSE.BCS` · effets autour de l’autel, retour du personnage en `(2565, 1677)` · éclairer la statue puis raccorder sur le sprite d’Aerie, Anomen, Jaheira ou Viconia |
| À analyser | OH5120 | Le cercle de Dorn réagit à l’arrivée d’Azothet | Quête SoA de Dorn, gorge de la Résurrection · `OHDCUT8B.BCS` · caméra sur `(742, 482)`, secousse, activation brève de `Fiery_Boil` (`AM2008A`), apparition et métamorphose d’Azothet · faire bouillonner le cercle autour des pieds de la créature |

## Candidats à examiner · troisième relevé SoA du 2026-12-01

Campagne SoA, quêtes EE de SoA incluses. Déclencheurs recoupés dans les ressources Steam vanilla. Revue prioritaire · bassin de Suldanessellar, tête de Spellhold, prison des âmes et orbe de maîtrise.

| État | Zone | Scène | Déclencheur et piste d’animation |
|---|---|---|---|
| À analyser | AR1512 | Ouverture du passage dans la tête sculptée | Main de Dace `MISC9A` et éclat de cristal de Kurtulmak `MISC8Z` → `PPRIDD.DLG` → `OpenDoor(HeadDoor)` · `DOOR07`, neuf cellules WED différentes, boîte x1 `(640, 2048)–(896, 2240)` · abaisser la mâchoire et déployer les marches visibles dans l’état ouvert |
| À analyser | AR2100 | Libération des six prisonniers de la sphère | `DWFACE01` à `DWFACE06` · activation d’une facette, secousse et apparition du prisonnier en `(2125, 1982)` · propager l’énergie de la facette à la sortie du prisonnier · positions des facettes dans l’ARE |
| À analyser | AR0516 | Destruction de l’orbe de maîtrise | `BRAZIER.BCS` consomme `MISC7X` et fixe `ThrallOrb = 2` · brasero x1 `(2450, 1884)–(2545, 1959)` · montrer le bras qui saisit l’orbe, le plonge dans les flammes et l’orbe qui se fissure · `ORBTHRAL.BCS` et `AR0516.BCS` gèrent la libération |
| À analyser | AR0604 | Aerie reprend sa forme elfique | `BALDUR.GAM` place `AERIE7` en `(809, 661)` · remise de l’Épée de l’Ogre `MISC4Q` → `AERIE.DLG` → `Polymorph(MAGE_FEMALE_ELF)` · dissiper la silhouette d’ogre avant le retour au dialogue |
| À analyser | AR1901 | Le bassin sacré du bosquet est souillé | `DRUIDGRV.BCS` consomme `MISCA2`, fixe `GrovePoisoned` et joue `SHACID2` sur le bassin · faire se propager une onde trouble à la surface · branche de Khellon · [Capture](https://www.youtube.com/watch?v=MNJcqftrAjY) |
| À analyser | AR1513 | Les pages du grimoire de Spellhold | `PPBOOK.BCS` alterne les clics et avance `AR1513page` · cinq invocations successives, puis remise d’objets · animer la page qui tourne et l’encre qui se soulève au pupitre `(2323, 499)–(2355, 528)` |
| À analyser | AR0800 | Tirdir sort de la tombe | `GRAVE.BCS` crée `TIRDIR` en `(995, 712)` sous fondu · soulever le couvercle, faire glisser la terre et montrer le rescapé qui s’appuie sur le rebord |
| À analyser | AR1516 | La machine d’Irenicus lors du vol de l’âme | `CUT41G.BCS` place le protagoniste en `(762, 889)` · `CUT41I.BCS` applique `LOSE_ALL` et revient au laboratoire · faire réagir les cuves et les conduits de la machine autour de ce point |
| À analyser | AR0801 | Bodhi surgit après le troisième cercueil | `COFFIN3.BCS` → `AR0801.BCS` · après le pieu, fumée et apparition de `BODHI2` en `(480, 1338)` · donner une forme à la fumée et en faire émerger Bodhi avant son dialogue |

## Candidats à examiner · quatrième relevé SoA du 2026-12-01

Scènes de la campagne SoA d’origine. Déclencheurs recoupés dans les ressources Steam vanilla. Revue prioritaire · Lilarcor, illusion des collines de Lancevents, mosaïque de Spellhold, machine à foudre.

| État | Zone | Scène | Déclencheur et piste d’animation |
|---|---|---|---|
| À analyser | AR0404 | Lilarcor émerge des égouts | Énigme `PIPE01` à `PIPE04` · `PIPE04.BCS` allume les tuyaux et fait apparaître `SWORD03` en `(2788, 1788)` avant la remise de `SW2H14` · faire courir le halo vert dans les conduites puis soulever l’épée hors de l’eau · [Capture](https://www.youtube.com/watch?v=KkOAHoppS9A) |
| À analyser | AR1200 | L’illusion des monstres se dissipe dans les collines de Lancevents | Mort des cinq `PALKNI01` à `PALKNI05` → `AR1200.BCS` remplace leurs corps par `DEADB01` aux positions sauvegardées `LOCpalkni01` à `LOCpalkni05` · dissiper chaque silhouette monstrueuse au sol avant le dialogue de Garren · positions variables · [Capture](https://www.youtube.com/watch?v=XFhBvJY2Y8Q) |
| À analyser | AR1514 | La mosaïque réagit aux quatre globes | `SLOWORB`, `HEALORB`, `HASTEORB`, `LIGHTORB` → `COMAGIC.BCS` pour le personnage sur la mosaïque, x1 `(1542, 1677)–(1661, 1762)` · le texte décrit son déplacement · faire pivoter le motif puis faire converger la lueur du globe choisi |
| À analyser | AR0602 | Arrêt de la machine à foudre d’Irenicus | `LIGHTOFF.BCS` désactive `AM0602F` en `(2645, 3262)`, les invocations de `LIGHTRM.BCS` et le son de la salle · faire décroître les arcs et l’éclairage autour du socle au clic · [Boucle HD](../../animations/index/qa-decisions/AM0602F/2026-10-11-preserved-historical-am0602f-v1.json) |
| À analyser | AR0202 | Le nuage orange envahit la chambre du culte | `GASTRP.BCS` ferme les deux accès · `GAS1/2/3.BCS` relancent le nuage en `(2943, 1919)` · `GASWHEEL.BCS` déclenche la réouverture · faire monter puis refluer la brume autour de la roue |
| À analyser | AR1008 | Le chaudron met en marche la machine de la Rune Tordue | `CAULDRON.BCS` consomme l’Œil de tyrannœil `MISCAZ` · le texte décrit l’arrêt du bouillonnement et le démarrage de la machine · faire retomber le liquide en `(1330, 423)` puis transmettre l’impulsion au mécanisme en `(758, 185)` |
| À analyser | AR0410 | Lavok est libéré de la possession | Sous 10 PV, `LAVOK01.BCS` applique `HEAL_NO_VISUAL` puis remplace `LAVOK01` par `LAVOK02` · faire se détacher l’ombre de Lavok, puis raccorder sur sa pose affaiblie · [Capture](https://www.youtube.com/watch?v=l2sxxtQugMw) |
| À analyser | AR1514 | Les statues aux tableaux lancent leurs sorts | `ASSTAT1` à `ASSTAT3` remettent chacune un tableau et déclenchent un sort · le texte décrit la statue qui bouge · faire retirer le bras de pierre à la remise du tableau puis animer son geste d’incantation |
| À analyser | AR2000 | Rejiek et Darsidian abandonnent leur déguisement | Quête de Tiris · `TRSKIN03.DLG` et son script restaurent les apparences et basculent vers `TRSKIND1/2` · faire tomber les deux déguisements dans la même séquence · [Capture](https://www.youtube.com/watch?v=5afvV8_UhIk) |
| À analyser | AR0013 | Imoen devient l’Écorcheur dans le rêve de Château-Suif | `DREAM3.DLG` → `CUT49B.BCS` · `DRIM01` passe à l’animation `SLAYER` avant l’attaque des doubles du groupe · masquer progressivement la silhouette d’Imoen et raccorder sur l’Écorcheur |
| À analyser | AR2808 | Dernier éclat de la Lame lunaire | Maison de la Lune, accès `Tran2808` depuis `AR2800` · `CUT56A.BCS` déclenche une secousse et des effets autour de `SUMOON` avant la mort de l’elfe et du balor · faire naître l’éclat à la lame et le propager au sol de la salle |
| À analyser | AR0205 | Les deux fragments du Sceptre des Failles se soudent | `AR0205.BCS` échange `MISC5A` + `MISC5B` contre `MISC5C` · fusion décrite par le texte, puis apparition de `BHEYE` en `(2528, 1897)` après temporisation · montrer les deux fragments qui s’alignent et fusionnent près du porteur |

## Décisions de périmètre

| État | Zone | Objet WED | Décor ou événement |
|---|---|---|---|
| À ne pas traiter | AR0202 | `SECSTAIR` | [Escalier secret du repaire de l’Œil Aveugle](../AR0202/AR0202-SECSTAIR-apercu.png) · `SECR0202.BCS` → `AR0202.BCS` · ouverture native conservée · décision utilisateur du 2026-12-01 |
| À ne pas traiter | AR3000 | `DOME01` | Coupole de la Tour de Garde déjà animée par `AM3000A.BAM`, HD x4 à 30 i/s [validée en jeu](../../animations/index/qa-decisions/AM3000A/2026-09-18-accepted-am3000a-ar3000-fade36-straightrgb.json) · [Deux poses WED](../AR3000/runs/dome01-faisabilite-20261129-v1/AR3000-DOME01-ouvert-ferme.png) |
| Écarté | AR1401 | `CRYSTAL` | Extinction native jugée suffisante · [Références préparées v2](../AR1401/animations/CRYSTAL/references/ar1401-crystal-minimax-20261129-v2) · FL2VA, `4:3 (Standard)`, `3.8` MP, multiple `32`, `2304 × 1728` · rectangle x1 `(462, 1030, 576, 432)` en x, y, l, h |
| À ne pas traiter | AR1404 | `CRYSTAL` | Éclairage du cristal dans les ruines du temple · écarté au tri visuel |
| À ne pas traiter | AR2800 | `GATE01` | Grille standard du palais |
| À ne pas traiter | AR2804, AR2805 | `TREE01` | Chute des noisettes de l’Arbre de Vie · séquence native conservée · décision utilisateur du 2026-12-01 |
| À ne pas traiter | AR3017 | `DOOR01` à `DOOR06` | Grilles standard du niveau de Carston |
| À ne pas traiter | AR3019 | `DOOR01` à `DOOR06` | Grilles standard des derniers sceaux |
| À ne pas traiter | AR4500 | `ROOM 1` à `ROOM 5` | Transformations natives des salles de défi du Plan de Poche conservées · décision utilisateur du 2026-12-01 |
| À ne pas traiter | AR6200 | `DOOR01` à `DOOR03` | Extinction native des vasques du Trône de Bhaal conservée · décision utilisateur du 2026-12-01 |
| À ne pas traiter | OH4220 | `LIFT` | Grille d’accès standard de l’ascenseur |
| À ne pas traiter | OH7000 | `DOOR04` | Dissipation native de la paroi violette conservée · décision utilisateur du 2026-12-01 |
| À ne pas traiter | OH8100 | `DOOR0023` | Porte du coffre des Fosses Noires · rupture hors champ pendant le fondu de la révolte · décision utilisateur du 2026-12-01 |

Décision utilisateur · écran de la Sphère planaire hors périmètre.

Décision utilisateur · écarter les portails, grilles et petites portes standard de la file de production. Garder les mécanismes de décor à transformation marquée, par exemple les gros blocs de pierre.
