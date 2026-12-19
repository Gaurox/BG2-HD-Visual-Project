# QA sprites BG2 HD · invocations CLUA r13

- Suivi courant des retests v13 : [QA V2](QA_CLUA_R13_V2.md). Cette fiche V1 conserve les résultats historiques.
- Référence · r13 ×2 splash, composant 4200, catalogue `A48EECFE22FBB358B296293058264867A2D74311C1AB2C5CCD8BF14D9421F204`.
- Couverture · 331 IDs d’animation, une créature stock sélectionnée par ID quand elle existe.
- Reprise · prendre le premier lot H sans résultat consigné. À chaque validation utilisateur, mettre à jour le statut du lot ici avant de donner le suivant.
- Point de reprise · Steam dev, catalogue `04EF48D57E2AE823`. H02–H20 validés, série H close hors H01. Restent sans résultat consigné · H01 (essais individuels), série V, IDs sans CRE stock. H01 reste reporté pour des essais individuels.
- Retest v13, 2026-12-18 12:27–12:28 · H02, H03 et H04 validés en jeu par l’utilisateur, catalogue `F1C2B1557241563D`. Logs : 30/30 IDs composés HD ×2 et intermédiaires observés, zéro avertissement depuis le démarrage. Roturier `0x6103` : bouclier WQSC0G1 et variantes A1/A3/A5 intégrés au composite HD à trois couches. [Correctif catalogue](../docs/measurements/character-shield-routes-20261218-v1/README.md).
- Multipart, 2026-12-18 · QA utilisateur v10/v11 acquise pour `0x1000/1100/1200` (tuiles, transitions vanilla, alpha du dragon rouge). v12 Steam dev : correction alpha étendue à `0x1200..0x1208`. Autres IDs H01 : QA à reprendre.
- Console · une ligne Lua par lot groupé, avec `for _, resref in ipairs({...}) do C:CreateCreature(resref) end`. Les listes ci-dessous indiquent aussi les codes individuels.
- État · hostilité et présence d’une IA lues dans les CRE stock. Combat, animation et 30 i/s restent à observer en jeu. Consigner le lot, les IDs, les échecs et la configuration active lors du test.

## Série H · invocations hostiles avec IA

195 codes, 19 lots complets puis 5 invocations. Les CRE sont classées ENEMY à la création. Leur IA peut dépendre de la zone ou d’un déclencheur.

### H01 · 001–010

État · reporté. Tester les dix créatures individuellement. Reprendre les invocations groupées à H02.

