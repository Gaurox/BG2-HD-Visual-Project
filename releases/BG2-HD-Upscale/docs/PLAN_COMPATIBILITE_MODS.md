# Suivi de compatibilité des mods BG2EE

**Campagne terminée le 2026-12-24 : 31 mods joués, 26 compatibles, 4 partiels, 1 déconseillé.** Verdicts à jour : [version 1.0.0 r8](../../../docs/COMPATIBILITE_MODS.md#version-100-r8--24-décembre-2026). Tableaux ci-dessous : état sur la r3, correctifs ultérieurs signalés.

## Base de qualification

- BG2 HD `1.0.0 r3` · décor ×2 · splash · [reçu ZIP](../manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json).
- BG2EE Steam `2.7.3.0` · EEex `1.2.0` · Windows x64.
- Steam Clean + r3 qualifiés par l’utilisateur le 2026-12-23. [État release](PROCHAINE_RELEASE.md#état-courant).
- [Rapport des essais historiques](../../../docs/COMPATIBILITE_MODS.md) · 8 mods partiellement qualifiés sur la bêta.
- [Témoin express r3](RESULTATS_REFERENCE_COMPAT_R3.md) : parcours automatisé intégral, six modules `ui`, `maps`, `events`, `combat`, `equipment`, `protections` validés ensemble sur r3 seule en 109 s ; avec les 15 [branches destructives](PARCOURS_COMPATIBILITE_EXPRESS_R3.md#branches-destructives), 350,9 s. [Sélection et extensions](PARCOURS_COMPATIBILITE_EXPRESS_R3.md#modules-optionnels-exécutables).
- Liste retenue le 2026-12-23 : 31 mods. Joués sur r3 : 30/31 (pilote) ; EET, le dernier, joué avec la r5 adaptée, [synthèse pour la page publique](../../../docs/COMPATIBILITE_MODS.md#version-100-r8--24-décembre-2026). [Parcours écrit préparé](PARCOURS_COMPATIBILITE_MODS_R3.md).

## Liste de suivi r3

États : `À reprendre` (essai historique), `À tester`, `En cours`, `Bloqué`, `Qualifié partiellement`, `Qualifié` (périmètre indiqué dans le résultat).

### Mods déjà testés en bêta

| Mod | Version historique | Priorité | Périmètre principal | État r3 |
|---|---|---|---|---|
| [Sword Coast Stratagems](https://gibberlings3.github.io/Documentation/readmes/readme-stratagems.html) (SCS) | 35.21 | Très haute | IA, combat, difficulté, Kalah | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#mods-de-contenu-groupés), propre, joué groupé, mod → r3 |
| [Enhanced Edition Fixpack](https://gibberlings3.github.io/Documentation/readmes/readme-eefixpack.html) | Beta 2 | Très haute | Scripts, zones, transitions | Partiel · [pilote](PILOTE_MODS_R3.md#fixpack-beta-2), sprites sans HD ; OH5000 corrigée en r4, Fixpack avant BG2 HD, rejoué sur la r7 |
| [The Tweaks Anthology](https://gibberlings3.github.io/Documentation/readmes/readme-cdtweaks.html) | 18 | Très haute | Équipement, sprites, silhouettes | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#mods-de-contenu-groupés), propre, joué groupé, mod → r3 |
| [Unfinished Business](https://pocket-plane-group.github.io/readmes/readme-ub.html) | 28 | Très haute | Kalah, Myara, Spellhold | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#mods-de-contenu-groupés), propre, joué groupé, mod → r3 |
| [Lefreut’s Enhanced UI](https://github.com/r-e-d/LeUI) (LeUI) | 4.9.1 | Très haute | Interface, HUD, options BG2 HD | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#leui-491), propre ; ordre indifférent depuis la r4, rejoué sur la r7 |
| [Infinity UI++](https://forums.beamdog.com/discussion/87209/mod-infinity-ui-v1-21) | 1.41 | Très haute | Interface, HUD, options BG2 HD | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#infinity-ui-141), propre, r3 → mod |
| [Ascension](https://gibberlings3.github.io/Documentation/readmes/readme-ascension.html) | 2.1.0 | Haute | Combats et transitions ToB, avec SCS | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#mods-de-contenu-groupés), propre ; ordre indifférent depuis la r4, rejoué sur la r7 |
| Dungeon Be Gone | 1.7 | Haute | Jasper, raccourci du donjon, Promenade, UTF-8 FR | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#mods-de-contenu-groupés), propre, joué groupé, mod → r3 |

### Mods déjà prévus

| Mod | Périmètre principal | État r3 |
|---|---|---|
| [Spell Revisions](https://github.com/Gibberlings3/SpellRevisions) | Sorts et effets | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#sorts-et-visuels), propre, joué groupé, r3 → mod |
| [Item Revisions](https://github.com/Gibberlings3/ItemRevisions) | Objets, équipements | Joué groupé sur r3 ; boucliers alternant HD / origine, [détail](PILOTE_MODS_R3.md#objets-apparences-et-combats-tactiques) |
| [Bubb’s Spell Menu Extended](https://github.com/Bubb13/Bubbs-Spell-Menu-Extended) | EEex, menu des sorts | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#sorts-et-visuels), propre, joué groupé, r3 → mod ; menu vu vide |
| [Southern Edge](https://downloads.weaselmods.net/athkatlan-grounds/) | Nouvelles cartes | Compatible r3, ordre indifférent, [pilote](PILOTE_MODS_R3.md#southern-edge-60) |
| [Kelsey](https://www.pocketplane.net/kelsey/) | Nouveau compagnon | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |

### Nouveaux candidats · graphismes et interface

| Mod | Périmètre principal | État r3 |
|---|---|---|
| [Baldur’s Gate Graphics Overhaul](https://github.com/Spellhold-Studios/Baldurs-Gate-Graphical-Overhaul) (BGGO) | Cartes, éclairage, décors jour/nuit ; priorité haute | Partiel r3 : BG2 HD puis BGGO seulement, l'inverse plante, [pilote](PILOTE_MODS_R3.md#bggo-36) |
| [Better Spell Visual](https://github.com/subtledoctor/Better-Spell-Visuals) | Effets visuels des sorts ; priorité haute ; exige Spell Revisions 4 | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#sorts-et-visuels), propre, joué groupé, r3 → mod |
| Enhanced Edition: Cosmetic Enhancements | Icônes, armes, projectiles | Joué groupé sur r3 : propre, [détail](PILOTE_MODS_R3.md#objets-apparences-et-combats-tactiques) |
| [BP-BGT Worldmap](https://github.com/SpellholdStudios/BP-BGT-Worldmap) | Carte du monde | **Partiel** jusqu'à la r6 : BG2 HD puis le mod seulement ; ordre inverse corrigé dans la r7 et rejoué sur ce ZIP, [pilote](PILOTE_MODS_R3.md#bp-bgt-worldmap-1311) |
| [Reveal Hidden Gameplay Options](https://forums.beamdog.com/discussion/64524/) | Options graphiques, interface | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |
| BG2EE AI Denoised Areas | Remplacement des textures de cartes | **Déconseillé** : installé après, nos cartes `AR*` perdent la HD ; avant, il n'a aucun effet. Aucun plantage, [pilote](PILOTE_MODS_R3.md#ai-denoised-areas-v220506) |

### Nouveaux candidats · gameplay et combat

| Mod | Périmètre principal | État r3 |
|---|---|---|
| [IWDification](https://www.gibberlings3.net/mods/spells/iwdification/) | Sorts, animations, transformations ; priorité haute | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#classes-et-sorts-dicewind-dale), propre, joué groupé, r3 → mod |
| [Talents of Faerûn](https://gibberlings3.github.io/Documentation/readmes/readme-dw_talents.html) | Classes, sorts, interface ; priorité haute | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#classes-et-sorts-dicewind-dale), propre, joué groupé, r3 → mod |
| aTweaks | Créatures, capacités | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |
| Rogue Rebalancing | Équipements, combats | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |
| Tactics Remix | Rencontres, combats | Joué groupé sur r3 : propre, rencontres non jouées, [détail](PILOTE_MODS_R3.md#objets-apparences-et-combats-tactiques) |

### Nouveaux candidats · quêtes et contenus

| Mod | Périmètre principal | État r3 |
|---|---|---|
| Quest Pack | Quêtes existantes | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |
| Wheels of Prophecy | Événements ToB | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |
| Tales of the Deep Gardens | Nouvelles cartes | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#tales-of-the-deep-gardens-1297), propre, joué groupé, r3 → mod |
| [Trials of the Luremaster](https://github.com/Argent77/A7-TotLM-BG2EE) | Décors importés d’Icewind Dale | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |
| Dark Tidings | Nouvelles zones, créatures | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#quêtes-monstres-et-options), propre, joué groupé, r3 → mod |
| Check the Bodies | Extension de campagne | Qualifié partiellement · [pilote](PILOTE_MODS_R3.md#check-the-bodies-30), propre, r3 → mod, 122 zones ouvertes |

### Installation dédiée

| Mod | Périmètre principal | État r3 |
|---|---|---|
| [Enhanced Edition Trilogy](https://github.com/Gibberlings3/EET) (EET) | Fusion BG1/SoD/SoA/ToB | r5 refusée ; acceptée depuis la r6, cinq scènes à rejouer, [détail](historique/RELEASES_1.0.0.md#eet--enhanced-edition-trilogy) |

Autres références : [catalogue BG2EE de La Couronne de Cuivre](https://lacouronnedecuivre.github.io/lcc-docs/listes_mods/liste_mods1_bg2.html) · [annuaire Sigil](https://github.com/Sigil-IE/Sigil).

## Reste à faire

| Ordre | Mods | Clone | Point à trancher |
|---|---|---|---|
| 1 | EET | — | Cinq scènes à rejouer sur la r6, [détail](historique/RELEASES_1.0.0.md#eet--enhanced-edition-trilogy) |

## Parcours reproductible

[PARCOURS_COMPATIBILITE_MODS_R3.md](PARCOURS_COMPATIBILITE_MODS_R3.md) : checkpoints, commandes console/EEex, événements natifs, batterie commune, tests spécifiques et matrice des 31 candidats.

[PARCOURS_COMPATIBILITE_EXPRESS_R3.md](PARCOURS_COMPATIBILITE_EXPRESS_R3.md) : cinq stations automatisées et six modules optionnels, substitutions spécifiques aux 31 mods. À privilégier pour le premier passage ; référence complète pour les approfondissements.

[REPRISE_AUTOMATISATION_COMPAT_R3.md](REPRISE_AUTOMATISATION_COMPAT_R3.md) : lancement, architecture Python/EEex, ajout de modules, difficultés connues et priorités. [Résultats de référence](RESULTATS_REFERENCE_COMPAT_R3.md) : circuit seul ~44–48 s, six modules + circuit 109 s. Scènes propres aux mods : `MOD_BRANCHES`.

[PILOTE_MODS_R3.md](PILOTE_MODS_R3.md) : **[méthode de test](PILOTE_MODS_R3.md#méthode-de-test)**, clonage, installation, audit et résultats des trente mods joués.

## Configuration et résultats

- Copies de jeu et profils de sauvegarde dédiés. Versions et composants WeiDU exacts, langue, ordre d’installation. Fixpack tôt ; Ascension avant SCS ; LeUI et Infinity UI++ séparément.
- Avant chaque mod : [programme écrit](PILOTE_MODS_R3.md#1-programmer-avant-de-jouer), un cycle complet au premier essai (~6 min), puis reprises ciblées, 3 min au plus. Témoin r3 acquis, non rejoué. Ordre inverse seulement si l'audit laisse une question ouverte.
- Pour les zones modifiées, partie neuve ou zone absente de `BALDUR.SAV`. Ressources effectives, parcours ingame, journaux et sauvegarde/rechargement ; retrait de BG2 HD si pertinent.
- Version finale : options BG2 HD et journaux runtime ; formulaire de signalement bêta retiré.
- Reporter mod/version, composants, ordre, scénario, résultat et liens utiles dans le [rapport unique](../../../docs/COMPATIBILITE_MODS.md). Mettre à jour la ligne du suivi. Une combinaison de mods a son résultat propre.
- Correctifs acceptés pour future release : [delta](PROCHAINE_RELEASE.md#delta-à-intégrer).

## Ménage de fin de campagne

**Fait le 2026-12-24** (décision utilisateur) : 28 dossiers supprimés, 565 Go libérés sur G:.

- `backups/compat-tests/` : 21 clones `r3-mods/*/game/`, `2026-12-24-r7-zip/package/`, `2026-12-06-tweaks-v18/tweaks-playtest/`, témoin `2026-12-23-r3-express/game/`.
- `G:/AI/EET_Test/` : `BG1EE`, `BG2EE`, `test-eeex-r6`. `G:/AI/BG1_Autoroll_Classic_Test/`.
- Conservés : runs, captures, journaux, audits, archives des mods, seed `Q-PROM-2`, sauvegardes de `EET_Test`. `WeiDU.log` final de chaque copie : `WeiDU-final-<dossier>.log`, à côté.
- Nouvel essai de mod : refaire d'abord un témoin (BG2EE 2.7.3.0 + EEex 1.2.0 + dernier ZIP), puis adapter `WITNESS` dans [compat_clone.py](../tools/compat_clone.py) et `--game-root` de [compat_express_run.py](../tools/compat_express_run.py).
- EET : installation à refaire avant de rejouer `lakebridge` et `dungeon`.

## Journal des décisions

| Date | Décision |
|---|---|
| 2026-12-23 | R3 validée ; liste de 31 candidats retenue ; qualification et automatisation à venir. |
| 2026-12-23 | Parcours écrit établi pour les 31 candidats, commandes stock et scripts amont examinés ; aucun essai r3 lancé. |
| 2026-12-23 | Alternative express écrite : cinq stations, une interaction spécifique par mod ; parcours complet conservé. |
| 2026-12-23 | Pilote express complet validé sur r3 seule ; six modules optionnels rejoués ensemble en 109 s. Reprise documentée, 0/31 mods tiers qualifiés. |
| 2026-12-23 | Pilote de quatre mods ouvert. Fixpack joué dans les deux ordres : parcours complet OK, conflits de cartes AR1401 et OH5000, 1834 sprites HD en rendu natif. |
| 2026-12-23 | Lot OH5000 préparé pour la prochaine release à la demande de l’utilisateur ; ordre recommandé avec ce lot : Fixpack → EEex → BG2 HD. Rectification : carte locale OH5000 brouillée en r3 → Fixpack. |
| 2026-12-23 | LeUI 4.9.1 joué dans les deux ordres : r3 → LeUI propre ; LeUI → r3 décale médaillons et icônes du HUD (65 fichiers communs). |
| 2026-12-23 | Lot LeUI préparé pour la prochaine release à la demande de l’utilisateur : images LeUI conservées, 22 empreintes retirées du contrôle de l’installateur. |
| 2026-12-23 | Southern Edge 6.0 joué dans les deux ordres : compatible. BGGO 3.6 : r3 → BGGO jouable avec pertes de HD ; BGGO → r3 plante en AR6100 et OH5400. Pilote de quatre mods terminé. |
| 2026-12-23 | Méthode allégée à la demande de l’utilisateur : un ordre et un passage par mod, contenus groupés, seuls les échecs rejoués. |
| 2026-12-23 | Six mods de la bêta rejoués sur r3 : Infinity UI++ propre après BG2 HD ; UB, Ascension, Tweaks, SCS et Dungeon Be Gone propres ensemble avant BG2 HD. Ascension refuse de s’installer après BG2 HD. |
| 2026-12-23 | Accord utilisateur pour corriger le refus d’Ascension : `SPSUMGTE.bam` en RLE/BAMC, pixels identiques, [lot préparé](historique/RELEASES_1.0.0.md#spsumgte-et-ascension). |
| 2026-12-23 | Méthode révisée à la demande de l’utilisateur : programme écrit avant chaque mod, scènes limitées aux ressources touchées, liste des acquis à ne pas rejouer. |
| 2026-12-23 | Précision de l’utilisateur : un cycle complet en début de test de chaque mod, puis tests ciblés aux reprises ; jamais plusieurs cycles complets. |
| 2026-12-23 | Spell Revisions, Better Spell Visual et Bubb (clone `Spells`), IWDification et Talents of Faerûn (clone `Classes`) joués après BG2 HD : propres. Risque relevé, non constaté : effet HD choisi par nom et dimensions, sans contrôle du contenu. |
| 2026-12-23 | Kelsey, Dark Tidings, Luremaster, Quest Pack, Wheels of Prophecy, Rogue Rebalancing, aTweaks et Hidden Gameplay Options joués ensemble après BG2 HD (clone `Quests`) : propres. Textes français de Wheels hors UTF-8, défaut du mod. |
| 2026-12-23 | Tales of the Deep Gardens ajouté au clone `Quests` : propre. |
| 2026-12-23 | Item Revisions, Cosmetic Enhancements et Tactics Remix joués ensemble après BG2 HD (clone `Items`). Un écart BG2 HD : avec les boucliers d’Item Revisions, le personnage alterne entre HD et rendu d’origine. Décision utilisateur : défaut assumé et déclaré, pas de correction moteur. |
| 2026-12-24 | Demande utilisateur : trois derniers mods joués en autonomie. Check the Bodies propre. BP-BGT Worldmap propre après BG2 HD, carte du monde cassée avant. AI Denoised Areas sans plantage, mais remplace nos cartes ou reste sans effet. Aucun correctif BG2 HD fait. |
| 2026-12-24 | Demande utilisateur : correctif de la carte du monde préparé pour la r7 et vérifié en jeu dans l'ordre mod → EEex → BG2 HD. |
| 2026-12-24 | Demande utilisateur : essais avant publication sur le ZIP r7, [résultats](PILOTE_MODS_R3.md#zip-r7--essais-avant-publication). Installation et jeu propres ; retrait de BG2 HD défectueux si Ascension est installé après. |
| 2026-12-24 | Demande utilisateur : retrait corrigé et livré dans la r8, rejoué sur `R7Avant` avec les fichiers du ZIP (réinstallation, puis retour vanilla complet, dialogues intacts). Jeu non lancé avec la r8. |
| 2026-12-24 | Revue de la documentation demandée par l'utilisateur : campagne terminée, états périmés corrigés, écran noir du mélange de sept mods ajouté au rapport public. |
