# Plan de compatibilité des mods BG2EE

Cible courante · BG2 HD `1.0.0 r1` x2 splash, BG2EE Steam `2.7.3.0`, EEex `1.2.0`, Windows x64. [Reçu ZIP](../manifests/local-archive-1.0.0-r1-area-animations-x2-splash.json). Steam Clean à qualifier avant les nouveaux essais. [Rapport des essais historiques](../../../docs/COMPATIBILITE_MODS.md) : résultats liés aux versions effectivement testées.

## Ordre des essais

| Priorité | Mod | Vérification |
|---|---|---|
| 1 | Unfinished Business, composant Kalah | Cirque `AR0606`, retour `AR0607`, suite de la quête, sauvegarde et rechargement. [Source](https://pocket-plane-group.github.io/readmes/readme-ub.html) |
| 2 | LeUI, puis Infinity UI++ séparément | Menu principal, HUD, carte, pause, options BG2 HD et bouton bêta. Comparer les composants d’interface HD installés et retirés. [LeUI](https://github.com/r-e-d/LeUI) · [Infinity UI++](https://forums.beamdog.com/discussion/87209/mod-infinity-ui-v1-21) |
| 3 | Sword Coast Stratagems, puis Ascension + SCS | Combat et réglage de difficulté dans SoA, transitions de combat dans ToB. Ascension avant SCS. [SCS](https://gibberlings3.github.io/Documentation/readmes/readme-stratagems.html) · [Ascension](https://gibberlings3.github.io/Documentation/readmes/readme-ascension.html) |
| 4 | Enhanced Edition Fixpack | Installation tôt dans sa copie, intégrité des scripts et transitions du cirque et de la Promenade. [Source](https://gibberlings3.github.io/Documentation/readmes/readme-eefixpack.html) |
| 5 | The Tweaks Anthology | Sélection de composants d’apparence et de règles, sprites et silhouettes après équipement et rechargement. [Source](https://gibberlings3.github.io/Documentation/readmes/readme-cdtweaks.html) |
| 6 | Spell Revisions, Item Revisions, Southern Edge, Kelsey, Bubb’s Spell Menu Extended | Sorts et projectiles, nouvelles zones, compagnons et HUD. Tester Bubb sur la version exacte du jeu. [Sorts](https://github.com/Gibberlings3/SpellRevisions) · [Objets](https://github.com/Gibberlings3/ItemRevisions) · [Zones](https://downloads.weaselmods.net/athkatlan-grounds/) · [Kelsey](https://www.pocketplane.net/kelsey/) · [Bubb](https://github.com/Bubb13/Bubbs-Spell-Menu-Extended/releases/tag/v5.2) |
| À part | Enhanced Edition Trilogy | Base dédiée, ordre EET et scénarios BG1/SoD/SoA/ToB. [Source](https://github.com/Gibberlings3/EET) |

## Batterie par configuration

1. Utiliser une copie de jeu et un profil de sauvegarde dédiés. Capturer les témoins jeu + EEex, jeu + EEex + BG2 HD et mod + EEex. Ajouter BG2 HD au témoin avec le mod. Tester l’ordre inverse si les fichiers ou les scripts se chevauchent.
2. Noter versions, SHA-256, langue, ordre et composants WeiDU. Comparer les ressources effectives et les journaux. Vérifier les fichiers de carte, scripts, créatures, dialogues et menus réellement touchés.
3. Vérifier le lancement jusqu’au menu, une nouvelle partie et le chargement d’une sauvegarde du même ensemble de mods. Pour les modifications d’`ARE`, utiliser une nouvelle partie ou une zone encore absente de `BALDUR.SAV`. Jouer la scène ciblée, sauvegarder dans un nouveau créneau et recharger. Pour Kalah, rejouer la sortie du cirque avec l’animation personnalisée active puis désactivée.
4. Ouvrir le formulaire bêta et vérifier en local la carte dans `report.txt` et les journaux du ZIP. Conserver une preuve distincte pour le lancement Steam lorsqu’il est possible dans le périmètre de test.
5. Retirer BG2 HD en conservant EEex. Vérifier le journal WeiDU et le rechargement d’une sauvegarde du mod, sur la copie de test.
6. Après les essais isolés, qualifier un ordre combiné. Publier les résultats au niveau de la combinaison, du composant et du scénario exécuté.
