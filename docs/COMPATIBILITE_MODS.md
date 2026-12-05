# Compatibilité de BG2 HD avec les autres mods

Périmètre des essais sous Windows · BG2EE Steam `2.7.3.0`, EEex `1.2.0`. Chaque résultat s’applique à la version et au parcours indiqués. [Plan des essais](../releases/BG2-HD-Upscale/docs/PLAN_COMPATIBILITE_MODS.md) · [Manifeste de la bêta testée](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r1.json).

## Synthèse

**8 mods dans la sélection prioritaire · 5 testés sur `0.1.0-beta.2 r1`.**

| Mod | BG2 HD | Résultat |
|---|---|---|
| Unfinished Business v28 | `0.1.0-beta.2 r1` | Cirque, apparition de Myara et chasse de Bodhi à Spellhold vérifiés sur les composants ciblés. |
| Dungeon Be Gone v1.7 | `0.1.0-beta.2 r1` | Raccourci de Jasper validé en français avec chaînes UTF‑8. Effondrement HD de la Promenade vérifié. |
| LeUI v4.9.1 | `alpha.19` et `0.1.0-beta.2 r1` | HUD, options, Kalah et export du signalement vérifiés. Chevauchement du bandeau accepté pour la bêta. |
| Infinity UI++ v1.41 | `alpha.19` et `0.1.0-beta.2 r1` | HUD, options via EEex, Kalah avec et sans vidéo, et export du signalement vérifiés. Erreur Lua de dialogue sans blocage. |
| Sword Coast Stratagems v35.21 | `0.1.0-beta.2 r1` | Sept composants vérifiés dans l’ordre SCS → BG2 HD. Difficulté SCS appliquée, combat des duergars, Kalah avec et sans vidéo, et signalement vérifiés. |

**3 nouveaux mods à tester** · Ascension avec SCS, Enhanced Edition Fixpack et The Tweaks Anthology.

## Interface sur alpha.19 · 27 novembre 2026

### Menu BG2 HD Options · 2026-11-27

Base testée sous Windows avec BG2EE Steam 2.7.3.0, BG2 HD alpha.19, le script d’options mis à jour et EEex 1.2.0. Le jeu était en français. Le composant principal de chaque refonte a été installé séparément, après BG2 HD et EEex, sur une copie de cette base.

Parcours vérifié en jeu avant de charger une partie et depuis le menu Échap. Ouverture du panneau, fermeture et retour au menu précédent ou à la partie. Le panneau BG2 HD et son entrée dans EEex s’affichent en anglais.

| Interface testée | Résolution | Résultat dans les deux menus |
|---|---|---|
| Interface standard BG2EE | 1600 × 900 | Bouton direct sous EEex fonctionnel. Le menu Échap garde la même disposition après réouverture. |
| Lefreut’s Enhanced UI (LeUI), skin BG2EE 4.9.1 | 1600 × 900 | Bouton direct sous EEex et accès via EEex fonctionnels. |
| Infinity UI++ v1.41 (affiché v1.4 dans WeiDU) | 1600 × 900 et 1024 × 768 | Accès fonctionnel via **EEex Options → BG2 HD → Open BG2 HD Options**. |

