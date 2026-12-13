# Effets BG2EE

**SPSTONES — contour Bézier de Peau de pierre validé sur Steam dev, 2026-12-12.** Variante 31, ×2 RGBA droit, 70 phases à 30 i/s. Prochaine release · projeter ensemble les textures et le BAM porteur. [QA, recette et projection](batches/spstones-bezier-20261212-v1/README.md).

**Contours des 38 autres sorts — essais annulés le 2026-12-13.** L’upscale restauré sur Steam dev correspond à r5 pour ces effets. Peau de pierre est l’unique correctif de contour de sort retenu pour la prochaine release. [Périmètre et restauration](batches/spstones-bezier-20261212-v1/release-scope.json).

**SPCHUNKS — correctif palette validé sur Steam dev, 2026-12-03.** Texture ×4 active, rampe claire `RANGES12[72]` remplacée au rendu par `RANGES12[95]`, éclairage natif et ombre conservés. [QA](installations/spchunks-palette-20261203-v2/acceptance.json) · [Candidat moteur](../releases/BG2-HD-Upscale/manifests/spchunks-palette-release-candidate.json).

**Stockage partagé — release locale alpha.9, 2026-11-10** : 71 971 images logiques / 65 849 fichiers RGBA, 6 122 doublons retirés ; gain net images avec index **2 587 083 696 octets**. Registre, pixels, palettes, géométrie et timelines conservés. [Recette/résultat](../pipeline/recipes/effects-shared-storage-20261110-v1/README.md). Moteur alpha.11 qualifié hors ligne ; test ingame du stockage en attente, jeu installé inchangé. BAM natifs distincts conservés ; aucun rognage ni harmonisation des sorties SeedVR divergentes.

**Release locale alpha.8 — 2026-11-10** : les 424 sélections x4 acceptées sont intégrées au [candidat release](../releases/BG2-HD-Upscale/manifests/effect-release-candidates.json), avec variantes runtime et pont COW : 733 ressources / 71 971 backings, 665 BAM + 5 VVC + 113 PRO natifs. [Rattachements exacts](../pipeline/recipes/effects-release-finalization-20261110-v1/integration.json). SPCSPRAI canonique sélectionne désormais SeedVR dans la release ; installation du jeu et QA acquises conservées. 6 natifs et 67 exclusions maintenus, contrôleurs d'essai exclus ; diffusion publique toujours bloquée.

**Projectiles3 et COW validés ingame —2026-11-09** : [3images acceptées](batches/projectiles3-accepted-20261109-v1/README.md) — BGLRYU/SPCL236U SeedVR, SPGLYPHI xBR ; **497/497entrées effets clôturées**. [COW188 accepté](../projectiles/analysis/cow-accepted-20261109-v1/README.md) : ACOWG1 Q3m x2 déjà produit,22frames/40cycles réemployés sans nouvelle inférence/interpolation ;743ressources/72563backings installés, source sprite inchangée. [CLUA conservées](installations/cow-sprite-bridge-20261109-v1/CLUA.md). QA des composants/usages observés ; pas de QA globale PRO/cycles/éclairages, de déplacement interpolé ni de release déduite.

**Clôture du périmètre initial494 — 2026-11-09**. 494/494 entrées clôturées : 421productions x4 acceptées +6natifs acceptés +67«pas à traiter» par décision utilisateur. 0travail restant dans cet ancien périmètre494. [Clôture historique494](batches/projectiles3-production-20261109-v1/prior-effects-completion.json), [décision67](index/completion-decisions/2026-11-09-residual67-not-required.json), [audit](research/residual-usage-audit-20261109-v2/README.md). Les2sources absentes restent absentes ; leur travail est exclu. QA/installation/release et chantier icônes distincts, GPUenpause.

**Reliquat audité — 2026-11-09** : [décisions67](research/residual-usage-audit-20261109-v2/README.md). Audit2026-11-09 : 67entrées résiduelles examinées ; 0nouveau job d’effet du monde confirmé dans le graphe courant. 3cas dormants AM307TT2/3/MSOLG1 conservés ; 2BAM absents derrière contrôleurs sans appelant ; SPWI124B actif = icône, renvoi icons. Exclusions de production uniquement, aucune QA inventée.

**QA52 acceptée — 2026-11-09** : [décision et périmètre](batches/qa52-accepted-20261109-v1/README.md). 52 images acceptées le 2026-11-09 : 31 anciens effets, 18 réemplois, 3 effets 1WDC. 17 images liées à 138 PRO ; validation des composants seule. SANCTRY/SPPR109 et SPSHIELD/SPWI311 : transparence confirmée avec les vrais sorts. Packs mono-BAM figés sur les versions installées testées ; 0 inférence/interpolation nouvelle. Autres QA, installation et release préservées ; GPU en pause.

**Magie/eau50 accepté — 2026-11-09** : [décision et preuves](batches/magic-water50-accepted-20261109-v1/README.md).44x4/30FPS +6natifs,36SeedVR7B/8xBR ;06xBR/CPU30,13vert corrigé,34cycle1,35natif.50liaisons primaires installées exactes ;47QA nouvelles/3antérieures préservées. SPCSPRAI SeedVR accepté sousaliasM3SPCS/ZMWT20, canonique reste comparatifxBR ; aliasSP_DEMGT nonvalidé indépendamment. Installation/release et autres lignes conservées ; GPUenpause.

