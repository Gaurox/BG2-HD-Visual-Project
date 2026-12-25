# Compatibilité de BG2 HD avec les autres mods

Périmètre des essais sous Windows · BG2EE Steam `2.7.3.0`, EEex `1.2.0`. Chaque résultat s’applique à la version et au parcours indiqués. [Plan des essais](../releases/BG2-HD-Upscale/docs/PLAN_COMPATIBILITE_MODS.md) · [Manifeste de la bêta testée](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r1.json).

Résultats les plus récents : [version 1.0.0 r8](#version-100-r8--24-décembre-2026).

## Synthèse · bêta

**8 mods sur 8 testés sur `0.1.0-beta.2 r1` dans la sélection prioritaire.**

| Mod | BG2 HD | Résultat |
|---|---|---|
| Unfinished Business v28 | `0.1.0-beta.2 r1` | Cirque, apparition de Myara et chasse de Bodhi à Spellhold vérifiés sur les composants ciblés. |
| Dungeon Be Gone v1.7 | `0.1.0-beta.2 r1` | Raccourci de Jasper validé en français avec chaînes UTF‑8. Effondrement HD de la Promenade vérifié. |
| LeUI v4.9.1 | `alpha.19` et `0.1.0-beta.2 r1` | HUD, options, Kalah et export du signalement vérifiés. Chevauchement du bandeau accepté pour la bêta. |
| Infinity UI++ v1.41 | `alpha.19` et `0.1.0-beta.2 r1` | HUD, options via EEex, Kalah avec et sans vidéo, et export du signalement vérifiés. Erreur Lua de dialogue sans blocage. |
| Sword Coast Stratagems v35.21 | `0.1.0-beta.2 r1` | Sept composants vérifiés dans l’ordre SCS → BG2 HD. Difficulté SCS appliquée, combat des duergars, Kalah avec et sans vidéo, et signalement vérifiés. |
| Ascension v2.1.0 avec SCS v35.21 | `0.1.0-beta.2 r1` | Début de Throne of Bhaal, combats ciblés d’Illasera et Gromnir, suites de leurs défaites, signalement et retrait de BG2 HD vérifiés. |
| Enhanced Edition Fixpack Beta 2 | `0.1.0-beta.2 r1` | Correctifs principaux testés en français. Effondrement de la Promenade, Kalah avec et sans vidéo, recrutement d’Aerie, signalement et retrait de BG2 HD vérifiés. |
| The Tweaks Anthology v18 | `0.1.0-beta.2 r1` | Six composants installés en français. Casque masqué, sprites et silhouettes HD, conversion de l’épée bâtarde, signalement et rechargement après retrait vérifiés. |

**Essais complémentaires du plan** · Spell Revisions, Item Revisions, Kelsey, Bubb’s Spell Menu Extended et Enhanced Edition Trilogy.

## Version 1.0.0 r8 · 24 décembre 2026

**31 mods : 26 compatibles, 4 partiels, 1 déconseillé.** Conseils valables pour la r8, de même contenu de jeu que la r7. Essais en jeu faits avec la r3 (EET : r5 adaptée) ; correctifs des r4 et r7 rejoués sur le ZIP r7 avec Fixpack, LeUI, Ascension et BP-BGT Worldmap. Sept mods avant et après BG2 HD dans la même installation : parcours correct, sauf une scène de Throne of Bhaal bloquée [avec et sans BG2 HD](#sept-mods-ensemble). r7 seule : parcours complet correct.

Source de la future page publique. Textes « joueur » reprenables ; causes, empreintes et preuves dans le [pilote r3](../releases/BG2-HD-Upscale/docs/PILOTE_MODS_R3.md). Base des essais : BG2EE Steam `2.7.3.0` en français, EEex `1.2.0`, BG2 HD complète (décor ×2), Windows. Les quatre premiers mods du tableau, BP-BGT Worldmap et AI Denoised Areas : testés seuls avec BG2 HD, dans les deux ordres. Check the Bodies : seul, un ordre, puis avec BP-BGT Worldmap. Infinity UI++ : seul, un ordre. D'Unfinished Business à Dungeon Be Gone : cinq mods ensemble dans une même partie, un ordre. Spell Revisions, Better Spell Visual et Bubb's Spell Menu ensemble ; IWDification et Talents of Faerûn ensemble ; de Kelsey à Tales of the Deep Gardens, neuf mods ensemble ; un ordre. L'ordre inverse joué est mod → EEex → BG2 HD. Résultats de la bêta plus bas : non reconduits d'office.

| Mod | Verdict r8 | Ordre à conseiller avec la r8 | Changé depuis la r3 |
|---|---|---|---|
| Southern Edge 6.0 | **Compatible** | Indifférent | — |
| LeUI 4.9.1, composant 0 | **Compatible** | Indifférent | r4 : ordre libre ; avant, BG2 HD puis LeUI |
| EE Fixpack Beta 2, composant 0 | **Partiel** : environ 1 834 images de créatures sans HD | **Fixpack, puis EEex, puis BG2 HD** | r4 : ordre inversé, carte OH5000 corrigée |
| BGGO 3.6, composant 0 | **Partiel ; l'autre ordre plante** | BG2 HD, puis BGGO, impératif | — |
| Infinity UI++ 1.41, composant 0 | **Compatible** dans l'ordre essayé | BG2 HD, puis Infinity UI++ ; inverse non essayé | — |
| Unfinished Business 28, composants 2 et 3 | **Compatible**, joué avec les quatre suivants | Mod, puis EEex, puis BG2 HD (seul ordre joué) | — |
| Ascension 2.1.0, composants 0, 1300, 1400 | **Compatible** | Indifférent, les deux joués ; avant SCS s'il est présent | r4 : ordre libre ; avant, refus après BG2 HD |
| The Tweaks Anthology 18, six composants | **Compatible**, joué groupé | Mod, puis EEex, puis BG2 HD (seul ordre joué) | — |
| Sword Coast Stratagems 35.21, neuf composants | **Compatible**, joué groupé | Mod, puis EEex, puis BG2 HD (seul ordre joué) | — |
| Dungeon Be Gone 1.7 | **Compatible**, joué groupé, français converti en UTF-8 | Mod, puis EEex, puis BG2 HD (seul ordre joué) | — |
| Spell Revisions 4.21, composant 0 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| Better Spell Visual v1, composant 10 | **Compatible**, joué groupé ; exige Spell Revisions 4 | BG2 HD, puis Spell Revisions, puis le mod (seul ordre joué) | — |
| Bubb's Spell Menu Extended 5.2, composant 0 | **Compatible**, joué groupé ; menu ouvert sans sort mémorisé | BG2 HD, puis le mod (seul ordre joué) | — |
| IWDification 11, composants 10, 30, 40, 70, 130 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| Talents of Faerûn bêta 15, composants 2500, 2510, 20000, 50000, 60200 | **Compatible**, joué groupé ; textes en anglais | BG2 HD, puis IWDification, puis le mod (seul ordre joué) | — |
| Kelsey V6 | **Compatible**, joué groupé ; textes en anglais | BG2 HD, puis le mod (seul ordre joué) | — |
| Dark Tidings 3.4 | **Compatible**, joué groupé ; textes en anglais | BG2 HD, puis le mod (seul ordre joué) | — |
| Trials of the Luremaster 4.4, composants 0, 40 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| Quest Pack 3.5, composants 1, 8, 19 | **Compatible**, joué groupé ; textes en anglais | BG2 HD, puis le mod (seul ordre joué) | — |
| Wheels of Prophecy 8.5 | **Compatible**, joué groupé ; accents français à corriger | BG2 HD, puis le mod (seul ordre joué) | — |
| Rogue Rebalancing 4.92, composants 0 à 8, 11, 12 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| aTweaks 4.53, composants 100, 150, 155, 156, 160, 180, 190, 300, 301, 302, 310, 315 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| Hidden Gameplay Options 5.3, composant 0 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| Tales of the Deep Gardens 12.97, composant 0 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| Item Revisions v4 bêta 10 | **Partiel**, joué groupé ; boucliers instables à l'image | BG2 HD, puis le mod (seul ordre joué) | — |
| Enhanced Edition: Cosmetic Enhancements 1.0.2 | **Compatible**, joué groupé | BG2 HD, puis le mod (seul ordre joué) | — |
| Tactics Remix 10.0 | **Compatible**, joué groupé ; rencontres non jouées | BG2 HD, puis le mod (seul ordre joué) | — |
| BP-BGT Worldmap 13.1.1, composants 0, 1, 4 | **Compatible** ; commencer une nouvelle partie | Indifférent ; après Check the Bodies s'il est présent | r7 : ordre libre ; avant, BG2 HD puis le mod |
| AI Denoised Areas v220506 | **Déconseillé** : fait double emploi, sans plantage | Aucun : choisir l'un ou l'autre | — |
| Check the Bodies 3.0, composants 0 à 3 | **Compatible**, quêtes non jouées jusqu'au bout | BG2 HD, puis le mod (seul ordre joué) | — |
| Enhanced Edition Trilogy (EET) 15.0 | **Partiel** : cartes de BG1 et de Siege of Dragonspear non HD, cinq scènes à rejouer ou à jouer | EET, autres mods, EET_end, EEex, puis BG2 HD | r6 : accepté ; avant, refusé |

Le conseil pour Fixpack s'est **inversé** à la r4. Rattacher chaque conseil à un numéro de version de BG2 HD.

### Ce que voit le joueur

**Southern Edge** · Quartier, carte du monde, intérieurs et dialogue essayés : corrects. Les cartes du quartier restent en résolution d'origine ; les intérieurs repris du jeu sont en HD. Partie commencée avant le mod : prendre son composant 1, sinon le quartier n'apparaît pas (comportement du mod). Passer du composant 0 au 1 : retirer 0, puis installer 1. Accès par les Taudis, pas depuis la Promenade.

**LeUI** · Installé après BG2 HD : interface LeUI intacte, menu BG2 HD Options accessible, effets et cartes HD conservés. L'horloge de pause fluide et le fond de menu de BG2 HD ne s'appliquent pas. Installé avant BG2 HD : BG2 HD reconnaît LeUI et garde ses images depuis la r4 ; jusqu'à la r3, médaillons des campagnes intervertis et icônes du HUD fausses. Relancer `Install-BG2HD.ps1` après LeUI n'échoue plus sur le composant 120 depuis la r4 ; rejoué avec l'installeur complet de la r7.

**EE Fixpack** · Parcours, combats, sauvegarde et cinématiques HD corrects dans les deux ordres. Environ 1 834 images animées (dragons, ogres, démons, vampires, vouivres) reviennent en résolution d'origine, sans corruption, dans les deux ordres ; aucun correctif livré à ce jour (r7). L'installer avant BG2 HD.

| Zone | BG2 HD, puis Fixpack | Fixpack, puis BG2 HD |
|---|---|---|
| Temple des Ombres (AR1401), gemme | Mosaïque répétée | Correct |
| Cœur Radieux, mariage de Dorn (OH5000) | Vue correcte, carte locale brouillée | Correct depuis la r4 ; carte entière brouillée avant |

**BGGO** · Installé **avant** BG2 HD : le jeu plante à l'arrivée à l'Enclave de Sendaï (AR6100, 3 essais sur 3) et en OH5400 (Throne of Bhaal, nom à établir, 1 essai) ; carrés noirs à Suldanessellar la nuit. Installé **après** : aucun plantage dans les zones essayées, mais BGGO prend la place de certaines cartes HD.

- Résolution d'origine en permanence : cabane de Merella (AR1102), Passe des petits crocs (AR1700), Bosquet des Druides (AR1900), Saradush (AR5000), Monts de la Marche (AR5200), Enclave de Sendaï (AR6100), OH5400. Suldanessellar (AR2800) : la nuit seulement.
- Nuit de BGGO en résolution d'origine, jour HD hors liste ci-dessus : AR0042, AR0043, AR0044, AR1100, AR1200, AR1300, AR1304, AR1500, AR1600, AR1700, AR1800, AR1900, AR2500, AR2600, AR2700, AR2800, AR2806, AR3000, AR4000, AR5000, AR5200, AR5500, AR6000, AR6100, AR6300, AR6400, OH5400 (27 cartes de nuit).
- La nuit, pont-levis de la forteresse de'Arnise et grille de Suldanessellar fonctionnent sans leur animation HD. À l'Arbre de vie (AR2806), les plantes parasites apparaissent dans un rectangle clair.
- Cabane de Merella : la carte locale garde l'aspect BG2 HD. Cosmétique.
- **Ne pas conseiller de relancer l'installateur BG2 HD après BGGO** : non essayé, pourrait recréer l'ordre qui plante.

**Infinity UI++** · Installé après BG2 HD : écran-titre, création de personnage, inventaire, fiche, livre, journal, cartes, cirque, recrutement d'Aerie, sauvegarde et rechargement corrects ; menu BG2 HD Options accessible. L'horloge de pause fluide et le fond de menu de BG2 HD ne s'appliquent pas, comme sous LeUI. Erreur Lua sans blocage à l'ouverture des dialogues, déjà vue en bêta.

**Ascension** · S'installe avant ou après BG2 HD depuis la r4. Jusqu'à la r3, refus de son composant principal si BG2 HD était déjà installé (erreur sur `SPSUMGTE.bam`, WeiDU annule proprement). Début de Throne of Bhaal, combat d'Illasera et plan de poche corrects ; Gromnir et le combat final non joués sur la r3.

**Unfinished Business, Ascension, Tweaks, SCS et Dungeon Be Gone ensemble** · Parcours complet correct, aucune carte ni cinématique HD perdue. Myara et la fiole du génie, premier des trois combats de Bodhi à Spellhold, embuscade renforcée de SCS dans le donjon, raccourci de Jasper jusqu'à la sortie du donjon, effondrement de la Promenade. SCS met environ 15 min à s'installer. Dungeon Be Gone en français : textes à convertir en UTF-8, sinon le jeu se fige même sans BG2 HD.

**Spell Revisions, Better Spell Visual et Bubb's Spell Menu ensemble** · Parcours complet correct, aucune carte ni cinématique HD perdue. Les protections magiques prennent l'aspect prévu par Better Spell Visual, en résolution d'origine ; les autres effets HD restent. Le menu de Bubb s'ouvre et se ferme correctement ; ses icônes de sorts n'ont pas été vues.

**IWDification et Talents of Faerûn ensemble** · Parcours complet correct, écran-titre et création de personnage inchangés. Lueurs d'incantation d'Icewind Dale à la place des HD, en résolution d'origine. Lance de glace, couteau de glace, boules de neige, cercle d'os, lame de lune : visibles. Formes de druide essayées : élémentaires de terre et de feu, ours brun, loup d'hiver, scarabée, puis retour.

**Kelsey, Dark Tidings, Luremaster, Quest Pack, Wheels of Prophecy, Rogue Rebalancing, aTweaks et Hidden Gameplay Options ensemble** · Parcours complet correct, écran-titre et création de personnage inchangés. Kelsey recruté, personnages de quête présents, nouvelles zones affichées sans trou. Les cartes propres aux mods restent dans leur résolution d'origine ; celles qui réutilisent un décor du jeu s'affichent en HD. Monstres d'aTweaks et options ajoutées : visibles. Quêtes non jouées jusqu'au bout. Wheels of Prophecy : les textes français du mod n'étaient pas en UTF-8, ils ont été convertis pour l'essai.

**Tales of the Deep Gardens** · Ajouté à la même partie. Mage du parc présent, jardins (jour et nuit) et deux grottes affichés sans trou, dans la résolution du mod. Carte du monde HD inchangée. Quête non jouée jusqu'au bout.

**Item Revisions, Cosmetic Enhancements et Tactics Remix ensemble** · Parcours complet correct, aucune carte ni cinématique HD perdue. Défaut connu avec les boucliers d'Item Revisions : selon la direction et surtout pendant les attaques, le personnage passe brièvement de la HD à la résolution d'origine et le dessin du bouclier change. Sans plantage ni effet sur les règles. Défaut assumé, aucune correction prévue. Le balor, le dragon rouge, le golem de fer et d'autres monstres prennent les images de ces mods à la place des nôtres ; plusieurs sorts aussi (projectile magique, boule de feu). Rencontres renforcées de Tactics Remix non jouées. Item Revisions en français : 15 textes à convertir en UTF-8.

**BP-BGT Worldmap** · Installé après BG2 HD : la grande carte du mod remplace notre carte du monde HD ; icônes, voyages et carte de Throne of Bhaal corrects. Installé avant, la carte du mod est conservée aussi depuis la r7 ; jusqu'à la r6, petite image dans un coin et icônes à côté. Partie commencée avant le mod : icônes mal placées sur la nouvelle carte, voyages toujours possibles ; commencer une nouvelle partie.

**AI Denoised Areas** · Installé après BG2 HD : ses cartes en résolution d'origine remplacent nos cartes HD, sauf les cartes ajoutées par l'Enhanced Edition (`OH*`). Eau, décors animés, créatures et interface restent en HD. Installé avant : BG2 HD recouvre tout, le mod ne change rien. BG2 HD suffit.

**Check the Bodies** · Parcours complet correct, aucune carte ni cinématique HD perdue. Les 122 zones du mod s'ouvrent, de jour ; trois vues aussi de nuit. Dix réutilisent un décor du jeu et s'affichent en HD, les autres dans la résolution du mod. Début des corvées de Château-Suif et voyage vers le ranch (avec BP-BGT Worldmap, à installer après Check the Bodies) corrects. Défauts du mod, sans lien avec BG2 HD : 486 textes français aux accents cassés, cases sombres dans une caverne (AR3582).

**Enhanced Edition Trilogy** · Accepté depuis la r6. Titres, carte du monde, écrans de chapitre et transparence des films d'EET conservés ; zones de BG2, films jour/nuit et repos en HD. Cartes de BG1 et de Siege of Dragonspear en images d'origine. Parcours complet correct et dix scènes sur douze réussies ; `lakebridge` et `dungeon` à rejouer, `tob`, `warrior` et `wards` non jouées. Pour retirer BG2 HD, conserver EEex : le retour vanilla complet n'a pas été essayé.

<a id="sept-mods-ensemble"></a>**Fixpack, Unfinished Business, Ascension, Tweaks et SCS avant BG2 HD, Spell Revisions et LeUI après** · ZIP r7. Cartes, combats, sauvegarde et interface corrects. **Écran noir au début de Throne of Bhaal, avant le rêve du Solaire** : 2 essais sur 2 avec BG2 HD, 3 sur 4 après son retrait. Vient du mélange de mods ou de la scène lancée par la sonde, mod non identifié ; la même scène passe sur d’autres copies d’essai, avec les mêmes scripts. [Détail](../releases/BG2-HD-Upscale/docs/PILOTE_MODS_R3.md#zip-r7--essais-avant-publication).

### Règles générales tirées du pilote

- Pas d'ordre universel : le conseil dépend du mod et de la version de BG2 HD.
- Mod qui remplace des cartes : risque de tuiles brouillées ou de plantage quand son plan de carte (`WED`) et nos images (`TIS`) ne viennent pas du même mod. Mod qui ajoute seulement ses propres zones : pas de conflit constaté.
- Mod qui remplace des créatures ou des cartes : son rendu d'origine peut primer sur la HD, sans erreur.
- Mod qui ajoute ses propres zones : elles restent en résolution d'origine, sauf si elles réutilisent un décor du jeu.
- Mod d'interface : les images communes appartiennent au dernier installé.
- Mod qui redessine des effets de sorts : le poser après BG2 HD, sinon BG2 HD remet ses images.
- Mod qui retouche une animation du jeu à l'installation : le poser avant BG2 HD (Ascension échouait sinon, jusqu'à la r3).

### Non vérifié, à dire publiquement

- Autres combinaisons que les groupes joués, mods groupés un par un, autres langues, GOG, versions différentes. EET : autres mods, passage d'une campagne à l'autre, EEex posé par BG2 HD, [couverture et réserves](../releases/BG2-HD-Upscale/docs/historique/RELEASES_1.0.0.md#eet--enhanced-edition-trilogy).
- Quêtes complètes ; combat final de Southern Edge ; Fixpack composants 1 et 2 ; LeUI composants 1 et 2, magasins et autres résolutions ; contenus BG1 et SoD de BGGO.
- Retrait de BG2 HD : correct avec Fixpack, UB, Ascension, Tweaks et SCS installés avant, Spell Revisions et LeUI après ; avec LeUI et BP-BGT Worldmap avant. Ascension installé après : correct avec la r8. **Avec la r7 ou avant** : dialogues abîmés, jeu qui peut ne plus démarrer ([UNINSTALL-MOD-001](../pipeline/PROBLEMES_A_RESOUDRE.md#uninstall-mod-001--retrait-de-bg2-hd-sous-un-mod-installé-après)). Autres mods installés après : non essayés.
- Cause de l'écran noir avant le rêve du Solaire avec sept mods ; scène non jouée par le chemin normal du jeu avec ce mélange.
- Jeu lancé avec la r8 (contenu de jeu identique à la r7) ; r9 (EEex 1.3.1 accepté, nouveau fond de menu `GUIBG`) avec d'autres mods.
- UB, Tweaks, SCS et Dungeon Be Gone installés après BG2 HD ; Infinity UI++ installé avant. Composants non cités de ces mods.
- Ces cinq mods de sorts et de classes installés avant BG2 HD ; leurs autres composants ; choix des sous-races et écran des capacités de haut niveau de Talents of Faerûn.
- Les neuf mods de quêtes, de monstres et d'options installés avant BG2 HD ; leurs autres composants ; leurs quêtes jusqu'au bout ; rencontre des Élus de Cyric de Rogue Rebalancing ; effet `MAGICSTN` de Luremaster ; cinq des huit zones de Tales of the Deep Gardens et son entrée sur la carte du monde.
- Item Revisions, Cosmetic Enhancements et Tactics Remix installés avant BG2 HD ; leurs autres composants ; écran-titre et création de personnage avec eux ; rencontres de Tactics Remix.
- BP-BGT Worldmap : autres tailles de carte et composants ; AI Denoised Areas : cartes hors des 86 visitées ; Check the Bodies : quêtes, corvées complètes, installation avant BG2 HD.
- [Liste suivie](../releases/BG2-HD-Upscale/docs/PLAN_COMPATIBILITE_MODS.md) : 30 mods essayés sur la r3, EET sur la r5 adaptée.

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

L’ordre vérifié pour conserver les visuels LeUI est **BG2 HD, puis LeUI**. L’essai de priorité inverse a consisté à remplacer les 43 fichiers communs dans la copie. Le parcours WeiDU complet dans l’ordre inverse, joué le 2026-12-23 avec la 1.0.0 r3, décale les médaillons des trois campagnes et des icônes du HUD : [pilote r3](../releases/BG2-HD-Upscale/docs/PILOTE_MODS_R3.md#leui-491).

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

### Ascension v2.1.0 avec Sword Coast Stratagems v35.21

**Compatibilité validée sur les composants, l’ordre et les parcours ci-dessous.** Essais des 5 et 6 décembre 2026.

Windows, BG2EE Steam `2.7.3.0`, `fr_FR`, WeiDU `249`. Ordre EEex `1.2.0` → Ascension (`0/1300/1400`, langue `2`) → SCS (`2010/5900/6000/6800/6810`, langue `5`) → BG2 HD `0.1.0-beta.2 r1`. Archive `ascension-2.1.0.zip`, SHA‑256 `BD0EE14B3770D56104EAA81287C88A8672AFA889A35184FB308BE12D6D707E77`. [Ascension 2.1.0](https://github.com/Gibberlings3/Ascension/releases/tag/2.1.0) · [Composants SCS pour Ascension](https://gibberlings3.github.io/Documentation/readmes/readme-stratagems.html#ascension).

| Mesure | Résultat |
|---|---|
| Témoin Ascension → SCS | Les huit composants sélectionnés sont installés avec un code WeiDU `0`. Le sélecteur et le menu **Throne of Bhaal** s’affichent avec EEex. |
| Ressources avec BG2 HD | 14 composants HD, dont le Core, les atlas `100/110/120/125`, l’archive et les animations `2999/3104/3232/3233`, les cartes `5000/5010/5020/5030/5040`. Empreintes conservées pour `AR4000.BCS`, `AR5002.ARE`/`.BCS`, les ressources `.CRE`/`.BCS`/`.DLG` d’Illasera et Gromnir, `FINILLA.BCS`, `FINGROM.BCS`, `JUMJUM.BCS`, `RAMAZ.CRE` et les deux scripts de difficulté SCS. Diff d’`UI.MENU` limité aux dimensions du fond `GUIBG`. |
| Nouvelle partie et combat d’Illasera | Départ ToB avec Abdel en `AR4000`, chapitre `8`, difficulté « Améliorée ». Tileset x4, animation de zone préparée (`44` images, cadence `15 → 30`), dialogue des esprits puis entrée native d’Illasera et de ses alliés. Le journal de combat affiche des attaques et Hâte améliorée chez les chasseurs. Le premier passage atteint l’écran de défaite normal du personnage. |
| Transition après Illasera | Sauvegarde ToB rechargée, mode Histoire activé en jeu, combat rejoué et défaite des ennemis déclenchée par la sonde. Le jeu enregistre `SPRITE_IS_DEADillasera=1`, arme `DREAMSOLARTIMER` et lance la scène à son terme. Passage natif `AR4000 → AR4500`, tileset HD, pack d’animation x4 et dialogues avec la Solaire et Sarevok observés. |
| Palais de Gromnir | Déplacement de test vers `AR5002`. La scène de Sarevok a repris la main lors du premier placement. Une fois son dialogue terminé, chargement de la salle et des acteurs, tileset x4, puis sauvegarde `ASCENSIONGROMNIRQA` et rechargement. Le placement anticipé a ouvert le dialogue d’introduction à Saradush de Mélissanne. La reprise de `CUT225A` depuis la sauvegarde créée après son départ est restée en mode cinématique. Ce script attend le dialogue de `mel01`. |
| Combat et suite de Gromnir | Depuis cette sauvegarde, la sonde a déclenché l’hostilité, puis la défaite de Gromnir après son attaque sur Abdel. Le journal affiche ses dégâts contondants et de froid. Le jeu enregistre `SPRITE_IS_DEADgromnir=1`, `AddXP=1` en `AR5002`, `DEATHOFGROMNIR=1` et `MEL01GROMNIRDEATH=1`. Dialogue natif avec Mélissanne jusqu’à `MELISSANYAGAKILLJOB=1`, mise à jour des cartes et retour du HUD. Le bandeau bêta masque le haut de la notification du journal. |
| Signalement bêta | Formulaire ouvert depuis `AR5002`. ZIP local lisible, CRC valides. `report.txt` indique `Area: AR5002`, avec `InfinityLoader-startup.log`, `InfinityEngine-Enhancer.log`, `WeiDU.log` et `SETUP-BG2HD.DEBUG`. |
| Retrait de BG2 HD | Désinstallation WeiDU du Core et de ses dépendances, code `0`. EEex, les trois composants Ascension et les cinq composants SCS restent installés. Les 17 relevés de ressources, dont `UI.MENU` et une ressource absente d’`override/`, retrouvent les valeurs du témoin. `ASCENSIONGROMNIRQA` recharge en `AR5002` avec le HUD standard. |

L’accès à Gromnir par Saradush, le déclenchement naturel du combat, les renforts et le chapitre final restent à qualifier. Les sondes étaient propres au clone.

Preuves sous `backups/compat-tests/2026-12-05-ascension-v210/` · `ascension-scs-weidu.log`, `combined-weidu.log`, `combined-resource-diff.txt`, `combined-UI.diff`, `illasera-combat-manual.png`, `illasera-first-outcome.png`, `ascension-pocket-plane.png`, `ascension-combined-loader.log`, `ascension-combined-renderer.log`, `gromnir-reloaded.png`, `gromnir-entrance-retry-loader.log`, `gromnir-combat-1.png`, `gromnir-combat-outcome.png`, `gromnir-hud-restored.png`, `gromnir-combat-loader.log`, `gromnir-combat-renderer.log`, `ascension-report-form.png`, `ascension-beta-report.zip`, `ascension-remove-bg2hd.log`, `ascension-after-removal-weidu.log`, `ascension-after-removal-resource-hashes.json` et `ascension-after-removal-reload.png`.

### Enhanced Edition Fixpack Beta 2 · 6 décembre 2026

**Compatibilité validée sur les composants, l’ordre et les parcours ci-dessous.**

BG2EE Steam `2.7.3.0`, `fr_FR`, WeiDU `249`. Ordre Fixpack `0` (« Correctifs principaux », langue WeiDU `3`) → EEex `1.2.0` (`0/1`) → BG2 HD `0.1.0-beta.2 r1` (`0/100/110/120/125/1030/1040/1050/2180/2190/6100/6110`). L’archive officielle `lin-eefixpack-Beta_2.zip` a été contrôlée par CRC et SHA‑256 `8EDC6CF401FF9BCF6200A35EE84EB7B8AF35DE99CAC44E6F50074864E791842A`. L’amont recommande l’installation du Fixpack en premier et indique `2.6.6.0` comme version de référence de BG2EE. Le français du Fixpack permet le composant principal. La distribution Beta 2 ne fournit pas de mise à jour des textes BG2EE en français. [Publication](https://github.com/Gibberlings3/EE_Fixpack/releases/tag/Beta_2) · [Documentation](https://gibberlings3.github.io/Documentation/readmes/readme-eefixpack.html).

| Mesure | Résultat |
|---|---|
| Témoin Fixpack → EEex | Codes WeiDU `0`. La réinstallation d’EEex a rétabli une cible `Baldur.exe` alors que ce fichier était déjà un lanceur dans le clone. Cible locale rétablie sur `BaldurReal.exe`. Nouvelle partie en français avec Abdel, introduction d’Irenicus, recrutement d’Imoen et sauvegarde `FIXPACKDUNGEONQA` en `AR0602`. |
| Ressources avec BG2 HD | 12 composants installés, code WeiDU `0`. 18 ressources sur 22 ont la même empreinte que le témoin. Les scripts d’Aerie et d’Imoen, les dialogues, les cinq fichiers `.ARE`, les deux TLK françaises et `BYSTAND1.BCS` conservent leurs empreintes. Le correctif Fixpack de ce dernier script conserve `GlobalLT("Chapter","GLOBAL",2)`. Les trois scripts modifiés par BG2 HD sont `CUT01.BCS`, `CUT86A.BCS` et `AR0607.BCS`. Le diff d’`UI.MENU` se limite aux dimensions du fond `GUIBG`. |
| Sortie du donjon et Promenade | Reprise de `FIXPACKDUNGEONQA` avec le HUD et les cartes HD. La sonde a placé le groupe près de la sortie d’`AR0603`. Un clic sur la sortie native a lancé `TELE0700` et `CUT01`. Arrivée en `AR0700`, effondrement HD de `00:28:10.021` au retour du terrain natif à `00:28:17.022`. Les Mages Cagoulés emmènent Imoen, puis Ler parle à Abdel au chapitre 1 et les contrôles reviennent. Sauvegarde `FIXPACKCIRCUSQA`. |
| Kalah, animation désactivée | Depuis `FIXPACKCIRCUSQA`, la sonde a placé Abdel en `AR0606` et provoqué la défaite de Kalah. Effets natifs visibles, transfert en `AR0607` avec `TELEKA=1`, dialogues de Kalah et Quayle, recrutement d’Aerie. |
| Options et Kalah, animation activée | En français, **Options BG2 HD → Installation → Animations personnalisées**. La case « Illusion de Kalah » écrit `EnableCustomAnimationAR0606=true` après application. Après redémarrage, même sauvegarde et même sonde. `CUT86A` lance la vidéo à `00:38:07.872` et présente `158/158` images à `00:38:14.436`. Arrivée en `AR0607` avec `TELEKA=1`, recrutement d’Aerie, sortie native vers `AR0700`, dialogue du soldat amnien et sauvegarde `FIXPACKPOSTKALAH`. |
| Signalement bêta | Formulaire ouvert en `AR0607` pendant le dialogue. ZIP local et CRC vérifiés. `report.txt` indique `Area: AR0607`. Les quatre journaux attendus sont présents. |
| Retrait de BG2 HD | WeiDU retire les 12 composants, code `0`. Les trois entrées actives et les 22 empreintes de ressources retrouvent exactement les valeurs du témoin Fixpack → EEex. `FIXPACKPOSTKALAH` recharge en `AR0700` avec Aerie et le déplacement du groupe fonctionne. |

Preuves sous `backups/compat-tests/2026-12-06-eefixpack-beta2/` · `fixpack-install.log`, `fixpack-eeex-weidu.log`, `combined-weidu.log`, `combined-resource-diff.txt`, `combined-CUT01.baf.diff`, `combined-CUT86A.baf.diff`, `combined-AR0607.baf.diff`, `combined-UI.MENU.diff`, `fixpack-baseline-dungeon-hud.png`, `fixpack-promenade-debris.png`, `fixpack-promenade-ler.png`, `fixpack-disabled-loader.log`, `fixpack-disabled-renderer.log`, `fixpack-options-animations-enabled.png`, `fixpack-enabled-loader.log`, `fixpack-enabled-renderer.log`, `fixpack-circus-exit.png`, `fixpack-beta-report.zip`, `fixpack-remove-bg2hd.log`, `after-removal-resource-diff.txt` et `fixpack-after-removal-reload.png`.

### The Tweaks Anthology v18 · 6 décembre 2026

**Compatibilité validée sur la sélection, l’ordre et les parcours ci-dessous.**

BG2EE Steam `2.7.3.0`, `fr_FR`, WeiDU `249`. Ordre EEex `1.2.0` → Tweaks v18 (français, indice `2`) → BG2 HD `0.1.0-beta.2 r1` (`0/100/110/120/125/1030/4200/4210`). Composants Tweaks `10` casques masqués, `20` avatar de mage d’Imoen, `60` animations d’armes, `170` icônes non uniques, `1210` vitesses de BG1 et `2020` épée bâtarde à deux mains. Archive officielle `lin-cdtweaks-v18.zip`, CRC valides et SHA‑256 `20281A31D58B871B995B51643551083AB129F65783173113E885980A284C3ED1`. [Version v18](https://github.com/Gibberlings3/Tweaks-Anthology/releases/tag/v18) · [Documentation des composants](https://gibberlings3.github.io/Documentation/readmes/readme-cdtweaks.html).

| Mesure | Résultat |
|---|---|
| Témoin EEex → Tweaks | Six composants actifs dans WeiDU, code `0`. Partie neuve avec Abdel, dialogue d’Imoen puis HUD utilisable en `AR0602`. La sonde a fourni l’équipement du test. Armure de plates, casque, rondache et épée bâtarde équipés. Le casque est présent dans son emplacement et invisible sur l’avatar. Sauvegarde `TWEAKSEQUIPQA`. |
| Ressources avec BG2 HD | Huit composants installés, code WeiDU `0`. Sur 17 relevés, 14 identiques, deux ressources absentes dans les deux configurations, et seul `UI.MENU` change. Son diff se limite au fond `GUIBG`. Les variantes d’Imoen `IMOEN10/15/211.CRE` gardent l’animation `0x6210`, les trois fichiers d’animation contrôlés gardent `move_scale=7`, et les fichiers d’équipement et les deux TLK françaises gardent leurs empreintes. |
| Sprites et silhouettes HD | Rechargement de `TWEAKSEQUIPQA` et déplacement en `AR0602`. Casque toujours masqué, armure, arme et rondache visibles. Le renderer compose les sprites x2 des animations `0x6100` et `0x6210`. La sonde applique l’avatar de guerrière humaine `0x6110` à Abdel pour exercer le corps couvert par `4210`. Le renderer confirme les couches HD du corps `CHFF4INV`, de l’épée `WPNS0INV` et de la rondache `WPNC0INV`. |
| Conversion de l’épée bâtarde | Conversion activée via le bouton sac, puis variante à deux mains équipée. Le jeu conserve la rondache dans l’emplacement sans l’afficher ni appliquer son bonus de CA. Le renderer confirme `WQNS2G1` et `WPNS2INV`. Le fichier `BALDUR.GAM` de `TWEAKS2HQA` contient `C!BS1`. Sauvegarde rechargée avec la même arme et la silhouette attendue. |
| Signalement bêta | ZIP local lisible, CRC valides, `Area: AR0602` et quatre journaux attendus. |
| Retrait de BG2 HD | WeiDU retire les huit composants. Les huit entrées actives EEex et Tweaks ainsi que les 17 relevés retrouvent les valeurs du témoin. La sauvegarde `TWEAKS2HQA` recharge avec l’armure et l’arme convertie. |

Les contrôles en jeu portent sur l’équipement, le déplacement, les avatars et la conversion de l’arme. Les animations d’attaque du composant `60`, le catalogue d’icônes du `170` et l’ordre inverse restent à qualifier.

Preuves sous `backups/compat-tests/2026-12-06-tweaks-v18/` · `tweaks-only-weidu.log`, `combined-weidu.log`, `tweaks-fixture-properties.txt`, `combined-resource-diff.txt`, `combined-UI.diff`, `tweaks-baseline-equipped.png`, `tweaks-hd-equipped.png`, `tweaks-hd-female-paperdoll.png`, `tweaks-hd-two-handed-reload.png`, `tweaks-combined-loader.log`, `tweaks-combined-renderer.log`, `tweaks-beta-report.zip`, `tweaks-remove-bg2hd.log`, `after-removal-resource-diff.txt` et `tweaks-after-removal-reload.png`.

### Stockage des essais

Réutilisation du témoin EEex pour Dungeon Be Gone. Suppression des anciens clones et du ZIP bêta décompressé après conservation des preuves, du ZIP de release et des profils archivés. Gains `104543309824` octets sur `G:` et `303259648` sur `C:`. Suppression du dernier clone Dungeon Be Gone et des extractions après validation de l’archive du profil. Gains supplémentaires `6795915264` octets sur `G:` et `479232` sur `C:`. Reçus `backups/compat-tests/2026-12-05-dbg-v17/storage-cleanup.json` et `cleanup-dbg.json`.

Dernière copie de jeu des essais bêta, `backups/compat-tests/2026-12-06-tweaks-v18/tweaks-playtest/`, supprimée le 2026-12-24 avec celles de la campagne r3. Copie déplacée après retrait du Fixpack. État de fin d’essai · EEex → Tweaks après retrait de BG2 HD et de la sonde. Les deux extractions temporaires de sprites et de silhouettes ont été retirées (`4504984078` octets). Les dossiers de preuves Ascension et Fixpack restent en place.