[LeUI 4.9.1](https://github.com/r-e-d/LeUI/releases/tag/v4.9.1) · [Infinity UI++ v1.41](https://github.com/Renegade0/InfinityUI/releases/tag/v1.41)

Le [script Lua](../interface/menus-options-bg2ee/bg2hd-options/M_BG2HDO.lua) ajoute le panneau au chargement du jeu. Il propose le bouton direct quand il trouve le bouton EEex dans le menu cible et que l’espace est libre. L’onglet **BG2 HD** dans EEex fournit un second accès au même panneau.

#### Observation sous Infinity UI++ en 1024 × 768

La barre d’options est rognée à gauche. Sur la même copie, la comparaison pixel à pixel de la barre donne le même résultat avec et sans le script d’options BG2 HD. Le bouton **EEex Options** reste visible et cliquable. Le correctif expérimental de la barre a été retiré. Les correctifs BG2 HD se limitent aux régressions causées par BG2 HD.

Les captures locales sont dans `work/bg2hd-ui-compat/`.

- Barre avec et sans le script (`infinity-1024-options-before.png`, `infinity-1024-no-bg2hd-main.png`).
- Panneau ouvert avant la partie et en jeu (`infinity-1024-bg2hd-start.png`, `infinity-1024-bg2hd-esc.png`).

### HUD et menus HD · 2026-11-27

Même base et mêmes versions, à **1600 × 900**, avec les composants BG2 HD **100** (menu principal), **110** (sélecteur de campagne), **120** (interface et HUD) et **125** (atlas supplémentaires). Pour chaque refonte, comparaison sur la même copie avec les visuels actifs, puis les quatre drapeaux du moteur désactivés et les fichiers `override/` du composant 120 retirés lorsque BG2 HD les fournissait encore. Le composant principal de la refonte et les autres visuels BG2 HD étaient actifs dans les deux essais.

| Refonte | Fichiers communs dans `override/` | Résultat en jeu |
|---|---|---|
| LeUI 4.9.1, skin BG2EE | 43 avec le composant 120. Les empreintes des fichiers installés correspondent à LeUI, installé après BG2 HD. | Sélecteur, options au démarrage, chargement, HUD, inventaire, journal et menu Échap utilisables. Le sélecteur, les options, l’inventaire et le journal ont conservé l’apparence de LeUI dans le comparatif. |
| Infinity UI++ v1.41, Core | Aucun avec les composants 100, 110, 120 et 125. | Boutons de campagne visibles. Parcours utilisable du menu principal au chargement, puis HUD à barre basse, inventaire, journal et menu Échap. Les zones comparées des menus, de l’inventaire et du journal ont donné le même rendu avec et sans les visuels BG2 HD. |

Le journal d’Infinity Engine Enhancer confirme le remplacement x4 de l’atlas partagé `MOS0179.PVRZ` dans les deux parcours avec les visuels actifs. Les éléments propres aux refontes gardent leur apparence dans les écrans vérifiés. Le [moteur des atlas](../engine/InfinityEngine-Enhancer/source-patchee/src/iee/biglogo_ui_upscale.cpp) exige une correspondance des dimensions, du format DXT5 et de l’empreinte des données de la page.

#### Priorité des fichiers sous LeUI

Parmi les 43 ressources communes figurent `BIGLOGO.BAM`, `GUIDIFF.BAM` et `GUIJRNL.MOS`. En donnant temporairement la priorité aux fichiers BG2 HD dans la copie LeUI, le menu **Throne of Bhaal** a affiché le médaillon de **Shadows of Amn**. LeUI demande l’image d’index 3 dans `BIGLOGO.BAM` pour Throne of Bhaal. Le fichier du composant 120 contient trois images et celui de LeUI en contient dix. Le crâne de Throne of Bhaal a été rétabli en restaurant les fichiers LeUI.

L’ordre vérifié pour conserver les visuels LeUI est **BG2 HD, puis LeUI**. L’essai de priorité inverse a consisté à remplacer les 43 fichiers communs dans la copie. Le parcours WeiDU complet dans l’ordre inverse reste à tester.

Les captures comparatives sont dans `work/bg2hd-ui-compat/visual-compat/`. Le médaillon de Throne of Bhaal est visible dans `leui-bg2hd-priority-boot.png` (priorité BG2 HD) et `leui-priority-tob.png` (priorité LeUI).

#### Périmètre restant à vérifier

Autres compositions du HUD, autres écrans et résolutions, compatibilité des autres composants visuels, autres ordres d’installation, combinaison de plusieurs refontes et autres versions de BG2EE ou d’EEex.

## Bêta 0.1.0-beta.2 r1 · 5 décembre 2026

### Unfinished Business v28

Premier scénario · composant `2`, *Kalah and What He Was Promised*. La suite commence après la quête et la sortie du cirque. BG2 HD installe la carte `2180` et rend l’animation personnalisée accessible via `6100`. Ressources critiques `CUT86A.BCS` et `AR0607.BCS`. [Release amont](https://github.com/Pocket-Plane-Group/UnfinishedBusiness/releases/tag/v28) · [Readme](https://pocket-plane-group.github.io/readmes/readme-ub.html) · [Contrat de scène](../releases/BG2-HD-Upscale/manifests/ar0606-kalah-release-candidate.json).

Compatibilité validée du cirque à l’apparition de Myara avec `0.1.0-beta.2 r1`. Aucun patch de compatibilité appliqué à BG2 HD ou à Unfinished Business. Les sondes, profils isolés et réglages Steam des clones ont servi aux essais. La suite de la quête et les autres composants d’Unfinished Business restent à qualifier.

| Mesure | Résultat |
|---|---|
| EEex `1.2.0` seul | Composants `0` et `1` installés. L’exécutable officiel vérifié démarre en `2.7.3.0`. |
| Unfinished Business seul, composant `2` | Installation réussie avec le WeiDU livré par UB. Un essai avec WeiDU `249` sous sandbox avait produit un `ubdialog.tra` vide après conversion et échoué sur `@254`. La reprise avec le convertisseur officiel hors sandbox a installé le composant. |
| UB `2` puis bêta complète | Réussi en `fr_FR`. Les 628 composants BG2 HD sont actifs, dont carte `2180` et scène `6100`. Le jeu lancé depuis le clone a affiché le bandeau bêta, le HUD et une partie chargée à la Promenade. |
| BG2 HD puis UB `2` | Réussi avec une sélection de 19 composants BG2 HD, dont le Core, le HUD, les trois cartes et les deux scènes. Menu et partie chargée observés. |
| Scripts et ressources | `CUT86A.BCS` et `AR0607.BCS` identiques au témoin BG2 HD. `AR0700.BCS`, `AR0022.BCS`, `U!KGIRL.CRE` et `U!KGIRL.DLG` identiques au témoin UB. Le script UB de la Promenade conserve le déclencheur `U!KGirlspawn`. |
| Retrait de BG2 HD après l’ordre inverse | Réussi via le mode qui conserve EEex. WeiDU a réinstallé le composant UB situé après BG2 HD dans le journal. Les deux composants EEex et UB `2` restent actifs. Les quatre ressources UB contrôlées sont identiques octet pour octet. |
| Steam et profils | Le bouton **Jouer** de la bibliothèque lance le jeu, selon la vérification de l’utilisateur. Le premier lancement depuis le clone a rapatrié des copies de sauvegardes dans le profil de test. Pour les essais avec écritures, l’intégration Steam a été mise de côté dans les clones, avec `Steam not found` dans le journal. Les sauvegardes d’origine ont uniquement servi de sources. |
| Sauvegarde et rechargement | Créneau local `UB28QA` sauvegardé et rechargé sur `AR0700` avec les deux mods. Après la scène, le créneau `UB28POSTKALAH` enregistre `U!KGIRLSPAWN=1`, `TELEKA=1`, `CIRCUSENDED>0` et trois membres. Une copie de ce créneau a chargé sur la Promenade après retrait de BG2 HD, avec EEex et UB conservés. |
| Signalement bêta | Le formulaire a affiché `Area: AR0700`. L’export local contient `report.txt` et quatre journaux. Test CRC réussi. |
| Scène avec animation activée | Parcours instrumenté `AR0700 → AR0606 → AR0607 → AR0700`. La sonde a lancé directement `CUT86A` dans ce passage. Le renderer confirme `158/158` images, puis le jeu affiche « Une lampe magique ? », l’entrée du journal UB. |
| Scène avec animation désactivée | `EnableCustomAnimationAR0606=false` confirmé par le renderer. Une reprise avec deux personnages a atteint le cirque restauré, recruté Aerie et affiché le dialogue de Myara à la Promenade. Sauvegarde à ce stade validée. |
| Plantage à groupe plein | Sur l’essai désactivé avec six personnages, le retrait d’un compagnon après la proposition de recrutement a produit `0xC0000005` en lecture dans `BaldurReal.exe`. La sonde avait déjà amorcé le retour pendant le dialogue. Le plantage ne s’est pas reproduit à deux personnages avec l’option désactivée, ni à six avec l’option active et la sortie gérée par le joueur. La cause reste indéterminée. |
| Déclenchement natif après la défaite de Kalah | Réussi sur l’installation complète UB → BG2 HD avec `EnableCustomAnimationAR0606=true`. La sonde a placé le groupe dans le cirque et provoqué la défaite de `KalahIllusion`. Le script du jeu a déclenché la cinématique. Le renderer a ouvert la vidéo à `19:30:11.325` et présenté `158/158` images à `19:30:17.891`. Cirque restauré `AR0607`, retour `AR0700`, `TELEKA=1` et `U!KGIRLSPAWN=1`. La transition fixe signalée avec l’option active ne s’est pas reproduite dans ce passage. |
| Reprise avec six personnages, animation active | Le joueur a géré les dialogues. Le script natif a déclenché la vidéo, de `19:37:52.885` à `19:37:59.451`, avec `158/158` images. La sonde s’est arrêtée en `AR0607`. Aerie a remplacé un compagnon, puis le groupe de six a rejoint `AR0700` par la sortie du jeu à `19:38:37.841`, sans nouveau plantage. Sauvegarde automatique vérifiée en `AR0700`, `TELEKA=1`, `CIRCUSENDED=1272242`. |
| Nouvelle partie | Réussi avec UB → BG2 HD complet, via « Nouvelle partie » et le personnage prétiré Abdel. Introduction dans le donjon d’Irenicus `AR0602`, puis contrôle du groupe avec Imoen. Créneaux automatiques de début de campagne présents dans le profil isolé. |

#### Empreintes et preuves

- ZIP BG2 HD localisé · `B9A246EB31B91B39D4B9D83154E29ACC07EAAFB00C8675A940075D98AC6D9AD9`.
- ZIP Windows UB v28 · `1D5AFF32D760C54486EACF09C4904C3CF2CD52CB76BA15C8F050430FD7A73D62`.
- `Baldur.exe` officiel · `B51093A49140B2B8A7C046B4652BB8E535BE24EBBC12B1D735E0B94217A14D57`.
- Dossier local ignoré par Git · `backups/compat-tests/2026-12-05-ub-v28/`. Journaux principaux `ub-then-hd-full.log`, `hd-then-ub-ub2-fr.log`, `hd-then-ub-uninstall.log` et `retained-evidence/<clone>/`. Les profils isolés des essais sont archivés dans `retained-evidence/test-profiles.zip`.
- Preuves en jeu · `ub-then-hd-kalah-animated.png`, `ub-then-hd-kalah-ub-journal.png`, `ub-then-hd-disabled-myara.png`, `hd-then-ub-reload-after-removal.png`, `ub-then-hd-report.zip`. Preuves du plantage · `retained-evidence/ub-then-hd/InfinityLoader_Crash/` (journal et minidump) et `ub-then-hd-6party-crash.png`.
- Passage natif de Kalah · `UB28-native-trigger-probe.lua`, `ub-then-hd-native-kalah-startup.log` et `ub-then-hd-native-kalah-renderer.log`. Le journal du renderer est cumulatif. Le passage dédié est celui de `19:30`.
- Passage à six · `UB28-full-party-probe.lua`, `ub-then-hd-full-party-native-startup.log`, `ub-then-hd-full-party-kalah-{1,2,3}.png`, `ub-then-hd-full-party-aerie-promenade.png` et `ub-then-hd-full-party-after-recruitment-renderer.log`. Passage à `19:37`.
- Nouvelle partie · `ub-then-hd-fresh-start-irenicus.png` et `ub-then-hd-fresh-start-playable.png`.
- Point annexe de localisation. Sur la copie complète, `weidu.conf` contient `fr_fr` et le formulaire demande `fr_FR`. UB utilise son index français `1`. BG2 HD retient son index anglais `0` et affiche les noms de composants en anglais.

#### Composants à risque

Revue statique du TP2 et des sous-composants UB v28, croisés avec le manifeste et les scripts de la bêta testée. Concentrer les essais en jeu sur les animations personnalisées, la reprise des contrôles et les scripts partagés. [Sources UB v28](https://github.com/Pocket-Plane-Group/UnfinishedBusiness/tree/v28/ub).

| Priorité | Périmètre | Contrôle |
|---|---|---|
| Validé par l’utilisateur | `3` Chasse de Bodhi à Spellhold. UB v28 installé avant BG2 HD dans le clone `spellhold`. UB `2/3`, BG2 HD `0/100/110/120/125/3290/3370/3390`. | Diff d’`AR1504.BCS` entre UB seul et installation combinée limité à la suppression des actions audio `AMB_D01A` et `AMB_D01B` par BG2 HD. Le remplacement de la logique de chasse par UB est conservé. Rencontre en `AR1514`, cycles du piège vidéo en `AR1504` et contrôles après transition vérifiés. |
| Déjà vérifié | `2` Cirque de Kalah et apparition de Myara. | Vidéo active jusqu’à `158/158` à deux puis six personnages. Sortie avec animation désactivée vérifiée à deux. Rejouer le recrutement d’Aerie à six avec animation désactivée et sortie manuelle si le plantage réapparaît. |
| Selon le périmètre annoncé | Installation de tous les composants UB non dépréciés. | Pour annoncer la compatibilité avec UB complet, vérifier au minimum cette installation dans le clone, ses journaux, le démarrage et le chargement d’une sauvegarde. |

Pistes à ouvrir selon les symptômes · Kalah et le Crooked Crane (`2`/`6`, `AR0022.BCS`), Acton Balthis et la scène d’arrivée à la Promenade (`25`, `AR0700.ARE`/`.BCS` et `CUT01.BCS`), Suna Seni à Spellhold (`1`, `AR1516`), Greyhand à Brynnlaw (`7`, `AR1600.ARE`), Artemis (`8`, `AR0809`). Les autres quêtes, portraits, objets et kits restent hors qualification ciblée. [Guide Kalah](https://github.com/Pocket-Plane-Group/UnfinishedBusiness/blob/v28/ub/docs/readmekalah.txt).

#### Spellhold · preuve du passage du 5 décembre 2026

- Validation utilisateur du test ciblé le 5 décembre 2026, « ok validé. note toi le ».
- Sauvegarde copiée dans un profil de test. La sonde a placé le groupe devant Bodhi en `AR1514` à `AsylumPlot=40`. Le joueur a passé les dialogues. Le script UB a fixé `J#BodhiUltimatum=1`, `AsylumPlot=41` et armé `BodhiHunts`. La sonde a ensuite déplacé le groupe en `AR1504`.
- Le renderer a déclenché `TRAP01` depuis l’état natif WED. Première fermeture à `19:54:30.679`, première ouverture à `19:54:32.678`, cycles suivants observés. Déplacement du groupe, HUD et bandeau de signalement vérifiés après le piège. Dialogue natif de l’Apparition puis passage en `AR1510` sans plantage.
- En `AR1510`, ouverture des options BG2 HD puis d’Installation → Animations personnalisées. La case française du piège mural a basculé de « Activée » à « Désactivée ». État initial rétabli dans le menu avant application, puis retour effectif en jeu. Validation de la commande d’interface limitée à l’état affiché.
- Preuves locales sous `backups/compat-tests/2026-12-05-ub-v28/` · `spellhold-ub3-install.log`, `spellhold-targeted-hd-install.log`, `spellhold-ar1504-ub-only.bcs`, `spellhold-ar1504-combined.bcs`, `spellhold-runtime-startup.log`, `spellhold-runtime-renderer.log`, `spellhold-bodhi-journal.png`, `spellhold-controls-after-trap.png`, `spellhold-custom-animations-active.png`, `spellhold-custom-animations-unchecked.png`.

### Dungeon Be Gone v1.7

**Compatibilité validée sur le raccourci de Jasper en français avec textes UTF‑8**, dans l’ordre Dungeon Be Gone → BG2 HD `0.1.0-beta.2 r1`. Sortie du donjon et effondrement HD de la Promenade vérifiés. Validation limitée à ce parcours.

- Prérequis d’installation FR pour BG2EE. La traduction de Thot est incluse en Windows-1252. Isaya documente pour Dungeon Be Gone l’extraction hors du jeu, le remplacement du WeiDU fourni et la conversion des fichiers `.tra` français en UTF‑8 avant installation. Le premier essai a utilisé le WeiDU récent et a omis la conversion préalable. Le blocage caractérise cette installation. [Fiche Dungeon Be Gone, La Couronne de Cuivre](https://www.baldursgateworld.fr/viewtopic.php?p=382679#p382679) · [Procédure d’Isaya, forum Beamdog](https://forums.beamdog.com/discussion/33068/bgee-guide-dinstallation-dutilisation-de-mods-et-liste-de-mods).
- Archive Windows Pocket Plane Group `DungeonBeGoneV17.zip`, SHA-256 `C89A93DA596998B31238E1380CF6B016447549628C275436E01A0A8D06E858DA`. Le libellé WeiDU du composant `0` indique encore « V1.6 ». Ressources d’origine extraites du paquet NSIS puis installées avec WeiDU `249` en français (`4`, TLK `fr_FR`). Dix pistes vocales WAV présentes. [Publication amont](https://www.pocketplane.net/dungeon-be-gone/).
- Montage · EEex `1.2.0` → Dungeon Be Gone → BG2 HD `0.1.0-beta.2 r1`, dix-huit composants HD dont HUD et menus, cartes `AR0602`, `AR0603`, `AR0700` et animation `6110` de la Promenade. `BALDUR.BCS`, `FWJASSY.DLG` et `FWJASSY.CRE` identiques après installation de BG2 HD.
- Nouvelle partie solo avec Abdel prétiré. Introduction, arrivée d’Imoen et apparition de Jasper dans le donjon `AR0602` observées. Blocage à l’interaction avec Jasper en français. `FWJASSY.DLG` référence 39 chaînes, dont 27 invalides en UTF‑8 dans chacun des deux TLK français. Blocage reproduit après retrait de tous les composants BG2 HD, avec EEex et Dungeon Be Gone FR d’origine. Windows `Application Hang 1002` à `20:12:54` avec BG2 HD et `20:17:12` sans BG2 HD.
- Diagnostic positif après conversion des seules chaînes de Jasper dans les TLK du clone. Dialogues en français, raccourci de `AR0602` vers `AR0603`, puis sortie en `AR0700`. `CUT01` a déclenché l’effondrement HD et le renderer est revenu au décor natif à `20:14:49.776`. Compatibilité du parcours confirmée dans cette configuration de diagnostic. La conversion des `.tra` avant une installation neuve selon la procédure communautaire reste à qualifier. Aucun correctif BG2 HD requis par le blocage observé.
- Preuves locales sous `backups/compat-tests/2026-12-05-dbg-v17/` · `dbg-install.log`, `dbg-hd-install.log`, `dbg-remove-hd.log`, `utf8-diagnostic-InfinityLoader-startup.log`, `utf8-diagnostic-InfinityEngine-Enhancer.log`, `dbg-jasper-french-utf8.png`, `dbg-promenade-collapse.png` et `retained-evidence/windows-apphang-events.xml.txt`.

### LeUI v4.9.1 · interface BG2EE

**Compatibilité validée sur les parcours testés.** Décision utilisateur du 5 décembre 2026. Le chevauchement du bandeau et du bouton de signalement est accepté pour la bêta. Leur retrait est prévu pour la version finale.

BG2EE Steam `2.7.3.0`, TLK `fr_FR`, EEex `1.2.0`, LeUI BG2EE Skin, composant `0`. Archive `lefreuts-enhanced-ui-bg2ee-skin-4.9.1.zip`, SHA‑256 `65228C300280C194D3AB0540A0A7F380A0A2EAA1ECAD4D6C41A27317D2009676`. BG2 HD `0.1.0-beta.2 r1`, Core, HUD et atlas `100/110/120/125`, cartes `1050/2180/2190`, animation `6100`, overlays partagés. Une copie de jeu, configurations successives. [Publication LeUI](https://github.com/r-e-d/LeUI/releases/tag/v4.9.1).

| Mesure | Résultat |
|---|---|
| Témoin EEex → LeUI | Sauvegarde chargée en `AR0700`. HUD LeUI, fiche du personnage et libellés français affichés. LeUI documente `2.6` pour `4.9.1`. La portée `2.7.3.0` indiquée ici provient du test local. |
| LeUI → BG2 HD avec atlas | HUD LeUI affiché avant et après Kalah, y compris portraits, commandes, journal et choix de dialogue. Le `UI.MENU` effectif conserve le SHA‑256 du témoin LeUI `7AB3A04A1B844EB794468F0A95FC53C82A3BA0F8975B975C9258465C0CEB3CEB`. Carte locale et carte du monde ouvertes. |
| Bouton bêta | Visible en jeu, dans les menus et pendant Kalah. **Report a Bug** ouvre le formulaire. ZIP local CRC valide, `Area: AR0607` dans `report.txt`, plus `InfinityLoader-startup.log`, `InfinityEngine-Enhancer.log`, `WeiDU.log` et `SETUP-BG2HD.DEBUG`. Test limité à l’export local. |
| Animation de Kalah active | Depuis la sauvegarde isolée avant le cirque, la sonde a placé le groupe en `AR0606` et provoqué la défaite de Kalah. Cinématique déclenchée par le jeu, début `20:35:08.112`, `158/158` images à `20:35:14.677`, passage `AR0607` avec `TELEKA=1`. HUD LeUI et recrutement d’Aerie observés après la transition. |
| Animation désactivée et atlas retirés | Option modifiée et appliquée via le menu BG2 HD intégré à LeUI. Après retrait des composants `100/110/120/125` et redémarrage, `EnableCustomAnimationAR0606=false` et `AR0606 custom animations disabled by player` confirmés. Transition native, puis `AR0607` avec `TELEKA=1`, dialogues et retour au HUD sans plantage. |
| Chevauchement du bandeau | En fenêtre `1040×807` avec LeUI, le bandeau recouvre le haut de la notification du journal et une partie du bouton **Carte du monde** sur la carte locale. Le bord visible du bouton ouvre la carte du monde. Le chevauchement de la carte persiste après retrait des atlas HD. |
| BG2 HD avec atlas → LeUI | LeUI installé en dernier, ordre confirmé dans `leui-reverse-weidu.log`. `UI.MENU` identique au témoin LeUI. Sauvegarde chargée en `AR0700`, HUD et bandeau affichés, chevauchement du bouton **Carte du monde** reproduit. Contrôle de cet ordre limité au chargement et à l’interface. |

Preuves locales sous `backups/compat-tests/2026-12-05-leui-v491/` · `leui-alone-hud.png`, `leui-hd-full-circus-hud.png`, `leui-hd-full-kalah-video.png`, `leui-hd-full-journal-overlap.png`, `leui-hd-full-map-overlap.png`, `leui-core-only-map-overlap.png`, `leui-hd-full-options-kalah-disabled.png`, `leui-hd-full-report-form.png`, `leui-beta-report.zip`, `leui-full-InfinityEngine-Enhancer.log`, `leui-core-only-InfinityEngine-Enhancer.log`, `leui-reverse-hud.png`, `leui-reverse-map-overlap.png` et `leui-reverse-weidu.log`.

État en fin d’essai · BG2 HD avec atlas → LeUI, animation de Kalah désactivée par l’option en jeu. La copie a été réutilisée pour Infinity UI++.

### Infinity UI++ v1.41

Essais alpha.19 repris dans les [options BG2 HD](#menu-bg2-hd-options--2026-11-27) et le [comparatif HUD et menus](#hud-et-menus-hd--2026-11-27).

Bêta testée en `fr_FR`, ordre EEex `1.2.0` → BG2 HD → Infinity UI++ Core (`0`, langue WeiDU `1`). BG2 HD Core, atlas `100/110/120/125`, cartes `1050/2180/2190`, animation `6100` et overlays associés. Archive v1.41 `B8AA70B2B2B3402B725044F39BB0FA31DBB752F00FE30422B9946E1CDE1DC1E2` (SHA‑256). Les `2478` fichiers ont les mêmes tailles et CRC que dans l’archive de l’essai alpha.19. Le TP2 affiche `v1.4`. [Publication amont](https://github.com/Renegade0/InfinityUI/releases/tag/v1.41).

| Mesure | Résultat |
|---|---|
| HUD | Sauvegarde de la Promenade (`AR0700`) chargée, portraits et barre basse Infinity UI++ visibles. Retour au HUD avec Aerie après la scène de Kalah. |
| Options | Depuis le menu principal et la roue des options en jeu, **EEex Options → BG2 HD → Ouvrir les options BG2 HD → Installation → Animations personnalisées**. Panneau en français. Cocher puis décocher « Illusion de Kalah » et appliquer écrit `EnableCustomAnimationAR0606=true`, puis `false`. |
| Animation activée | Après redémarrage, la sonde a placé deux personnages en `AR0606` et provoqué la défaite de Kalah. Déclenchement natif par `CUT86A`, vidéo de `21:03:22.334` à la dernière image `158/158` à `21:03:28.900`. Passage en `AR0607` avec `TELEKA=1`, dialogues et recrutement d’Aerie, puis sortie vers `AR0700`. |
| Animation désactivée | Après redémarrage, le moteur confirme le réglage à `21:07:25.289`. Depuis la sauvegarde précédant Kalah, transition native vers `AR0607` avec `TELEKA=1`, recrutement d’Aerie et reprise du HUD. Aucune nouvelle lecture de la vidéo HD pendant ce passage. |
| Signalement bêta | **Report a Bug** ouvre le formulaire depuis `AR0607`. Export local et CRC vérifiés. `report.txt` indique `Area: AR0607` et le ZIP contient les quatre journaux attendus. |
| Observations | Même erreur Lua ponctuelle dans les deux passages, lors d’un accès à un index absent de `worldPlayerDialogChoices`. Le recrutement d’Aerie et la reprise du jeu ont abouti dans les deux cas. Attribution de la cause non établie. Le bandeau bêta masque aussi une partie de la barre de butin rapide. |

Preuves sous `backups/compat-tests/2026-12-05-infinity-ui-v141/` · `hd-first-weidu.log`, `hd-first-hud.png`, `hd-first-kalah-enabled-applied.png`, `hd-first-kalah-disabled.png`, `hd-first-kalah-video.png`, `hd-first-after-video.png`, `hd-first-after-native.png`, `hd-first-active-loader.log`, `hd-first-disabled-loader.log`, `hd-first-active-renderer.log`, `hd-first-disabled-renderer.log`, `infinity-ui-report-form.png` et `infinity-ui-beta-report.zip`.

### Sword Coast Stratagems v35.21

**Compatibilité validée sur les composants, l’ordre et les parcours testés.**

BG2EE Steam `2.7.3.0`, `fr_FR`, WeiDU `249`, EEex `1.2.0`. SCS officiel, archive `lin-stratagems-35.21.zip`, SHA‑256 `DD6B0DBE3B9F65CF70E5F57601FF667C791E968A62136254292E7521A6BE99CB`. Sept composants installés en français (`5`) avant BG2 HD `0.1.0-beta.2 r1` · `2010/5900/6000/6010/6030/6040/8000`. Initialisation, IA générale, appels à l’aide, mages, prêtres et donjon d’Irenicus. La documentation amont indique BG2EE `2.6`. Les résultats ci-dessous concernent la configuration Windows `2.7.3.0` testée. [Publication SCS](https://github.com/Gibberlings3/SwordCoastStratagems/releases/tag/v35.21) · [Documentation SCS](https://gibberlings3.github.io/Documentation/readmes/readme-stratagems.html).

| Mesure | Résultat |
|---|---|
| Témoin EEex → SCS | Les sept composants figurent dans `WeiDU.log`. Code WeiDU `0`. Avertissements de locale Perl `C.UTF-8` avec repli `French_France.1252`. Au menu principal, **Options → Jeu → Paramètres de difficulté** ouvre le panneau SCS en français. |
| Ressources avec BG2 HD | 21 composants HD, dont le Core, les atlas `100/110/120/125`, les cartes `1030/1040/1050/2180/2190` et les scènes `6100/6110`. Empreintes identiques au témoin SCS pour `AR0602.ARE`, `AR0603.ARE`, leurs scripts `.BCS`, `IMOEN.BCS`, `KALAH2.CRE`, les deux duergars SCS, `SPAWNGRP.2DA` et `M_DW_DIF.LUA`/`M_DW_DID.LUA`. Diff d’`UI.MENU` limité aux dimensions du fond `GUIBG`. Les scripts `CUT86A.BCS`, `AR0607.BCS` et `CUT01.BCS` reçoivent les changements BG2 HD attendus. |
| Réglage de difficulté | Avec BG2 HD actif, « Combattants/roublards/divers » passe de « Défaut » à « Tactique » dans le menu SCS. `DMWW_genai_difficulty=3` enregistré dans le profil isolé après validation et conservé après redémarrage. |
| Nouvelle partie | Abdel prétiré, intro d’Irenicus, dialogue et arrivée d’Imoen dans le groupe. `AR0602` chargé avec le tileset HD x4. La sauvegarde créée dans cette partie contient des ressources SCS du donjon. La sauvegarde ancienne du cirque contient déjà une version d’`AR0602` antérieure à SCS et sert uniquement à l’essai du cirque. |
| Rechargement et combat | Reprise de la sauvegarde de la nouvelle partie. La sonde a placé Abdel et Imoen près de la patrouille d’`AR0602`. Le journal de combat affiche les attaques des duergars sur Imoen, les dégâts tranchants reçus et la riposte d’Abdel. HUD et dialogues accessibles pendant la séquence. |
| Kalah, animation active | Depuis la sauvegarde de la Promenade, la sonde a placé le groupe en `AR0606` et provoqué la défaite de Kalah. Le script natif `CUT86A` a déclenché la vidéo à `21:56:26.712`, avec `158/158` images à `21:56:33.277`. Cirque restauré `AR0607`, `TELEKA=1`, dialogues, recrutement d’Aerie et reprise du HUD. |
| Kalah, animation désactivée | Case désactivée dans **Options BG2 HD → Installation → Animations personnalisées**, puis application et redémarrage. Le moteur confirme `EnableCustomAnimationAR0606=false` à `21:59:23.102`. Effets natifs visibles, retour en `AR0607` avec `TELEKA=1` et reprise du dialogue de Kalah. Aucune nouvelle lecture de la vidéo HD pendant ce passage. |
| Signalement bêta | Formulaire ouvert en `AR0607`. Export local vérifié par CRC. `report.txt` indique `Area: AR0607`, et les quatre journaux attendus sont présents. |

Preuves sous `backups/compat-tests/2026-12-05-scs-v3521/` · `scs-official-weidu.log`, `combined-weidu.log`, `combined-resource-diff.txt`, `combined-UI.diff`, `scs-only-difficulty.png`, `scs-combined-difficulty-tactical.png`, `scs-dungeon-combat.png`, `scs-dungeon-fight-hud.png`, `scs-kalah-video.png`, `scs-kalah-recruited.png`, `scs-kalah-disabled-option.png`, `scs-kalah-native.png`, `scs-kalah-native-restored.png`, `scs-combined-active-loader.log`, `scs-combined-active-renderer.log`, `scs-combined-native-loader.log`, `scs-combined-native-renderer.log`, `scs-report-form.png` et `scs-beta-report.zip`.

### Stockage des essais

Réutilisation du témoin EEex pour Dungeon Be Gone. Suppression des anciens clones et du ZIP bêta décompressé après conservation des preuves, du ZIP de release et des profils archivés. Gains `104543309824` octets sur `G:` et `303259648` sur `C:`. Suppression du dernier clone Dungeon Be Gone et des extractions après validation de l’archive du profil. Gains supplémentaires `6795915264` octets sur `G:` et `479232` sur `C:`. Reçus `backups/compat-tests/2026-12-05-dbg-v17/storage-cleanup.json` et `cleanup-dbg.json`.

Unique copie de jeu des essais de compatibilité · `backups/compat-tests/2026-12-05-scs-v3521/scs-playtest/`. Copie réutilisée après les essais Infinity UI++ et remise au témoin EEex avant l’installation de SCS. État de conservation · SCS → BG2 HD, difficulté générale SCS « Tactique », animation de Kalah désactivée, sonde retirée.