**Retours magie/eau06/13/34/35** : [résultat et CLUA](batches/lot50-magic-water-production-20261108-v1/review-feedback-0634-20261108-v1/README.md), [planche50](http://127.0.0.1:8799/).06xBR4X/CPU-motion30 installé ;13WHIRLY corrigé accepté ;35SPSHADOW natif accepté.34invisible = cycle0frame19 entièrement transparent ; contrôleurs corrigéscycle1, cycle2/témoinRGBA disponibles, pauses intactes, durée12s.24936contrats passants, DLL/INI inchangés, GPUenpause. Production courantev4 ; autres QA/release inchangées.

**Retours magie/eau06/13/34/35/45 — 2026-11-08** : [résultat/CLUA](batches/lot50-magic-water-production-20261108-v1/review-feedback-20261108-v1/README.md), [planche50](http://127.0.0.1:8799/).06original natif ajouté ;13WHIRLY corrigé CPU installé (vert enfermé+franges/despill, canonique et normal), ancienHD conservé ;34/35masques noirs : diagnostics rouges décalés,35agrandi4×diagnostic seulement.45WTRBODY2 accepté explicitement sans carte native confirmée ; sélectionxBR2/Apollo30, aucune QA map déduite. Production courantev3 ; autres QA/release inchangées, GPUenpause.

**Magie/eau50 installé pour test2026-11-08** : [50CLUA](installations/magic-water50-20261108-v1/CLUA.md), [6comparaisons](installations/magic-water50-20261108-v1/CLUA-comparaisons.md), [reçu](installations/magic-water50-20261108-v1/transaction.json).44productions x4/30FPS +6masques natifs préservés ;733ressources/72014backings,638anciennes/66392préservées ;23712contrats natifs passent candidat+installé, metadata30057134<32Mio.45lignes installation seules (44sources+aliasSP_DEMGT), QA/release inchangées. SPBASEWT/SPENTAXI alpha transparent installé ; test principal20 = SPCSPRAI SeedVR viaaliasM3SPCS, canoniqueSPCSPRAI reste xBR pour comparaison. Acceptation future : suivre provenance installée exacte, pas les anciens parents des2alphas. GPU en pause, aucun nouveau GPU à l’installation.

**Lot magie/eau — comparaisons3, GPU en pause après test ciblé** : [planche50](http://127.0.0.1:8799/).SPBASEWT/SPENTAXI : alpha-flux progressif vs natif ; SPCSPRAI : SeedVR7B/LAB/Apollo30 vs xBR. Menus de versions sur3cartes ; tests seuls, production/QA/install/release inchangées. Nouveau GPU uniquement si nouvelle demande ; modèles déchargés après ce test,30.04Gio libres. Résultats `batches/lot50-magic-water-production-20261108-v1/three-tests-review.json`.

**Pack magie/eau courant v2 — GPU en pause utilisateur** : [résultat](batches/lot50-magic-water-production-20261108-v1/README.md), [planche50](http://127.0.0.1:8799/).36SeedVR7B,8xBR (dont repli WTRBODY2 fidèle),6masques natifs ;44productions30FPS/5460phases/140profils,10920contrats natifs passants. Source30FPS = cible sur base15FPS de compatibilité ; pas de mesure ingame. Aucun nouveau GPU avant signal explicite ; modèles déchargés,30.04Gio libres sur31.82. QA utilisateur en attente ; aucune installation/release.

**Pack magie/eau traité2026-11-08** : [production](batches/lot50-magic-water-production-20261108-v1/README.md), [planche50](http://127.0.0.1:8799/).37SeedVR7B/LAB,6xBR4X,1BUBLES xBR2blend ;6masques natifs conservés.44productions Apollo30,5460phases/140profils,10920contrats natifs passants. TRBLOBA/BB repli SeedVR exécuté après diagnostic de réemploi. QA utilisateur en attente, aucune installation/release.

**Plan courant v2 — priorité SeedVR, correction utilisateur2026-11-08** : [formules50](batches/lot50-magic-water-recipes-20261108-v2/README.md), [planche](http://127.0.0.1:8798/).35SeedVR7B/LAB,6xBR minuscules,1palette BUBLES xBR,2réemplois spatiaux SeedVR,6masques natifs ; Apollo30 prévu horsnatifs. Remplace la répartition trop prudente du planv1. Aucune nouvelle inférence/installation/QA.

**Formules prochain lot50 — 2026-11-08** : [affectations et paramètres](batches/lot50-magic-water-recipes-20261108-v1/README.md), `recipes.json`, [planche annotée](http://127.0.0.1:8798/). 4SeedVR7B/LAB,5ReboutCX,32xBR propres,1palette xBR,2réemplois spatiaux à vérifier,6masques natifs. Apollo30 prévu hors6natifs ; source15FPS souvent hypothèse de compatibilité. WHIRLY vert indexé ; variantes de flux lumineuses avec témoin natif ; aucune production/installation/QA lancée.

**Correction du prochain lot50 — réemploi inter-domaines 2026-11-08** : [audit et décisions](research/next50-reuse-audit-20261108-v1/README.md), [planche annotée](http://127.0.0.1:8798/). 41 candidats avec source propre (WTRBODY2 distinct de WTRBODY1 accepté), 3 adaptations/réemplois à étudier (BUBLES, TRBLOBA/BB), 6 masques propriétaires natifs exclus des jobs IA (SHAREAB, SPSDIMSP, SPSDRABU, SPSDRAE2, SPSHADOW, TRAVELB). Le filtre initial « not-started / BAM distinct » ne suffisait pas ; aucun nouveau traitement, suivi de domaine, QA, installation ou release modifié.

**Prochain lot50 préparé2026-11-08** : [magie/ombres/eau/toiles](batches/lot50-magic-water-proposal-20261108-v1/README.md), [planche native animée](http://127.0.0.1:8798/).50visuels distincts/51RESREF avec aliasSP_DEMGT,1402records/86cycles animables ; sources non commencées, aucun traitement/installation lancé.5alphas gradués à préserver,1fond vertWHIRLY à résoudre lors de la production.

**50/50 acceptés ingame2026-11-08** : [décision et versions finales](batches/lot50-accepted-20261108-v1/README.md), [50CLUA validées](batches/lot50-accepted-20261108-v1/CLUA.md).25SeedVR7B/25xBR4X,Apollo30,7noirs transparents finaux inclus ;50QA/50sélections,100liaisons runtime exactes.638RESREF/66392backings installés ;5164phases/150profils. Installation/release et444autres lignes préservées ; aucune mesure fine de cadence ingame ni test individuel des150profils déduit.

**Lot50 installé pour test2026-11-08** : [reçu](installations/lot50-current-20261108-v1/README.md), [50CLUA Z50T01..50](installations/lot50-current-20261108-v1/CLUA.md), [150profils](installations/lot50-current-20261108-v1/CLUA-tous-profils.md).25SeedVR/25xBR,Apollo30 +7noirs transparents ;638RESREF/66392backings,538anciens/62500préservés.20656nouveaux contrats natifs passent candidat+installé, métadonnées28166226<32Mio ; DLL/INI/personnages/cartes conservés.50colonnes installation actualisées seulement ; QA ingame50 en attente, aucune release modifiée.

**Correction2026-11-08 : noir transparent29/31/35/36/41/42/50**,1340phases/22profils,2680contrats natifs ;7nouveaux runs/packs, RGB prémultipliés exacts, alpha progressif ; vapeur STEAM1/4 comprise. [Autorité50 courante et résultat](batches/lot50-black-transparent-20261108-v1/README.md), [planche corrigée](http://127.0.0.1:8797/revisions/black-transparent-20261108-v1/index.html?v=alpha7).43autres productions conservées, QA/install/release indépendantes.

**Production2026-11-08 :50/50 effets x4/Apollo30**,25SeedVR7B+25xBR après inspection des petits motifs ;5164phases/150profils,10328contrats lecteur natif passants. [Résultat et packs courants](batches/lot50-seedvr7b-apollo30-20261108-v1/README.md), [planche50](http://127.0.0.1:8797/).3masques verts dérivés, pauses/ancrages conservés ; versions SeedVR accessibles. QA utilisateur en attente ; aucun effet installé, aucune release modifiée.

Suivi rapproché2026-10-28 : [18réemplois techniquement vérifiés](index/reconciliations/reuse18-20261028-v1.json), installés ; QA/release indépendantes. Reste165RESREF/162productions visuelles distinctes dans l'inventaire élargi.

**Réemplois installés2026-10-28** : [9alias effects+5ponts animations→effects,4alias déjà présents rapprochés](installations/reuse18-20261028-v1/README.md). Zéro inférence/interpolation nouvelle ;18lignes de suivi,descripteurs de réemploi explicites,QA/release inchangées.537RESREF/62099backings,139748contrats natifs ;522anciens blocs/59699backings préservés. [14CLUA](installations/reuse18-20261028-v1/CLUA.md).165entrées non commencées/162productions visuelles distinctes dans l'inventaire élargi ; [audit183 historique](research/remaining183-audit-20261028-v1/README.md). Manifest actif `3477E7211680CF1CF7F067A471A003EBC0A2ECAA4C994136ED257A3AA59A872A` ; metadata26692163<32Mio,DLL/INI/cartes/personnages préservés. Nouvelles liaisons VVC en attente de test visuel.

Reprise courante : [nuées « Référence appréciée »0.60 acceptées ingame](batches/insectes-continu-accepted-20261027-v1/README.md) —2026-10-27 ; [4CLUA](batches/insectes-continu-accepted-20261027-v1/CLUA.md).

**Nuées : contour continu0.60 accepté ingame** — `batches/insectes-continu-accepted-20261027-v1/{acceptance,verification,production}.json`.3sources SPINSECT/SPIPLAAI/SPIPLAUI +alias SPIPLARI,3nouveaux runs/packs scellés et3décisions QA/sélections ;7liaisons runtime exactes,392phases/8profils,196phases bouclées du choix.847fichiers installés vérifiés, anciens runs/QA conservés ; aucune écriture ingame ni acceptation du lot31 déduite. INSEC1..4 utilisent l'alpha normal par références BAM seules.522RESREF/59699backings,515autres ressources/58869backings préservés ;133160contrats vérifiés à l'installation, metadata25914784octets<32Mio ; DLL/INI/personnages conservés. Manifest actif `33EABE45E817E000E33BA9A96DD0B758E356FC1DAEC79BBF548774E669C60316`. Source = `SeedVR7B x4 + Apollo30` hérités, contours continus0.60 avant mélange temporel,0inférence nouvelle. Installation et release indépendantes/conservées. [CLUA ZINS01..04](batches/insectes-continu-accepted-20261027-v1/CLUA.md).

**31effets installés /99palettes** — `installations/lot31-latest-20261019-v1/{installation,transaction,scope-verification}.json`.39contextes de la dernière révision xBR/alpha natif+noir neutre,60autres du comparatif corrigé ;9968phases/658profils exacts.01..06 masques natifs sans retouche ;12/20 pauses natives,30interpolation et22/27transparence conservés.134ownersPRO routés par palette,113références BAM seules modifiées ; [99CLUA palettes](installations/lot31-latest-20261019-v1/CLUA-PALETTES.md), [658profils](installations/lot31-latest-20261019-v1/CLUA-ALL-PROFILES.md).520RESREF/59377backings ;322anciennes ressources/43357backings préservés.132504contrats passent candidat+installé, métadonnées25811754octets<32Mio ; DLL/INI/personnages inchangés. Manifest `46690D937B43930DEA7C615FAC6CC1CDBDE1CAF0A4C909BAF24AB240151EA12A`. Installation seule actualisée pour31lignes ; pointeurs de production parents inchangés, pixels corrigés liés par `selections.json`/`selected_preview`. QA/release non déduites.

**Dernière révision :8effets/39palettes** — [résultat](batches/lot31-xbr-nativealpha-black-20261019-v1/README.md), [planche animée](http://127.0.0.1:8794/revisions/xbr-nativealpha-20261019-v1/index.html?v=xbr-native1).01..06 xBR4X avec alpha natif sans retouche ;22/27 noir/quasi-noir convertis en transparence, signal additif conservé exactement.39contextes/4704phases vérifiés, durées/ancrages conservés. Les huit cartes affichent4versions, dont les essais précédents ;31cartes/99palettes/658profils au total. Aucun état de production/QA/install/release changé par cet essai.

**Correctifs27effets /95palettes** — [résultat et méthode](batches/lot31-corrections-preview-20261018-v1/README.md), [comparatif vanilla/avant/après8794](http://127.0.0.1:8794/?v=corrections31). ReboutCX x4 sur10effets ; masques Bézier SPDEATH3 +fondu alpha sur24, réduit sur traits fins ; chronologie native12/20/30 corrigée, pauses invisibles conservées ; noir transparent12/14/20 sans perte de flux lumineux au-delà d'un octet.99contextes/9968phases/658profils vérifiés, RGB des lissages seuls conservé.24/25/28/29 inchangés. Essai autonome : aperçu avec zoom/alpha/profils/palettes, aucune installation/QA/autorité de production/release modifiée. Base15FPS héritée, pas de mesure ingame supplémentaire.

**31/31 projectiles, manifestations et contrôle produits** — [résultat et suivi](batches/lot31-projectiles-7b-apollo30-20261018-v1/README.md), [galerie31/99palettes](http://127.0.0.1:8793/?v=complete31). SeedVR7B x4/LAB+Apollo30 :9968phases/658profils, durées natives conservées, alpha normal/prémultiplié séparés, aucun retrait.99contextes natifs réalisés avant inférence/vérifiés ;15BAM recolorés, sources/carriers indexés intacts.309productions cumulées ; QA/installation/release indépendantes. [Proposition source](batches/lot31-projectiles-control-proposal-20261018-v1/README.md). Dispatch des palettes par owner à intégrer avant essai ingame.

**33/33 effets acceptés ingame** : [décision et sélections finales](batches/lot33-impacts-accepted-20261018-v1/README.md), [33CLUA validées](batches/lot33-impacts-accepted-20261018-v1/CLUA.md).32productions initiales +SPDEATH3 Bézier/alpha continu/fondu sigma4 ; SeedVR7B x4/Apollo30/NEAREST, doublons retirés avec durées natives conservées.33décisions QA/33sélections,69RESREF liés (alias et compagnons droits),278productions cumulées. Contrat actif322RESREF/43357backings, manifest `DCE23D121BBA6060B023A8A72A6EBF6A2C055C33B936538DB00917FEE4C86F1C` ; précédentes QA/installation/release conservées. Pas de mesure instrumentée de cadence/coverage natif supplémentaire déduite.

Dernier correctif installé et inclus dans l'acceptation33 : [SPDEATH3 Bézier +fondu sigma4](installations/spdeath3-bezier-soft4-20261018-v1/README.md) ;124phases exactes du comparatif choisi, marge runtime adaptée sans déplacement monde/durée. Seuls SPDEATH3/X33N33 modifiés,320autres ressources préservées ;92632contrats passent à l'installation. [CLUA inchangéeZ33T33](installations/spdeath3-bezier-soft4-20261018-v1/CLUA.md). DLL/INI/personnages inchangés ; release indépendante.

Production initiale du lot accepté : [impacts natifs7B x4/Apollo30](batches/lot33-native-impacts-7b-apollo30-20261017-v1/README.md),33assets/36RESREF,5244phases/182profils ; doublons retirés avec durée des cycles conservée, alpha fin préservé. [Galerie initiale8789](http://127.0.0.1:8789/?v=complete33), [proposition/source](batches/lot33-elemental-impacts-proposal-20261017-v1/README.md), [planche native](batches/lot33-elemental-impacts-proposal-20261017-v1/preview/native.png). SPDEATH3 final remplacé par le dérivé sigma4 ci-dessus ; base15FPS de compatibilité, palette source sans tint moteur dans ces aperçus historiques.

[Audit transparence33 avant installation](research/lot33-transparency-20261017-v1/REPORT.md) :5244couples RGBA vérifiés, aucun alpha palette gradué perdu ;20sources contiennent du noir/presque noir opaque, neutralité dépendante du mélange natif. Ne pas forcer alpha normal ni supprimer le noir globalement. Mélange réel et substitution des owners natifs encore non observés ; aucune garantie ingame déduite des exports.

Base d'installation du lot33 : [reçu et limites](installations/lot33-native-impacts-20261018-v1/README.md), [33CLUA](installations/lot33-native-impacts-20261018-v1/CLUA.md), [182profils](installations/lot33-native-impacts-20261018-v1/CLUA-tous-profils.md), [comparaison normal/lumineux](installations/lot33-native-impacts-20261018-v1/CLUA-transparence.md).322RESREF/43355backings alors installés, avant correctif SPDEATH3 ; anciens253/32927 conservés.92632contrats passent candidat+installé. [Acceptation ingame ultérieure33](batches/lot33-impacts-accepted-20261018-v1/acceptance.json) ; aucune trace instrumentée des chemins natifs directs supplémentaire déduite.

**26/26 acceptés ingame** : [décision et sélections finales](batches/lot26-accepted-20261017-v1/README.md). SeedVR7B x4/Apollo30 : huit masques SDF sans retrait, OHRFEAR visage corrigé,17autres v2 conservés ; alpha normal séparé du mode lumineux. [26CLUA validées](batches/lot26-accepted-20261017-v1/CLUA.md),09/26avec décalage.

Installation précédente acceptée du lot26 : [trou central OHRFEAR12 comblé +tests09/26 décalés](installations/lot26-face-visibility-20261017-v1/README.md). OHRFEAR seul dérivé des18v2 ;252autres ressources/registre/DLL/INI/personnages inchangés lors de cette opération.09/26visibles avec Z26V09/Z26V26 selon utilisateur ;12corrigé et lot complet validé. Les reçus historiques restent immuables ; [acceptation](batches/lot26-accepted-20261017-v1/acceptance.json).

Base d’installation du lot26 : [SDF sans retrait](installations/lot26-sdf-no-inset-20261017-v1/README.md),245productions/253RESREF runtime ;225anciennes ressources/30229backings préservés. Métadonnées17224952octets, seul budget INI16→32Mio ; DLL et profil personnages inchangés.70888contrats natifs passent candidat+installation. [60profils](installations/lot26-sdf-no-inset-20261017-v1/CLUA-tous-profils.md). Comparatif retenu : [SDF Ankheg8787](batches/lot8-sdf-ankheg-preview-20261017-v1/README.md) ; essai retrait1/2px non retenu.

## Portée et autorités

Un asset de production est un BAM visuel : `effects:bam:<RESREF>`. Les VVC/VEF restent des contrôleurs et consommateurs ; un BAM partagé n'est traité qu'une fois.

Affichage par défaut des effets x4 (demande utilisateur 2026-10-13) : **NEAREST** min/mag,
niveau 0 seul, sur texture directe et sortie du masquage décor. Défaut du chargeur natif,
indépendant de la recette 3B/7B et du pack ; aucune activation INI nécessaire.
Personnages : conserver [`NearestRGB-SilhouetteAlphaAA`](../sprite/DISPLAY_DEFAULT.md).
Base précédente conservée : [`lot58-7b-x4-nearest30-20261017-v1`](installations/lot58-7b-x4-nearest30-20261017-v1/installation.json), puis [delta alpha](installations/cloud-palettealpha-20261017-v1/installation.json), 225RESREF ; [acceptation ingame58 +4variantes normales +correctif moteur](batches/lot58-accepted-20261017-v1/acceptance.json).
219 assets :161 précédents conservés +58 nouveaux SeedVR7B x4/NEAREST/Apollo30 ;221 RESREF runtime dont2 alias RGB droit pour consommateurs VVC non-Blended. DLL streaming, INI et profil personnages identiques par SHA256 ; métadonnées15470842octets sous16Mio. 157carriers BAM ;397VVC de test isolés +2références BAM de contrôleurs normaux adaptées. 59264résolutions natives toutes phases/modes vérifiées sur candidat et installation ; copie/sauvegarde/cibles hashées par la transaction. **58/58 acceptés explicitement le2026-10-17**, sélections et décisions QA enregistrées. Cadence native PRO15FPS par défaut de compatibilité ; validation visuelle distincte d’une mesure instrumentée. Release indépendante. [CLUA58](installations/lot58-7b-x4-nearest30-20261017-v1/CLUA.md), [397profils](installations/lot58-7b-x4-nearest30-20261017-v1/CLUA-tous-profils.md), [recette](../pipeline/recipes/effects-lot58-install-20261017-v1/README.md).

Renderer courant après cette installation : [`correctif bandes blanches / état GL post-flush`](../engine/InfinityEngine-Enhancer/installations/effects-gl-flush-state-20261017-v1/README.md), DLL seule remplacée2026-10-17, INI et pack actifs inchangés. Régression WGL : blanc avant/rouge attendu après, LRU/libération/réduction mémoire passent ;720images et59264contrats catalogue vérifiés. Correctif validé ingame explicitement le2026-10-17 ; [décision liée à la DLL installée](batches/lot58-accepted-20261017-v1/acceptance.json).

Correctif actif suivant : [`alpha natif des4nuages en VVC normal`](installations/cloud-palettealpha-20261017-v1/README.md), installé2026-10-17.3064phases RGB conservées, alpha palette restauré ;4alias normaux ajoutés,46VVC Z58 reroutés, mêmes commandes. Les221ressources d'origine des sorts restent identiques ; runtime225RESREF,65392contrats natifs vérifiés, métadonnées16351068octets sous16Mio ; DLL/INI inchangés. Quatre variantes normales validées ingame explicitement le2026-10-17 ; runs/manifestes/routage liés à la [décision finale](batches/lot58-accepted-20261017-v1/acceptance.json).

Installation précédente : [`lot64-7b-x4-nearest30-20261015-v1`](installations/lot64-7b-x4-nearest30-20261015-v1/installation.json).
161 ressources : 97 précédentes (RGBA/cycles identiques) +64 nouveaux effets7B x4/NEAREST/Apollo30 ; 226cycles natifs,228profils de ce lot. Taille monde/durée natives conservées ; 97carriers BAM (33anciens+64nouveaux), aucun VVC modifié.
Registrev3 : variantes ponctuelles SPFLESHS/SPMETSWA routées depuis l'owner natif ; CPU8Gio pour8208516864octets, GPU64. 33548contrats natifs toutes phases/modes sur candidat puis installation ; personnages NearestRGB-SilhouetteAlphaAA identiques par SHA256. Correction d'arrondi des seuils au rafraîchissement, essais30/60/120Hz et pause/reprise ; QA ingame64 acceptée explicitement le2026-10-15 ([décision](batches/lot64-accepted-20261015-v1/acceptance.json)) ; mesure fine de cadence réelle distincte, non déduite de la validation visuelle. [Recette](../pipeline/recipes/effects-lot64-install-20261015-v1/README.md), [CLUA et variantes](installations/lot64-7b-x4-nearest30-20261015-v1/CLUA.md).

Installation précédente du lot33 :
[`lot33-retimed-7b-x4-nearest-20261014-v2`](installations/lot33-retimed-7b-x4-nearest-20261014-v2/installation.json).
97 effets : 64 précédents byte-identiques +33 en7B x4/NEAREST/Apollo30 retimé ; 2202images RGB/RGBA distinctes, zéro doublon, durées natives conservées. SPSUMP128/128 sur64/15s.
Recette : [`lot33-retimed`](../pipeline/recipes/effects-lot33-retimed-20261014-v2/README.md) ; 33BAM runtime avec padding transparent, pixels/ancrage monde natifs préservés ; reconnaissance RESREF insensible à la casse. 4974résolutions natives vérifiées sur candidat puis installation ; **33/33 acceptés explicitement par l'utilisateur le 2026-10-15**, [décisions et sélections exactes](batches/lot33-accepted-20261015-v1/acceptance.json).
Réserve runtime distincte : SPIMPFR mesure ~29.83–29.86 changements/s en moyenne, mais cadence irrégulière 50/16.7ms et phases initiales0–1 absentes ; images produites distinctes, aucun fallback observé. [Preuve et périmètre de l'acceptation](batches/lot33-accepted-20261015-v1/README.md). Lors de cette validation du lot33, scheduler inchangé ; correctif offline installé avec lot64 ci-dessus, nouvelle mesure ingame attendue.
Incident initial2026-10-14 : [`échec LoadArea/MinHook`](installations/lot33-seedvr7b-apollo30-nearest-20261014-v1/runtime-failure-20261014-v1/README.md).
RéparationMinHook : [`hooks-startup-repair`](../engine/InfinityEngine-Enhancer/installations/hooks-startup-repair-20261014-v1/README.md), tous hooks actifs et rendu x4 vérifié techniquement à23:05 ; retour visuel utilisateur : mosaïque initiale corrigée seulement après zoom.
Le [`rafraîchissement initial`](../engine/InfinityEngine-Enhancer/installations/map-first-frame-refresh-20261014-v1/README.md) corrige ensuite le cache automatiquement ; il ne suffisait pas à empêcher l'image initiale native.
Base du renderer courant : [`renderer-startup-barrier`](../engine/InfinityEngine-Enhancer/installations/renderer-startup-barrier-20261014-v1/verification-result.json), préservée dans la correctionretimed ci-dessus. Démarrage du host attendu jusqu'aux hooks/assets prêts ; premierLoadArea observé ensuite. Session23:22AR3000, zéroerreur ; utilisateur : affichage correct dès apparition sans zoom. NearestRGB-SilhouetteAlphaAA conservé octet pour octet ; aucune QA globale des33effets déduite de ce test.
Renderer diagnostique précédent, trace SPIMPFR conservée : [`SPIMPFR presentation trace`](../engine/InfinityEngine-Enhancer/installations/spimpfr-presentation-trace-20261015-v1/installation.json), DLL seule +INI identique. Capture ciblée après draw final/masquage et retour du swap ; QPC/phase/backing/pause/fallback, publication différée après disparition. Analyse : `python -B pipeline/recipes/spimpfr-presentation-trace-20261015-v1/analyze.py`. Scheduler, effets97/33BAM, cartes et shaders personnages inchangés.
Historique lot33 : plafond CPU4Gio ; installation lot64 ci-dessus portée à8Gio, cache GPU64 et profil personnages conservés.
Référence du filtre : [`effects-nearest-20261013-v1`](../engine/InfinityEngine-Enhancer/installations/effects-nearest-20261013-v1/result.json).

Lot54 accepté ingame en **3B x4 / Apollo30 / gauss1.2 / feather12 / nearest** :
[`acceptance.json`](batches/lot54-accepted-cleanup-20261013-v1/acceptance.json).
Installation 54x3B + 10 effets précédents conservés :
[`lot54-accepted-3b-nearest`](installations/lot54-accepted-3b-nearest-20261013-v1/result.json).
Essais 7B non retenus retirés ; métadonnées et comparatifs finaux conservés dans
[`lot54-accepted-cleanup`](batches/lot54-accepted-cleanup-20261013-v1/README.md).

Lot64 produit et accepté ingame en **7B x4 / NEAREST / Apollo30 par cycle** :
[`production et vérifications`](batches/lot64-seedvr7b-apollo30-strict-20261015-v3/production.json),
[`planche animée et choix des cycles`](batches/lot64-seedvr7b-apollo30-strict-20261015-v3/review/index.html).
Lot64 installé par le reçu actif ci-dessus ; 64/64 acceptés explicitement ([suivi](batches/lot64-accepted-20261015-v1/README.md)), sélections courantes enregistrées ; release indépendante, profil personnages préservé.

## Quotidien — minimum utile

```powershell
python -B pipeline/scripts/effect_tracking.py queue --limit 10
python -B pipeline/scripts/effect_workflow.py status --resref <BAM>
# Après QA utilisateur explicite du pack mono-BAM : une seule transaction.
python -B pipeline/scripts/effect_workflow.py accept --resref <BAM> --pack <pack> --decision "<décision utilisateur>" --date YYYY-MM-DD --run
```

- Lire la ligne de l'asset et la recette utile ; aucun parcours documentaire global.
- Producteurs : `--run --register` = produire puis enregistrer automatiquement le run réussi.
- `status`/`queue` lisent les index ; aucun hash global. `status --deep`/`check --resref <BAM>` sont des diagnostics facultatifs.
- Tags, priorités et limites techniques = aides ; aucun gate supplémentaire. Une recette compatible peut être réutilisée directement.
- Nouvelle tentative = pointeurs de production courants ; sélection acceptée et ancienne QA conservées.
- Acceptation = résultat exact, jamais installation/release implicite. Pas de retest d'une QA acquise à octets/contrat identiques.
- Après l'asset : arrêt. Composition globale uniquement en finalisation explicitement demandée.

| Fichier | Rôle | Édition |
|---|---|---|
| `index/manifest.json`, `resources.csv`, `dependencies.csv` | inventaire VVC/VEF et graphe de dépendances | généré |
| `index/bam-assets.csv` | inventaire unifié des BAM d'effet, provenance, consommateurs et source | généré |
| `index/work-items.csv`, `consumers.csv`, `source-work-plan.json` | géométrie/cycles, usages, coût x4, réutilisation ; aucun statut acquis | généré, refresh exceptionnel |
| `index/classification.json` | overrides facultatifs : recette, tags, priorité, usage, note | uniquement les exceptions utiles |
| `index/completion.json`, `completion-decisions/` | clôture du travail : acceptés + pas à traiter ; `effect_tracking.py queue` recalcule l’avancement courant | décision de périmètre explicite, indépendante de la QA et de la release |
| `index/processing.csv` | derniers essais spatiaux/temporels ; références indépendantes QA/installation/release | commandes verrouillées |
| `index/selections/<RESREF>.json` | résultat retenu exact, source, run, pack, alpha/géométrie et QA hashés | `accept`, transaction récupérable |
| `index/qa-decisions/<RESREF>/*.json` | décisions QA ingame explicites et preuves hashées | immuable |

`bam-assets.csv` inclut les BAM directement référencés par VVC/VEF, les BAM référencés directement par un PRO et les BAM des BIF dédiées effets. Les BAM partagés avec les projectiles restent des assets `effects`; leurs consommateurs PRO sont listés, sans duplication sous `projectiles/`. `origin=projectile-member` désigne un BAM connu uniquement par un PRO.

## Layout

```text
effects/
  index/qa-decisions/<RESREF>/*.json # décision QA ingame immuable
  index/selections/<RESREF>.json   # sélection courante, distincte des essais
  source/{vvc,vef}/                 # contrôleurs stock extraits
  runtime-geometry/<RESREF>-vN.json # mesures runtime liées au hash du BAM
  ressources/<RESREF>/
    source.bam                       # BAM stock unique, ignoré Git
    runs/<run-id>/
      run.json                       # docs/workspace-run.schema.json
      00-frames-x1/                  # optionnel
      01-spatial-x4/                 # run spatial
      02-interpolation/              # seulement dans un run dérivé
    packs/<pack-id>/                 # nouveau pack mono-BAM immuable ; --output explicite
```

Créer un run directement sous le BAM concerné. Aucun nouveau run sous `effects/runs/`. Un run d'interpolation est distinct, scellé et porte son run spatial parent dans `provenance.parents`. Ne pas créer de répertoires permanents `x4/` ou `interpolation/` hors d'un run. Ne jamais modifier un run scellé.

## Workflow de production

La voie quotidienne suit [`../docs/PRODUCTION_RAPIDE.md`](../docs/PRODUCTION_RAPIDE.md) : le pack
mono-BAM accepté est l'unité finale ; les packs cumulatifs et projections sont différés.

`pipeline/scripts/effect_workflow.py` ne génère pas d'image. Il contrôle l'autorité et les descripteurs scellés ; le producteur écrit les fichiers du run avant son enregistrement.

| Étape | `pipeline.id` imposé | Entrée et lineage requis | Écriture autorité |
|---|---|---|---|
| spatial | `effects.spatial-x4.v1` | une preuve `source-bam` vers `source.bam`, hashée comme `bam-assets.csv` | `spatial_run`, `spatial_state=produced` |
| interpolation | `effects.interpolation-30fps.v1` | parent unique = `spatial_run`; preuve `parent-spatial-output` égale à une sortie parent | `interpolation_run`, `interpolation_state=produced` |

```powershell
# Prépare seulement l'identifiant, sans écrire.
python pipeline/scripts/effect_workflow.py new-run --resref <RESREF> --stage spatial --recipe <recipe>

# Réserve explicitement l'identifiant ; le producteur crée ensuite runs/<run-id>/run.json.
python pipeline/scripts/effect_workflow.py new-run --resref <RESREF> --stage spatial --recipe <recipe> --run

# Vérifie hash, tailles, source et lineage. Sans --run, aucune autorité n'est modifiée.
python pipeline/scripts/effect_workflow.py register-run --resref <RESREF> --stage spatial --run-id <run-id>
python pipeline/scripts/effect_workflow.py register-run --resref <RESREF> --stage spatial --run-id <run-id> --run
python pipeline/scripts/effect_workflow.py check --resref <RESREF>
```

`new-run`/`register-run` ne sélectionnent aucun résultat et ne déclarent aucune QA.
`accept` lie une décision utilisateur explicite aux octets du pack, puis écrit QA immuable,
sélection et CSV dans une transaction. `--qa-evidence <ancienne-décision.json>` réutilise une QA
existante sans la réécrire. `--native --decision "..." --date ...` enregistre une conservation native
explicite, distincte d'un blocage. Aucun de ces chemins n'installe ni n'approuve une release.

Verrou OS partagé par workflow, synchronisation et classification ; une panne libère le verrou.
La prochaine écriture termine un commit interrompu ; une modification extérieure divergente est
préservée et signalée. Lecture pendant un commit interrompu : `recover --run`. Aucun journal à
renseigner à la main.

## Producteur spatial

`run_effect_spatial.py` crée uniquement un run spatial mono-BAM ; il ne choisit aucun asset par défaut. Le workflow SeedVR doit être un fichier du workspace et reste hashé dans `recipe.json`.

```powershell
# Plan sans écriture ni appel ComfyUI.
python pipeline/scripts/run_effect_spatial.py --resref <RESREF> --workflow <workflow.json> --recipe-id <recipe>

# Production explicite, puis enregistrement distinct après revue du run.
python pipeline/scripts/run_effect_spatial.py --resref <RESREF> --workflow <workflow.json> --recipe-id <recipe> --run --register
```

Le producteur écrit `00-frames-x1/`, `01-spatial-x4/`, `recipe.json` et `run.json` sous le run réservé.
Source/alpha conservés ; aucun run scellé modifié. Sans `--register`, le CSV reste inchangé.
`run_effect_interpolation.py` propose aussi `--run --register` ; le parent spatial reste obligatoire.

Effets one-shot à 15 FPS :

```powershell
python pipeline/scripts/run_effect_interpolation.py --resref <RESREF> --spatial-run <run-spatial> --recipe-id apollo8-rgb-left-alpha-one-shot-dedup --native-fps 15 --target-fps 30 --one-shot --alpha-phase left --deduplicate --run --register
```

`--one-shot` maintient la dernière pose au lieu de relier fin→début. Alpha `left` = masque du slot
natif courant ; RGB des phases natives repris exactement du spatial. `--deduplicate` partage les
PNG/RGBA identiques sans raccourcir la timeline ; une pause native peut donc référencer un seul
fichier vide. `duplicate_audit` compare les pixels RGBA ancrés, ignore le RGB sous alpha nul et
refuse de sceller ce mode si des phases lumineuses sont identiques sans origine native démontrée.
Les pauses et sous-séquences natives répétées restent exactes (`native_repeat_duplicates`),
ainsi que la dernière pose one-shot ; `unexpected_visible_duplicates` doit rester vide.
**Ce mode n'assure pas l'absence de doublons visibles.** Demande2026-10-14 sans doublons à durée constante : retirer les poses répétées avant Apollo et étaler les poses distinctes sur toutes les phases, sans maintien final ; exemple exécutable et contrôle RGB strict dans la [recette retimed](../pipeline/recipes/effects-lot33-retimed-20261014-v2/README.md).

Adoucissement léger après interpolation :

```powershell
python pipeline/scripts/run_effect_visual_treatment.py --resref <RESREF> --interpolation-run <run-30fps> --run-id <nouveau-run> --sigma-x4 0.6 --inner-feather-x4 4 --run --register
```

Nouveau run lié au manifeste temporel source ; géométrie/timing identiques, 0 doublon lumineux
inattendu ; répétitions natives démontrées héritées du parent.
RGB de sortie **prémultiplié** pour `Blended` : ne pas prémultiplier une seconde fois au pack.
Une preview sur noir affiche directement le RGB de ces frames ; un composite RGBA standard
multiplierait leur alpha une seconde fois.

Pack 30 FPS : `build_effect_runtime_pack.py --deduplicate` conserve toutes les phases et tous les
slots natifs, mais partage les backings RGBA/géométrie/ancre identiques ; le registre v2 accepte
ces références répétées. Installation ciblée : packs mono-BAM + snapshot du pack actif sous
`effects/installations/<id>/`; candidat = DLL/INI actifs inchangés + pack composé. Installer avec
`engine/InfinityEngine-Enhancer/source-patchee/tools/install_renderer_candidate.py`, puis vérifier
son reçu et enregistrer uniquement les trois lignes concernées avec `effect_authority.guard/commit`.

## Initialisation / extraction

```powershell
python pipeline/scripts/build_graphics_inventory.py --extract-effects --run
python pipeline/scripts/sync_effect_processing.py
python pipeline/scripts/sync_effect_processing.py --run
python -B pipeline/scripts/effect_tracking.py refresh --run
```

La première commande régénère l'inventaire et extrait seulement les contrôleurs et BAM d'effets.
La synchronisation complète `processing.csv` sans changer un état existant.
`refresh` recalcule uniquement les vues techniques après changement d'inventaire/source ; pas pendant
chaque production. Sources comparées aux hashes ; pixels décodés en mémoire, aucune image générée.
La classification manuelle reste conservée.

Deux BAM stock absents restent `blocked`; ne pas créer de `source.bam` fictif.

## Suivi

`processing.csv` contient une ligne par `asset_key` de `bam-assets.csv` :

```text
asset_key,asset_directory,spatial_run,spatial_state,interpolation_run,
interpolation_state,selected_run,qa_state,qa_evidence,installation_state,
installation_receipt,release_state,release_candidate,notes
```

États de production : valeurs du contrat commun (`not-started`, `in-progress`, `produced`, `verified`, `rejected`, `blocked`, `not-applicable`). `qa=passed` exige un `selected_run` et une preuve. Installation et release restent des décisions séparées.

`qa=native` = décision native explicite, sélection hashée sans run x4. Source absente ≠ native accepté.
Les reçus du CSV décrivent l'installation enregistrée, pas une vérification actuelle du jeu.
`status.release.matches_current_selection` vérifie le lien vers le candidat existant ; une nouvelle
sélection n'hérite pas de son approbation. Autorité release : manifeste de candidats, puis `content.json`.

Tags combinables : `static`, `one-shot`, `loop`, `staged`, `directional`, `alpha`, `palette`, `unresolved`.
`alpha` signale un chemin Blended, sans déduire une recette émissive. `unresolved` : aucun owner
démontré dans VVC/VEF/PRO ; conserver l'asset. Les cycles ne démontrent pas un découpage spatial.
`usage=known` = référence trouvée, pas preuve de présence ingame ou de couverture runtime.
`native-shadow` reste natif ; les cadences PRO non déclarées restent à observer. Timings VEF bruts
conservés dans `consumers.csv.flags_json`, sans réécrire l'orchestration.

```powershell
# Facultatif ; aucun fichier manuel par asset.
python -B pipeline/scripts/effect_tracking.py classify --resref <BAM> --recipe <recette> --priority 20 --run
```

Réutilisation : source canonique/RGBA/ancre identiques ne suffisent pas ; conserver contexte modèle,
canevas, palette, alpha et contrat runtime. `reuse_animation` indique une source identique ; jamais
transférer automatiquement un masque WED, un déplacement local ou sa QA.

Initialisation 2026-10-12 : 494 identités, 492 sources, 478 contenus canoniques ; 19 418 frames,
17 241 contenus RGBA/géométrie uniques ; 296 mono-cycles, 196 multicycles, 17 statiques,
23 avec cycle vide. Trois sélections importées depuis les QA existantes ; aucune nouvelle QA.
Deux références locales de candidat corrigées depuis les approbations existantes ; release inchangée.

## Gate runtime

`EffectAnimations-X4.registry` couvre les BAM de projectile via `CProjectileBAM` et
les BAM VVC/VEF via `CVEFVidCell`. Les deux owner scopes convergent uniquement sur
le `CInfinity::FXRender` final : resref/cycle/dimensions exacts, géométrie x1,
backing x4, fallback BAM natif à toute divergence. Le registre v1 conserve la
cadence BAM native ; le v2 ajoute une timeline QPC pause-aware ancrée sur les slots
BAM pour les runs 30 FPS. Les adresses/offsets restent manifestés par build et
échouent fermés sur signature divergente.

Si la géométrie logique observée sur le `CInfinity::FXRender` final d'un owner scope
diffère des dimensions du BAM,
`build_effect_runtime_pack.py --runtime-geometry <preuve.json>` exige une mesure
pour chaque slot, applique un crop ou reframe validé autour de l'ancre BAM et inscrit
cette preuve dans le manifeste dérivé. Les tirages intermédiaires de
`FXRenderClippingPolys` restent natifs : les remplacer produirait deux couches
visibles. Une politique alpha asset-spécifique peut reconstruire un masque depuis le
RGB source, le RGB x4 produit (seuil ou rampe de luminance) ou la géométrie runtime,
puis prémultiplier le RGB pour les chemins `Blended`. Le run scellé reste inchangé ;
tout slot absent ou terminal conserve le fallback natif strict.

Vérifier seulement les risques nouveaux : ancrage, cycle/timing, alpha, palette,
partage ou owner non démontré. Les contrats déjà acquis restent utilisables.
Une production temporelle ou une installation ne vaut jamais QA ingame.

Limites connues, signalées par asset : interpolation mono-cycle/boucle fermée/ratio FPS entier ;
cycles vides refusés ; palettes runtime à démontrer ; versions v1/v2 non mélangées ; pack chargé
intégralement, 512 ressources/2 Gio RGBA (candidat lot54). Catalogue estimé ≈7,2 Gio x4 à cadence native : prévoir
chargement/cache bornés et timeline optionnelle par cycle pour l'intégration complète. Ces évolutions
moteur restent séparées de la mise en place du suivi. Candidat lot54 (2026-10-13) : limite RGBA
portée de 512 Mio à 2 Gio, 512 ressources ; chargement natif du pack composé vérifié avant installation.

## Packs cumulatifs — finalisation

Produire un pack immuable par BAM. Composer un nouveau pack cumulatif seulement pour une
finalisation ou un essai cumulatif explicitement demandé, sans relancer extraction, upscale ou
interpolation :

```powershell
python pipeline/scripts/compose_effect_runtime_packs.py `
  --pack <pack-cumulatif-précédent> `
  --pack <nouveau-pack-mono-resref> `
  --output <nouveau-pack-cumulatif>
# Après contrôle du plan : même commande avec --run.
```

Contraintes : packs plats complets, resrefs uniques, même version de registre.
Ne pas mélanger v1 natif et v2 30 FPS ; un lot 30 FPS reste entièrement v2. Le
manifeste composé garde les ressources, frames, hashes et packs sources. Le pack
précédent reste immuable et installable.
