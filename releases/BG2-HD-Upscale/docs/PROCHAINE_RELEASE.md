# Prochaine release · bêta.2 r14 x2 splash

- Parent local : [r13 x2 splash](../manifests/local-archive-beta.2-r13-area-animations-x2-splash.json), `AA694B88…`. [Projection r14 vérifiée](../manifests/beta.2-r14-projection-candidate.json). [Archive locale r14](../manifests/local-archive-beta.2-r14-area-animations-x2-splash.json) produite, Phase 6B réussie, SHA `9F6027C6…`, 19 301 563 865 o. Publication et cycle Steam du paquet en attente.
- Générateur : `python -B releases/BG2-HD-Upscale/tools/prepare_beta2_r14_area_x2.py` (`--plan`, `--verify <zip>`). Ne pas réutiliser les anciens plans de catalogue `04EF48D5…`.

## Nouveautés r14 validées sur Steam dev

| Domaine | Contenu | Source / preuve |
|---|---|---|
| Créatures (4200) | 331/331 animations HD ×2, 30 i/s, xBR ; recalage des poses natives, suppression pixels clairs et scintillement, palettes/équipements, corrections des ombres et transparences. Exception CHWRAITH : cadence native. | [QA V2 complète](../../../sprite/QA_CLUA_R13_V2.md) · [candidat v2](../manifests/creature-sprites-30fps-release-candidate-v2.json) |
| Créatures multiparties | Passes FX natives, marges de texels voisins, maintien HD au changement de pose, masques alpha internes. Ombres entre membres des 9 dragons et entre jambes des 6 PNJ assis conservées. | [QA V2](../../../sprite/QA_CLUA_R13_V2.md) · [diagnostic historique](../../../pipeline/PROBLEMES_A_RESOUDRE.md#sprite-multipart-001--tuiles-vanilla-sur-les-créatures-découpées) |
| Palettes et équipement | Routage boucliers WQS, Burning Man MFIE, Efreeti et six banques G2 ; 14 retours vanilla corrigés ; correctifs catalogue/générateur. | [QA V2](../../../sprite/QA_CLUA_R13_V2.md) |
| Objets au sol (4320) | 67 assets xBR lissés hérités ; clipping vanilla corrigé globalement par la DLL v16. | [v16](../../../docs/measurements/ground-clip-v16-20261218/README.md) |
| Effets de mort (4100) | Rendu HD des particules SPBLOOD/SPCHUNKS, palettes et préchargement. Contours Bézier SPBLOOD et X33N31 ; 6 fichiers d'index/stockage remplacés, registre/dictionnaire conservés. SPBLOOD accepté en jeu, compagnon et SPCHUNKS contrôlés techniquement. | [v17](../../../docs/measurements/death-particles-path-20261219-v1/README.md) · [QA contours](../../../effects/batches/spblood-bezier-20261219-v1/README.md) · [candidat](../manifests/spblood-bezier-release-candidate.json) |

- Catalogue final `C2A3F9440FBC3BCF44254DED1226BE084E41B92E1EE4FCD97FF3A967364783D1` ; 13 378 feuilles / 63 869 routes ; source figée `release-inputs/creature-sprites-30fps-20261219-v1/`, [inventaire SHA-256](../manifests/sprite-inventories/creature-sprites-30fps-C2A3F9440FBC3BCF.json). 1 600 feuilles ajoutées, 2 552 obsolètes retirées, 840 routes ajoutées, 5 237 modifiées / 0 retirée ; aucune CRE témoin QA distribuée.
- DLL MPFIX v19 `704C7C51EE549FA61540879551C2CB84E6391EEF010E3D8AF60261BDF90116F3`, entrée `release-inputs/renderer/beta.2-r14-mpfix-v19/`. Registre eau r10 conservé, header `7D2B9FEC…`. Restauration Steam dev v18 documentée dans QA V2.
- Projection : 1 607 fichiers payload modifiés/ajoutés, 13 métadonnées, 24 076 membres ZIP finaux ; TP2, contenu, compatibilité/refresh 4200 et 4100, renderer bundle, plan carte et rapporteur alignés.

## Livré dans le parent r13 et hérité

- r13 : choix agrandissement / 30 i/s séparés dans l'installeur et les options BG2 HD ; dépendance de l'interpolation à l'agrandissement ; plein écran sur profil neuf, profil existant conservé ; refonte options, boutons/polices chinois/coréen/russe/ukrainien, sélecteur aligné.
- r12 : splash durci Defender, journal InfinityLoader, icônes Windows posées par DLL.
- r11 : objets au sol xBR lissés, masques d'occlusion WED lissés, progression de réparation et accès au journal.
- r10 : boutons HD, marqueurs carte, pause animée, coches options ; réglages eau Route 2 et retouches AR0603, AR1401, AR5204.
- r9/r6/r5 : correctifs WeiDU AR0606/AR1607/AR2102/AR2804, libdeflate PVRZ, curseur main du rapporteur, correctifs de cartes/décors et ponts-levis, Peau de pierre, toile au sol et préchargement de pièges/sorts. [Historique complet](MANIFESTS.md#prochaine-release-après-r5).

## Qualification du paquet

- [x] Phase 6B r14 et reçu ZIP local ; [copie H: avec SHA-256 relu et `completed.json`](../../../docs/SAUVEGARDE_INSTALLATEUR_H.md#ajout-du-2026-12-19).
- [ ] Steam installation neuve, mise à niveau r13 (et profil existant), désinstallation/restauration vanilla ; options sprites (HD seul, HD+30 i/s, désactivées), profil vidéo neuf, interface et démarrage.
- [ ] Après installation du paquet : sprites HD/30 i/s, multiparties/ombres, objet de cuir au sol, SPBLOOD ; AR0202 toile, piège à crâne, piège temporel et colonne de feu selon [suivi qualification](MANIFESTS.md#vérifications-du-candidat-et-décisions-de-publication).

## Étapes historiques du recalage (catalogue intermédiaire remplacé)

| État Steam dev | Correctif acquis et source locale sous `.work/clua-sprites-r13/` | Catalogue de l’étape |
|---|---|---|
| Squelette et H06 validés | `character_old` · essai C d’abord sur le Combattant squelette `0x6403` (`skeleton-6403-full-v1`), puis sur les sept modèles `0x6400–0x6406` (`character-old-full-v1`). Feuilles partagées mutualisées. | `90A5FA23A40479FD` → `8DA34A823A602F85` |
| H02 validé | `monster_layered`, owner 8 · banshee `FIRMON01/0x2000`, ogre mage `IOGREMAG/0x2200` et cinq autres modèles. 63 feuilles corrigées. `monster-layered-full-v1`. | `116A076E6FFADE99` |
| H06 validé | `monster_old`, owner 7 · demi-ogre `OGRHAL01/0x7000`, ogrillon `OGRILL01/0x7001` et 44 autres modèles. 192 feuilles corrigées. `monster-old-full-v1`. | `D3036707418C4073` |
| H06 validé | Gardesinistre `BODFGT01/0x6405` et Autel de l’Ombre `SHALT01/0x6406` · remplacement HD rejeté en `Box` sur les feuilles V9/SDF. Routage vers 952 feuilles V7 x2 partagées déjà présentes, mêmes pixels, palettes et créneaux. `doom-guard-box-v1`. | `641931804E4AB7D1` |
| H16 validé | `monster_large`, owner 10 · ogre `OGRE01/0x9000`. Sept feuilles `MOGR*` corrigées pour toutes ses animations. Sonde · 856 créneaux, 543 intermédiaires. `ogre-9000-full-v1`. | `04EF48D57E2AE823` |


Sources des étapes : `.work/clua-sprites-r13/` ; [recette C](../../../pipeline/recipes/creature-native-recalage-r13/README.md). Les défauts multiparties et le reste des lots signalés dans l’ancien suivi sont clos par la QA V2.