Défauts signalés le 2026-12-17 · tuiles visibles sur gros dragons et tanar'ri. Captures Steam du 2026-12-17 entre 00:19:51 et 00:20:40.
- `DEMBAL02` (`0x1100` TANARRI, MonsterQuadrant 4 parties) · rendu pixelisé avec coutures. Le journal indique un repli natif, et non la texture HD : `00:19:12.606 Registered MonsterQuadrant animation 0x1100 replaced 0/4 native parts (target Realize=4, foreign Realize=0)`. Même avertissement sur `0x1000` (wyverne) et `0x1300` (Démogorgon, 22:40 puis 00:22). Ce message n'apparaît qu'une fois par animation et par processus : la fréquence du repli est inconnue.
- `DRAGRED` (`0x1200`, MonsterMulti 9 parties) · `replaced 9/9`, rendu HD. Bout d'aile coupé net au bord d'une partie, et pixels sombres détachés sur les contours. Ce défaut est déjà signalé au pilote de [creature-rife-multipart-20261215-v1](../pipeline/recipes/creature-rife-multipart-20261215-v1/README.md) : chaque partie est recoupée dans son rectangle natif.
- Test A/B en cours, 2026-12-17 · `EnableCreatureSpriteInterpolation = false` dans l'INI de Steam dev. Cette clé coupe le 30 i/s de **toutes** les créatures. INI d'origine sauvegardée sous `.work/clua-sprites-r13/interp-off-ab-20261217/InfinityEngine-Enhancer.ini.before` ; la recopier, jeu fermé, pour annuler le test. Retester `DEMBAL02` et `DRAGRED`.
- Résultat A/B, session lancée à 00:29:27 · aucune ligne `intermediate frame shown`, donc le 30 i/s est bien coupé. `0x1100` reste en repli natif : `00:29:55.692 replaced 0/4 native parts`. Pour l'utilisateur, aucune tuile visible sur le tanar'ri, probablement parce qu'il est rendu en version d'origine. `0x1200` affiche `replaced 9/9` et `all 6 submitted draws HD`, mais une couture reste visible (capture `20261217003043_1.jpg`) : fines lignes horizontales au bord des parties, pixels sombres sur le contour des ailes. Conclusion : aucun des deux défauts ne vient du 30 i/s. La QA en jeu de MultiNew n'avait jamais été faite ([SPRITES_Q3M_MULTIPART.md](../pipeline/SPRITES_Q3M_MULTIPART.md#référence-acquise)).
- 2026-12-17 · INI rétablie (30 i/s actif, SHA `417CF487…`). DLL de diagnostic MPDIAG v1 `7F3261F6…` installée sur Steam dev à la place de `E93E164D…`. Le rendu ne change pas, seuls des journaux s'ajoutent. Détails et retour arrière : [.work/multipart-diag-20261217-v1/README.md](../.work/multipart-diag-20261217-v1/README.md).
- MPDIAG v1, session de 00:45 · visuel utilisateur : `DEMBAL02` d'apparence vanilla, tuiles visibles sur `PWYVV01` et `DRAGRED`. Journal : la palette de chaque partie est acceptée et capturée, sans couleur différente, mais aucun dessin ne passe par le wrapper `RenderTexture` qui fait la substitution HD (`draws=0`). Échecs : `0x1100` et `0x1000` à chaque passe journalisée, `0x1200` sur 6 passes. DLL MPDIAG v2 `12EF9014…` installée pour identifier le chemin de dessin réellement emprunté.
- MPDIAG v2, session de 01:26 · les passes « 0/N » ne dessinent rien (ni wrapper, ni common) : ce ne sont pas des replis. Les tuiles natives passent donc par un dessin hors scope créature. Visuel utilisateur : tanar'ri par moments vanilla, tuiles passagères sur wyverne et dragon, beaucoup de ralentissements. DLL MPDIAG v3 `1FA3D6A8…` installée (trace de `CVidCell::Render` sur MTAN/MWYV/MDR/MDEM).
- 2026-12-17 · v3 non testée, à la demande de l'utilisateur : passage direct au correctif. DLL MPFIX v1 `51C3BF42…` installée sur Steam dev ; elle substitue la HD aussi aux dessins hors scope des parties. Détails et retour arrière : [.work/multipart-hd-fix-20261217-v1/README.md](../.work/multipart-hd-fix-20261217-v1/README.md). Test visuel à faire.
- MPFIX v1, session de 01:38 · échec. L'utilisateur voit encore beaucoup de vanilla ; le journal ne compte qu'une substitution sur toute la session. DLL r13 `E93E164D…` remise sur Steam dev. Constat et suite : [README](../.work/multipart-hd-fix-20261217-v1/README.md#résultat-session-de-0138-logssession-mpfix-v1-20261217log--échec).
- Contrôle hors jeu des feuilles : `0x1100` bien HD, l'aspect vanilla vient du dessin ([mesure](../.work/multipart-sheet-check-20261217-v1/README.md)). DLL MPFIX v2 `5DAA9073…` installée : scope d'une partie dans `CVidCell::Render` pour les cellules multipart sans scope ([README](../.work/multipart-hd-fix-20261217-v2/README.md)). Session de 01:51 · aucun effet (aucune ligne `MPFIX v2`). DLL r13 `E93E164D…` remise. Piste suivante : surface FX logicielle (`FXRender` `0x29DF60`) et pont d'occlusion à étendre aux N parties, voir le README v2.
- MPFIX v3 `F1DDCD0F…` installé : composition HD des parties sur la surface FX ([README](../.work/multipart-hd-fix-20261217-v3/README.md)). Session de 07:59 · non déclenché. Les « tuiles » sont des liserés aux frontières des tuiles HD.
- MPFIX v4 `1A14EC12…` installé : une seule image HD composée par créature ([README](../.work/multipart-hd-fix-20261217-v4/README.md)). Session de 08:09 · dragons composés, wyvernes et tanar'ri refusés (centres du catalogue décalés de 2 px), liserés restants.
- MPFIX v5 `0AF3BCEA…` installé : composition aux positions écran natives ([README](../.work/multipart-hd-fix-20261217-v5/README.md)). Session de 08:12 · quadrants refusés (bordure), grandes poses de dragon refusées.
- MPFIX v6 `40FFD184…` installé ([README](../.work/multipart-hd-fix-20261217-v6/README.md)). Session de 08:14 · régression : rectangles de sol et morceaux décalés (`081614`), liserés restants. DLL r13 `E93E164D…` remise.
- MPFIX v7 `46BC3CA1…` installé (rendu v6 + vidage des compositions, [README](../.work/multipart-hd-fix-20261217-v7/README.md)). Test du soir à faire : rendu cassé attendu comme v6, vidages à analyser.
- 2026-12-18 · MPFIX v8 trace 9 passes FX indépendantes pour le dragon. v9 conserve les dessins par partie et ajoute la marge HD ; v10 conserve les textures HD si le shader BOX manque. QA utilisateur `PWYVV01/DEMBAL02/DRAGRED` : coutures et colonnes disparues ; 241 dessins HD, 0 natif.
- v11 `E38CC7F3…` · `DRAGRED` validé en jeu par l’utilisateur (alpha interne et raccords). Journal : alpha source127, pose21 2 811 texels corrigés, 120 dessins HD, 0 natif.
- v12 `B0EFA3AF…` · Steam dev, même catalogue `04EF48D57E2AE823`. Masque alpha par pose étendu aux 9 IDs `0x1200..0x1208` ; contrôle hors jeu sur chaque variante, QA en jeu restante reportée par l’utilisateur. Détails : [SPRITE-MULTIPART-001](../pipeline/PROBLEMES_A_RESOUDRE.md#sprite-multipart-001--tuiles-vanilla-sur-les-créatures-découpées).

```lua
C:CreateCreature("PWYVV01") -- 001 0x1000 WYVERN_BIG
C:CreateCreature("DEMBAL02") -- 002 0x1100 TANARRI
C:CreateCreature("DRAGRED") -- 003 0x1200 DRAGON_RED
C:CreateCreature("HDRAGRED") -- 004 0x1201 DRAGON_BLACK
C:CreateCreature("DRAGSILV") -- 005 0x1202 DRAGON_SILVER
C:CreateCreature("FSDRAGON") -- 006 0x1203 DRAGON_GREEN
C:CreateCreature("DRAGBLUE") -- 007 0x1205 DRAGON_BLUE
C:CreateCreature("BAZDRA02") -- 008 0x1206 DRAGON_BROWN
C:CreateCreature("DRAGPURP") -- 009 0x1208 DRAGON_PURPLE
C:CreateCreature("DEMOGOR2") -- 010 0x1300 DEMOGORGON
```

### H02 · 011–020

État · validé en jeu par l’utilisateur après correctifs, Steam dev, 2026-12-16. Catalogue `116A076E6FFADE99`.

Steam r13, 2026-12-16 · retour utilisateur : 7 bons, pixels blancs intermittents sur la banshee, l’ogre mage et le squelette apparu en combat. Banshee `MSIR` et ogre `MOGM` : owner 8. Feuilles de référence · `MOGM` corps 16/624 paires avec nouveaux pixels clairs et arme 0/279, `MSIR` 0/1 059.

Steam dev · C étendu à `monster_layered` (`0x2000`, `0x2100`, `0x2200`, `0x2300`, `0x8000`, `0x8100`, `0x8200`), catalogue `116A076E6FFADE99`. 63 feuilles corrigées sur 65, 2 sans interpolation. Sonde sur l’installation · 15 681 créneaux, 6 087 intermédiaires. QA utilisateur en jeu, 2026-12-16 · correctif confirmé. [Recette](../pipeline/recipes/creature-native-recalage-r13/README.md) · retour arrière `.work/clua-sprites-r13/monster-layered-full-v1/steam-dev-installation.json`.

Guerrier squelette visible à 22:43:18/20 · `0x6403` / `MSKL1`, owner 6, chargé à 22:42:43. `CAMBION1` / `MDKN` correspond à une autre créature du lot. Comparatif hors jeu du squelette · quatre calques `G1`, cycle 50, slots 0 et 1, pixels clairs inédits dans `WPMH2G1` (8 et 3) et silhouette fragmentée. Trois variantes : r13, poses HD selon le créneau natif, calques natifs recalés au milieu du mouvement.

Steam dev · essai C installé pour tout `0x6403`, catalogue `90A5FA23A40479FD`. 974 feuilles examinées, 853 remplacées pour cet ID, 121 sans interpolation. Pose HD native si le recalage perd de la matière. Probe runtime · 147 938 créneaux, 43 188 intermédiaires. Reçu et retour arrière · `.work/clua-sprites-r13/skeleton-6403-full-v1/steam-dev-installation.json`. QA en jeu utilisateur, 2026-12-16 · plus de pixels blancs sur le squelette. Poids feuilles routées · 67 141 751 → 57 607 529 octets. Essai Steam dev · +57 205 455 octets (anciennes feuilles conservées, delta catalogue inclus).

Steam dev · C étendu à `character_old` (`0x6400–0x6406`), catalogue `8DA34A823A602F85`. 831 feuilles du squelette réutilisées, 900 ajoutées, V9/SDF conservé et mutualisé entre les deux Gardes funestes. Sonde · 161 767 créneaux hors jeu, puis six modèles vérifiés sur le catalogue installé. QA visuelle des six modèles en attente. Retour arrière · `.work/clua-sprites-r13/character-old-full-v1/steam-dev-installation.json`.

QA famille, 2026-12-16 · aucun bug de pixels signalé, Garde funeste perçu comme natif. Log Steam dev à 23:22:27.122 · `0x6405 WPMJ8G1`, cycle 16, slot 43, intermédiaire 305 résolu avant l’envoi de texture. Feuille V9 x2 · 221 créneaux interpolés. `MDGU1G1` et `CSHDG1` · aucune matière visible ni annexe d’interpolation. Diagnostic affichage des deux gardes dans H06.

```lua
C:CreateCreature("FIRMON01") -- 011 0x2000 SIRINE
C:CreateCreature("IOGREMAG") -- 012 0x2200 OGRE_MAGE
C:CreateCreature("CAMBION1") -- 013 0x2300 DEATH_KNIGHT
C:CreateCreature("ANKHEG01") -- 014 0x3000 ANKHEG
C:CreateCreature("JAHEI4") -- 015 0x5000 CLERIC_MALE_HUMAN_LOW
C:CreateCreature("OBSHAL07") -- 016 0x5003 CLERIC_MALE_HALFLING_LOW
C:CreateCreature("AMTCLER0") -- 017 0x5010 CLERIC_FEMALE_HUMAN_LOW
C:CreateCreature("CHGOOD03") -- 018 0x5100 FIGHTER_MALE_HUMAN_LOW
C:CreateCreature("CHGOOD02") -- 019 0x5102 FIGHTER_MALE_DWARF_LOW
C:CreateCreature("CHTAZ02") -- 020 0x5110 FIGHTER_FEMALE_HUMAN_LOW
```

### H03 · 021–030

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16. Catalogue `116A076E6FFADE99`.

```lua
C:CreateCreature("CHGOOD05") -- 021 0x5111 FIGHTER_FEMALE_ELF_LOW
C:CreateCreature("SUSUNEER") -- 022 0x5200 MAGE_MALE_HUMAN_LOW
C:CreateCreature("MAGCLE20") -- 023 0x5210 MAGE_FEMALE_HUMAN_LOW
C:CreateCreature("MAGE18Z") -- 024 0x5211 MAGE_FEMALE_ELF_LOW
C:CreateCreature("OBSHAL05") -- 025 0x5303 THIEF_MALE_HALFLING_LOW
C:CreateCreature("OBSHAL06") -- 026 0x5313 THIEF_FEMALE_HALFLING_LOW
C:CreateCreature("AR18PRIE") -- 027 0x6000 CLERIC_MALE_HUMAN
C:CreateCreature("DOPCLE01") -- 028 0x6002 CLERIC_MALE_DWARF
C:CreateCreature("OBSHAL03") -- 029 0x6003 CLERIC_MALE_HALFLING
C:CreateCreature("CEFALD01") -- 030 0x6010 CLERIC_FEMALE_HUMAN
```

### H04 · 031–040

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16.

```lua
C:CreateCreature("DAGHAUN1") -- 031 0x6011 CLERIC_FEMALE_ELF
C:CreateCreature("ALEX") -- 032 0x6100 FIGHTER_MALE_HUMAN
C:CreateCreature("BREG03") -- 033 0x6101 FIGHTER_MALE_ELF
C:CreateCreature("AR18DWAF") -- 034 0x6102 FIGHTER_MALE_DWARF
C:CreateCreature("CHGOOD01") -- 035 0x6103 FIGHTER_MALE_HALFLING
C:CreateCreature("OHBBCLT3") -- 036 0x6105 FIGHTER_MALE_HALFORC
C:CreateCreature("AR18ARCH") -- 037 0x6110 FIGHTER_FEMALE_HUMAN
C:CreateCreature("DEMFIG02") -- 038 0x6111 FIGHTER_FEMALE_ELF
C:CreateCreature("ALHEL") -- 039 0x6200 MAGE_MALE_HUMAN
C:CreateCreature("C6DROW2") -- 040 0x6201 MAGE_MALE_ELF
```

### H05 · 041–050

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16.

```lua
C:CreateCreature("SLMAGE2") -- 041 0x6204 MAGE_MALE_GNOME
C:CreateCreature("COWENF3") -- 042 0x6210 MAGE_FEMALE_HUMAN
C:CreateCreature("ARNWAR09") -- 043 0x6211 MAGE_FEMALE_ELF
C:CreateCreature("DOPMAG01") -- 044 0x6212 MAGE_FEMALE_DWARF
C:CreateCreature("ARKANISG") -- 045 0x6300 THIEF_MALE_HUMAN
C:CreateCreature("OHRSHASS") -- 046 0x6301 THIEF_MALE_ELF
C:CreateCreature("DOPTHI01") -- 047 0x6302 THIEF_MALE_DWARF
C:CreateCreature("TERMER04") -- 048 0x6305 THIEF_MALE_HALFORC
C:CreateCreature("HLKETTA") -- 049 0x6310 THIEF_FEMALE_HUMAN
C:CreateCreature("JAHEI1") -- 050 0x6311 THIEF_FEMALE_ELF
```

### H06 · 051–060

État · validé en jeu par l’utilisateur après correctifs, Steam dev, 2026-12-16. Catalogue `641931804E4AB7D1`. Anomalies initiales · pixels blancs sur `OGRHAL01` (`0x7000`) et `OGRILL01` (`0x7001`), rendu natif sur les deux Gardes funestes (`0x6405/0x6406`).

Steam dev · C étendu à `monster_old` (owner 7, 46 modèles, 192 feuilles corrigées sur 217), catalogue `D3036707418C4073`. Sonde sur l’installation · 34 254 créneaux, 22 871 intermédiaires. Retour arrière · `.work/clua-sprites-r13/monster-old-full-v1/steam-dev-installation.json`.

Gardes funestes · rendu natif expliqué par les feuilles d’équipement V9/SDF. Steam dev en `Box` (`BOX/NEAREST` dans le log) ; `bind_composite_texture` et la voie mono-couche refusent l’envoi SDF hors `CatmullRom`. Session de 23:34 · 20 feuilles chargées pour `0x6405`, 2 pour `0x6406`, aucun remplacement signalé. La trace d’interpolation à 23:41:19.320 confirme la sélection d’une image, avant remplacement de la texture.

Steam dev · compatibilité Box des deux gardes, catalogue `641931804E4AB7D1`. 1 904 routes vers 952 feuilles V7 x2 déjà présentes, identiques aux feuilles V9 privées des plans SDF. INI et autres routes identiques. Sonde complète · 289 060 créneaux, 83 074 intermédiaires ; installation · 7 592 créneaux, 1 168 intermédiaires sur les calques du test. Retour arrière · `.work/clua-sprites-r13/doom-guard-box-v1/steam-dev-installation.json`.

```lua
C:CreateCreature("COWENF1") -- 051 0x6402 MONK
C:CreateCreature("FIRMON02") -- 052 0x6403 SKELETON
C:CreateCreature("CHEVIL10") -- 053 0x6404 SAREVOK
C:CreateCreature("BODFGT01") -- 054 0x6405 DOOM_GUARD · Gardesinistre
C:CreateCreature("SHALT01") -- 055 0x6406 DOOM_GUARD_LARGER · Autel de l’Ombre
C:CreateCreature("AMMGRD03") -- 056 0x6500 MONK_MALE_HUMAN
C:CreateCreature("OHBDMNK2") -- 057 0x6510 MONK_FEMALE_HUMAN
C:CreateCreature("OGRHAL01") -- 058 0x7000 HALF_OGRE
C:CreateCreature("OGRILL01") -- 059 0x7001 OGRILLON
C:CreateCreature("BASLES01") -- 060 0x7100 BASILISK
```

### H07 · 061–070

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("BASGRT01") -- 061 0x7101 BASILISK_GREATER
C:CreateCreature("GLBEAR2") -- 062 0x7200 BEAR_BLACK
C:CreateCreature("TREVIL04") -- 063 0x7201 BEAR_BROWN
C:CreateCreature("BEARCA01") -- 064 0x7202 BEAR_CAVE
C:CreateCreature("ELEAR01") -- 065 0x7300 ELEMENTAL_EARTH
C:CreateCreature("ELEARL01") -- 066 0x7301 ELEMENTAL_EARTH_SMALL
C:CreateCreature("HGMND2") -- 067 0x7302 SHAMBLING_MOUND
C:CreateCreature("ELFIR01") -- 068 0x7310 ELEMENTAL_FIRE
C:CreateCreature("ELEFEL01") -- 069 0x7311 ELEMENTAL_FIRE_SMALL
C:CreateCreature("GOLMAG01") -- 070 0x7312 ELEMENTAL_FIRE_PURPLE
```

### H08 · 071–080

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("GOLBUR01") -- 071 0x7314 BURNING_MAN
C:CreateCreature("ELAIR01") -- 072 0x7320 ELEMENTAL_AIR
C:CreateCreature("ELAIRL01") -- 073 0x7321 ELEMENTAL_AIR_SMALL
C:CreateCreature("DOGWIL01") -- 074 0x7400 DOG_WILD
C:CreateCreature("DOGWAR01") -- 075 0x7401 DOG_WAR
C:CreateCreature("TELDOG") -- 076 0x7402 DOG_MOON
C:CreateCreature("CHEVIL02") -- 077 0x7500 DOPPLEGANGER
C:CreateCreature("DOPGRE01") -- 078 0x7501 DOPPLEGANGER_GREATER
C:CreateCreature("ETTER01") -- 079 0x7600 ETTERCAP
C:CreateCreature("GHOLOR01") -- 080 0x7700 GHOUL
```

### H09 · 081–090

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("GHAST01") -- 081 0x7702 GHAST
C:CreateCreature("FIRWRA01") -- 082 0x7703 SHADOW
C:CreateCreature("GIBBER01") -- 083 0x7800 GIBBERLING
C:CreateCreature("GORJELF2") -- 084 0x7901 SLIME_OLIVE
C:CreateCreature("JELLMU") -- 085 0x7902 SLIME_MUSTARD
C:CreateCreature("JELLOC") -- 086 0x7903 SLIME_OCHRE
C:CreateCreature("JELGRA01") -- 087 0x7904 GRAY_OOZE
C:CreateCreature("OHHSPID1") -- 088 0x7A00 SPIDER_GIANT
C:CreateCreature("SPIDHU01") -- 089 0x7A01 SPIDER_HUGE
C:CreateCreature("SENSPI01") -- 090 0x7A02 SPIDER_PHASE
```

### H10 · 091–100

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("PLYSPID") -- 091 0x7A03 SPIDER_SWORD
C:CreateCreature("SPIDWR01") -- 092 0x7A04 SPIDER_WRAITH
C:CreateCreature("PLYWOLF") -- 093 0x7B00 WOLF
C:CreateCreature("WOLFWO01") -- 094 0x7B01 WOLF_WORG
C:CreateCreature("HELLHO01") -- 095 0x7B02 WOLF_DIRE
C:CreateCreature("OBSICE03") -- 096 0x7B03 WOLF_WINTER
C:CreateCreature("WOLFVA01") -- 097 0x7B04 WOLF_VAMPIRIC
C:CreateCreature("WOLFDR01") -- 098 0x7B05 WOLF_DREAD
C:CreateCreature("OHHSHWL1") -- 099 0x7B06 WOLF_SHADOW
C:CreateCreature("CHWRAITH") -- 100 0x7C00 KOBOLD_XVART
```

### H11 · 101–110

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("TASLOI01") -- 101 0x7C01 KOBOLD_TASLOI
C:CreateCreature("BHGHOUL5") -- 102 0x7D00 ZOMBIE
C:CreateCreature("C6WERE1") -- 103 0x7E00 WEREWOLF
C:CreateCreature("GORWOWE") -- 104 0x7E01 WEREWOLF_GREATER
C:CreateCreature("CHALTROL") -- 105 0x7F00 TROLL
C:CreateCreature("ELEILL01") -- 106 0x7F01 MINDFLAYER
C:CreateCreature("BEHOLD01") -- 107 0x7F02 BEHOLDER
C:CreateCreature("AR18FAM") -- 108 0x7F03 IMP
C:CreateCreature("GOLADA01") -- 109 0x7F04 GOLEM_IRON
C:CreateCreature("GENDJI01") -- 110 0x7F05 DJINNI
```

### H12 · 111–120

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-16. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("OHHDJINN") -- 111 0x7F06 DJINNI_LEGS
C:CreateCreature("CLGOL01") -- 112 0x7F07 GOLEM_CLAY
C:CreateCreature("ELEOTY01") -- 113 0x7F08 OTYUGH
C:CreateCreature("CHEVIL04") -- 114 0x7F09 SAHUAGIN
C:CreateCreature("C6GUEN") -- 115 0x7F0A GREATCAT_PANTHER
C:CreateCreature("CATCHE01") -- 116 0x7F0B GREATCAT_LEOPARD
C:CreateCreature("ELEKUO01") -- 117 0x7F0C KUO-TOA
C:CreateCreature("FIRLCH01") -- 118 0x7F0D LICH
C:CreateCreature("DEMILICH") -- 119 0x7F0E DEMILICH
C:CreateCreature("KPTROL06") -- 120 0x7F0F TROLL_SMALL
```

### H13 · 121–130

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-17. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("RAKMAH01") -- 121 0x7F10 RAKSHASA
C:CreateCreature("KPUMB01") -- 122 0x7F11 UMBER_HULK
C:CreateCreature("BODVAM01") -- 123 0x7F12 VAMPIRE
C:CreateCreature("GORSNAKE") -- 124 0x7F13 SNAKE
C:CreateCreature("GITH01") -- 125 0x7F14 GITHYANKI
C:CreateCreature("BAZGAU01") -- 126 0x7F15 BEHOLDER_SMALL
C:CreateCreature("OHRMOOSE") -- 127 0x7F16 MOOSE
C:CreateCreature("BONEBLD") -- 128 0x7F19 DANCING_SWORD
C:CreateCreature("BODTAN") -- 129 0x7F22 VAMPIRE_FEMALE
C:CreateCreature("SAHKIN01") -- 130 0x7F23 SAHUAGIN_LARGE
```

### H14 · 131–140

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-17. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("PIRSEA01") -- 131 0x7F24 PIRATE
C:CreateCreature("DROW01") -- 132 0x7F27 DROW
C:CreateCreature("GORKUO04") -- 133 0x7F28 KUO-TOA_LARGE
C:CreateCreature("DROW02") -- 134 0x7F29 DROW_FEMALE
C:CreateCreature("AMNLEG01") -- 135 0x7F2C AMNIAN_SOLDIER
C:CreateCreature("DEMPIT01") -- 136 0x7F2E RAVER
C:CreateCreature("OHHSPID2") -- 137 0x7F2F SPIDER_SMALL
C:CreateCreature("CHEVIL08") -- 138 0x7F30 BODHI
C:CreateCreature("CHGOOD09") -- 139 0x7F31 ELLESIME
C:CreateCreature("HELLSLAY") -- 140 0x7F32 SLAYER
```

### H15 · 141–150

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-17. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("GORMISTI") -- 141 0x7F35 MIST_CREATURE
C:CreateCreature("MOOKFT02") -- 142 0x7F36 SHADOW_THIEF
C:CreateCreature("CHEVIL09") -- 143 0x7F37 JON_IRENICUS
C:CreateCreature("EYEBHL01") -- 144 0x7F38 WIZARD_EYE
C:CreateCreature("GORGUA01") -- 145 0x7F3A IRENICUS_ROBED
C:CreateCreature("DEVMON01") -- 146 0x7F3B SOLAR
C:CreateCreature("FANGEL01") -- 147 0x7F3C DEVA_MONADIC
C:CreateCreature("GIAFIR01") -- 148 0x7F3E GIANT_FIRE
C:CreateCreature("OHBGOL03") -- 149 0x7F40 GOLEM_MINI
C:CreateCreature("GENEFN01") -- 150 0x7F41 EFREETI_NOBLE
```

### H16 · 151–160

État · 10/10 validés en jeu par l’utilisateur après correction de l’ogre, Steam dev, 2026-12-17. Catalogue `04EF48D57E2AE823`. Anomalie initiale · pixels blancs sur `OGRE01` (`0x9000`).

Famille `monster_large` · owner 10, seul ID `0x9000`, sept feuilles `MOGR*`. CRE hostiles confirmées sur Steam dev · `OGRE01`, `OHNOGREB`, `PLYOGRE`, `GPFIGHT1` (Boz), `GIANTF01` (Géant du feu).

Steam dev · C appliqué aux sept feuilles `MOGR*`, catalogue `04EF48D57E2AE823`. Sonde sur l’installation · 856 créneaux, 543 intermédiaires. Repli natif · 3 intermédiaires et 1 pose répétée. Retest `OGRE01` validé par l’utilisateur. Retour arrière · `.work/clua-sprites-r13/ogre-9000-full-v1/steam-dev-installation.json`.

```lua
C:CreateCreature("AEGNOLL") -- 151 0x8000 GNOLL
C:CreateCreature("AEMERHOB") -- 152 0x8100 HOBGOBLIN
C:CreateCreature("CHEVIL01") -- 153 0x8200 KOBOLD
C:CreateCreature("OGRE01") -- 154 0x9000 OGRE
C:CreateCreature("PLYWYVRN") -- 155 0xA000 WYVERN
C:CreateCreature("CARCRA01") -- 156 0xA100 CARRION_CRAWLER
C:CreateCreature("CHICKER") -- 157 0xC200 CHICKEN
C:CreateCreature("RAT2") -- 158 0xC300 RAT
C:CreateCreature("VORSQUIR") -- 159 0xC400 SQUIRREL
C:CreateCreature("DECK") -- 160 0xD300 BIRD
```

### H17 · 161–170

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-17. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("PETTIN") -- 161 0xE010 ETTIN
C:CreateCreature("DEMMAU01") -- 162 0xE050 LICH_BLACK
C:CreateCreature("GAROCK") -- 163 0xE070 MINOTAUR
C:CreateCreature("MUMGRE01") -- 164 0xE080 MUMMY
C:CreateCreature("DEMOSUM1") -- 165 0xE090 MARILITH
C:CreateCreature("ROGTRO01") -- 166 0xE0B0 TROLL_BLUE
C:CreateCreature("ABISRED1") -- 167 0xE0E0 CORNUGON
C:CreateCreature("ELEMCRYO") -- 168 0xE0F0 GOLEM_ICE
C:CreateCreature("DEMGLA01") -- 169 0xE0F1 GLABREZU
C:CreateCreature("BANSHE01") -- 170 0xE0F2 WAILING_VIRGIN
```

### H18 · 171–180

État · validé en jeu par l’utilisateur, Steam dev, 2026-12-17. Catalogue `641931804E4AB7D1`.

```lua
C:CreateCreature("FSHORDE3") -- 171 0xE400 GOBLIN_AXE
C:CreateCreature("ELEHOB01") -- 172 0xE410 GOBLIN_BOW
C:CreateCreature("FSHORDE1") -- 173 0xE420 GOBLIN_ELITE_AXE
C:CreateCreature("ICGOB02") -- 174 0xE430 GOBLIN_ELITE_BOW
C:CreateCreature("ICLIZ01") -- 175 0xE500 LIZARD_MAN_ELITE
C:CreateCreature("ICMYC01") -- 176 0xE600 MYCONID_RED
C:CreateCreature("ICMYC02") -- 177 0xE610 MYCONID_BLUE
C:CreateCreature("ORC05") -- 178 0xE700 OROG
C:CreateCreature("AR18FIG") -- 179 0xE710 OROG_ELITE
C:CreateCreature("RORCS01") -- 180 0xE720 OROG_CHIEFTAIN
```

### H19 · 181–190

État · 10/10 validés en jeu par l’utilisateur, Steam dev, 2026-12-17. Catalogue `04EF48D57E2AE823`. `AR18SKEL` (`0xEB10` SKELETON_WARRIOR) apparaît entièrement rouge. Les variantes `0xEB10` sont de teinte normale. Teinte propre à ce CRE, validée par l’utilisateur. Variantes stock `0xEB10` · `CESKEL01`, `GOLBON01` (couleurs CRE toutes à 0), `GRSKEL2`, `HGSKL04`, `RSKEL02`, `SAHSKEL`, `SKELWA`, `SKELWA01`, `SKELWA02` ; les autres portent les couleurs `20,35,35,113,14,20,0`.

```lua
C:CreateCreature("ARMY01") -- 181 0xE800 ORC_MELEE
C:CreateCreature("SEWYAG02") -- 182 0xE810 ORC_RANGE
C:CreateCreature("SARGRD10") -- 183 0xE820 ORC_ELITE_MELEE
C:CreateCreature("FIRARC01") -- 184 0xE830 ORC_ELITE_RANGE
C:CreateCreature("FSHORDE5") -- 185 0xE840 ORC_SHAMAN
C:CreateCreature("HGSAL01") -- 186 0xE900 SALAMANDER_FIRE
C:CreateCreature("ICSALCOL") -- 187 0xE910 SALAMANDER_FROST
C:CreateCreature("ICFUNG02") -- 188 0xEA00 SHRIEKER
C:CreateCreature("GRTOMB01") -- 189 0xEB00 SKELETON_MONSTER
C:CreateCreature("AR18SKEL") -- 190 0xEB10 SKELETON_WARRIOR
```

### H20 · 191–195

État · 5/5 validés en jeu par l’utilisateur, Steam dev, 2026-12-17. Catalogue `04EF48D57E2AE823`.

```lua
C:CreateCreature("DBONEF01") -- 191 0xEB20 SKELETON_FIEND
C:CreateCreature("ICYUAN01") -- 192 0xED00 YUAN-TI
C:CreateCreature("ICYUAN02") -- 193 0xED10 YUAN-TI_ELITE
C:CreateCreature("ICYUAN03") -- 194 0xED20 YUAN-TI_PRIEST
C:CreateCreature("ELEMHYDR") -- 195 0xEF10 WATER_WEIRD
```

## Série V · invocations à vérifier

78 codes stock, à tester après la série H. Pour ces IDs, aucun CRE hostile vivant, sans état initial et avec une IA n’a été retenu. Vérifier le comportement avant de les inclure dans la chaîne de combat.

### V01 · 001–010

```lua
C:CreateCreature("ENDVOLO") -- 001 0x2100 VOLO
C:CreateCreature("COPCUST3") -- 002 0x4000 STATIC_NOBLE_MAN_CHAIR
C:CreateCreature("ELEPUZ03") -- 003 0x4010 STATIC_NOBLE_WOMAN_CHAIR
C:CreateCreature("PIRPIR01") -- 004 0x4100 STATIC_PEASANT_MAN_CHAIR
C:CreateCreature("CRODRU01") -- 005 0x4101 STATIC_PEASANT_MAN_STOOL
C:CreateCreature("GORALT1") -- 006 0x4200 STATIC_HUMANCLERIC_MAN_CHAIR
C:CreateCreature("CENTEO01") -- 007 0x4300 STATIC_SPIDER_WOMAN
C:CreateCreature("OHBBRANS") -- 008 0x4400 SLEEPING_MAN_HUMAN
C:CreateCreature("PPGIRL") -- 009 0x4410 SLEEPING_WOMAN_HUMAN
C:CreateCreature("KALAH2") -- 010 0x4600 SLEEPING_DWARF
```

### V02 · 011–020

```lua
C:CreateCreature("ARNMAN07") -- 011 0x4700 SLEEPING_MAN_ELF
C:CreateCreature("UHRANG01") -- 012 0x4710 SLEEPING_WOMAN_ELF
C:CreateCreature("WALLA") -- 013 0x5002 CLERIC_MALE_DWARF_LOW
C:CreateCreature("VARA") -- 014 0x5013 CLERIC_FEMALE_HALFLING_LOW
C:CreateCreature("CHALPC11") -- 015 0x5101 FIGHTER_MALE_ELF_LOW
C:CreateCreature("DANNO") -- 016 0x5103 FIGHTER_MALE_HALFLING_LOW
C:CreateCreature("CHALPC06") -- 017 0x5112 FIGHTER_FEMALE_DWARF_LOW
C:CreateCreature("BFTOWN3") -- 018 0x5113 FIGHTER_FEMALE_HALFLING_LOW
C:CreateCreature("DUEMAG01") -- 019 0x5202 MAGE_MALE_DWARF_LOW
C:CreateCreature("SHTH03") -- 020 0x5300 THIEF_MALE_HUMAN_LOW
```

### V03 · 021–030

```lua
C:CreateCreature("RNGWLF01") -- 021 0x5310 THIEF_FEMALE_HUMAN_LOW
C:CreateCreature("CEDRUID2") -- 022 0x6001 CLERIC_MALE_ELF
C:CreateCreature("CYRANDO") -- 023 0x6004 CLERIC_MALE_GNOME
C:CreateCreature("OHBLARIS") -- 024 0x6005 CLERIC_MALE_HALFORC
C:CreateCreature("BDPRST01") -- 025 0x6012 CLERIC_FEMALE_DWARF
C:CreateCreature("D1MOTHHA") -- 026 0x6013 CLERIC_FEMALE_HALFLING
C:CreateCreature("LISSA") -- 027 0x6014 CLERIC_FEMALE_GNOME
C:CreateCreature("UHMER02") -- 028 0x6104 FIGHTER_MALE_GNOME
C:CreateCreature("OHRDWS03") -- 029 0x6112 FIGHTER_FEMALE_DWARF
C:CreateCreature("ESCORT2") -- 030 0x6113 FIGHTER_FEMALE_HALFLING
```

### V04 · 031–040

```lua
C:CreateCreature("MAJAN") -- 031 0x6114 FIGHTER_FEMALE_GNOME
C:CreateCreature("BUNKIN") -- 032 0x6115 FIGHTER_FEMALE_HALFORC
C:CreateCreature("DADUER4") -- 033 0x6202 MAGE_MALE_DWARF
C:CreateCreature("JAGA4") -- 034 0x6303 THIEF_MALE_HALFLING
C:CreateCreature("BEELOO") -- 035 0x6304 THIEF_MALE_GNOME
C:CreateCreature("VVSHAD9") -- 036 0x6312 THIEF_FEMALE_DWARF
C:CreateCreature("MAEGUY02") -- 037 0x6313 THIEF_FEMALE_HALFLING
C:CreateCreature("KYLIE") -- 038 0x6314 THIEF_FEMALE_GNOME
C:CreateCreature("SLSHOP02") -- 039 0x6315 THIEF_FEMALE_HALFORC
C:CreateCreature("C6DRIZZ") -- 040 0x6400 DRIZZT
```

### V05 · 041–050

```lua
C:CreateCreature("AMELM01") -- 041 0x6401 ELMINSTER
C:CreateCreature("BEARPO01") -- 042 0x7203 BEAR_POLAR
C:CreateCreature("FAMRAB") -- 043 0x7F17 RABBIT
C:CreateCreature("DEER01") -- 044 0x7F18 DEER
C:CreateCreature("FAMFER") -- 045 0x7F20 GROUNDHOG
C:CreateCreature("PHEAS01") -- 046 0x7F21 PHEASANT
C:CreateCreature("BARSAIL1") -- 047 0x7F2A SAILOR_MAN
C:CreateCreature("FAMFAI25") -- 048 0x7F2D WYVERN_FAMILIAR
C:CreateCreature("BATFORM1") -- 049 0x7F39 BLOB_MIST_CREATURE
C:CreateCreature("FINMEL01") -- 050 0x7F3D MELISSAN
```

### V06 · 051–060

```lua
C:CreateCreature("OHBDENNA") -- 051 0x7F42 RED_WIZARD
C:CreateCreature("AMCOW") -- 052 0xB000 COW
C:CreateCreature("HORSE") -- 053 0xB100 HORSE
C:CreateCreature("ARNMAN01") -- 054 0xB200 STATIC_BEGGAR_MAN
C:CreateCreature("FIGPIT") -- 055 0xB400 STATIC_FAT_MAN
C:CreateCreature("SHOP2") -- 056 0xB410 STATIC_FAT_WOMAN
C:CreateCreature("TOUR1") -- 057 0xB500 STATIC_PEASANT_MAN
C:CreateCreature("TOUR2") -- 058 0xB510 STATIC_PEASANT_WOMAN
C:CreateCreature("ANNO1") -- 059 0xB600 STATIC_NOBLE_MAN
C:CreateCreature("BATIN01") -- 060 0xC000 BAT_INSIDE
```

### V07 · 061–070

```lua
C:CreateCreature("CAT") -- 061 0xC100 CAT
C:CreateCreature("BATOUT01") -- 062 0xC500 BAT_OUTSIDE
C:CreateCreature("PIRBOB01") -- 063 0xC600 BEGGAR_MAN
C:CreateCreature("SARPROVF") -- 064 0xC610 HARLOT_WOMAN
C:CreateCreature("DASLAVE3") -- 065 0xC700 BOY
C:CreateCreature("DASLAVE4") -- 066 0xC710 GIRL
C:CreateCreature("BERNARD") -- 067 0xC800 FAT_MAN
C:CreateCreature("RERAK06") -- 068 0xC810 FAT_WOMAN
C:CreateCreature("PIRFSH01") -- 069 0xC900 PEASANT_MAN
C:CreateCreature("DASLAVE5") -- 070 0xC910 PEASANT_WOMAN
```

### V08 · 071–078

```lua
C:CreateCreature("DASLAVE6") -- 071 0xCA00 NOBLE_MAN
C:CreateCreature("RERAK05") -- 072 0xCA10 NOBLE_WOMAN
C:CreateCreature("PRIS02") -- 073 0xCB00 SLAVE
C:CreateCreature("EAGLE") -- 074 0xD000 EAGLE
C:CreateCreature("OHNJEROM") -- 075 0xD100 SEAGULL
C:CreateCreature("VULTURE") -- 076 0xD200 VULTURE
C:CreateCreature("BIRD_IN") -- 077 0xD400 BIRD_INSIDE
C:CreateCreature("BDSHA06C") -- 078 0xE265 BOAR_ARCTIC
```

## IDs sans CRE stock

58 IDs à traiter à part avec un CRE de test ou le déclencheur natif quand il existe.

- **A01** · `0x1003` WYVERN_WHITE_BIG · `0x1004` WYRMLING_ALBINO · `0x1102` FIEND_BLUE · `0x1103` FIEND_GREEN · `0x1104` FIEND_RED · `0x1204` DRAGON_AQUA · `0x1207` DRAGON_MULTICOLOR · `0x4002` STATIC_NOBLE_MAN_MATTE · `0x4012` STATIC_NOBLE_WOMAN_MATTE · `0x4102` STATIC_PEASANT_MAN_MATTE
- **A02** · `0x4110` STATIC_PEASANT_WOMAN_CHAIR · `0x4112` STATIC_PEASANT_WOMAN_MATTE · `0x4500` SLEEPING_FAT_MAN_HUMAN · `0x4800` SLEEPING_MAN_HALFLING · `0x5001` CLERIC_MALE_ELF_LOW · `0x5011` CLERIC_FEMALE_ELF_LOW · `0x5012` CLERIC_FEMALE_DWARF_LOW · `0x5201` MAGE_MALE_ELF_LOW · `0x5212` MAGE_FEMALE_DWARF_LOW · `0x5301` THIEF_MALE_ELF_LOW
- **A03** · `0x5302` THIEF_MALE_DWARF_LOW · `0x5311` THIEF_FEMALE_ELF_LOW · `0x5312` THIEF_FEMALE_DWARF_LOW · `0x6015` CLERIC_FEMALE_HALFORC · `0x6205` MAGE_MALE_HALFORC · `0x6214` MAGE_FEMALE_GNOME · `0x6215` MAGE_FEMALE_HALFORC · `0x7313` ELEMENTAL_FIRE_SMALL_PURPLE · `0x7601` MAUREZHI · `0x7602` MYRLOCHAR
- **A04** · `0x7603` DOG_GRAY · `0x7604` SPIDER_WATER · `0x7701` REVENANT · `0x7801` GIBBERLING_BROOD · `0x7802` BLACK_PUDDING · `0x7900` SLIME_GREEN · `0x7F3F` GIANT_YAGA-SHURA · `0x7F43` YOCHLOL · `0x7F45` LAGOON_CREATURE · `0x7F46` DEATH_TYRANT
- **A05** · `0x7F50` NISHRUU · `0x7F51` HAKEASHAR · `0x7F52` SAILOR_GREEN · `0x7F53` SAILOR_RED · `0x7F54` SAILOR_DARK · `0x7F55` CRUSADER_SOLDIER · `0x7F60` SNAKE_WATER · `0xA200` WYVERN_WHITE · `0xB210` STATIC_HARLOT_WOMAN · `0xB300` STATIC_BOY
- **A06** · `0xB310` STATIC_GIRL · `0xB610` STATIC_NOBLE_WOMAN · `0xB700` STATIC_SLAVE · `0xCC04` RAT_OUTSIDE · `0xE020` DONOT_USE · `0xE27F` BOAR_WILD · `0xE28A` TROLL_SPECTRAL · `0xE292` ETTIN_GHOST

[Candidat 30 i/s et contrat du catalogue](../releases/BG2-HD-Upscale/manifests/creature-sprites-30fps-release-candidate.json)
- 2026-12-18 : test MPFIX v7. Les 12 compositions vidées sont parfaites (PNG dans `.work/multipart-hd-fix-20261217-v7/dump-png/`). Le défaut vient du dessin : le dragon apparaît en 3 bandes par colonne avec des copies du sol (pistes : surface FX, suppression trop tôt de la texture transitoire, taille > 512). Prompt de reprise : `.work/multipart-hd-fix-20261217-v7/PROMPT_GPT.md`.
