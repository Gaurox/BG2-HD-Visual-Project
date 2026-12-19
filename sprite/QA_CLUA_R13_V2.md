# QA sprites BG2 HD — V2 · Steam dev

- Ouverture 2026-12-18 ; historique [QA V1](QA_CLUA_R13.md). Périmètre exhaustif vérifié contre le catalogue actif : 331 IDs distincts, 273 CRE stock + 58 IDs sans CRE stock associé.
- DLL MPFIX v13 `5E7018D25C83EC7FDF7A042615D5037EE84E3E89973F78C68FED44764960B3FF`.
- Catalogue `F1C2B1557241563DA0C7487D0494545629794D57F7089F1C7654356457A66FF1`, 63 869 routes ; INI `417CF4877F8E4436A934F0304E0289ED10051C733A0150EBA3912D2D953A5F96` ; HD ×2 BOX/NEAREST, interpolation 30 i/s.
- [Correctif boucliers WQH → WQS](../docs/measurements/character-shield-routes-20261218-v1/README.md) ; [correctif global alpha v13](../docs/measurements/sprite-interior-shadow-audit-20261218-v1/installation-v13.md).
- Critères : rendu HD et intermédiaires lorsque applicables, stabilité en mouvement/combat, raccords multiparties, transparence/ombres, scintillement/pixels aberrants, équipement et palettes. Confirmer visuel utilisateur + logs ; noter les exceptions par ID. Pour les statiques, animation/interpolation uniquement si présentes.
- Installation 2026-12-18 · DLL v14 `94AF64884936D4A97FB676EE7D9DD9D83B0300A2D07515A4F9F39C8C1C275958`, mêmes catalogue/INI. Correctifs ciblés 7C00 CHWRAITH et 7314 MFIE, QA à reprendre sur ces deux CRE. [Preuve et retour v13](../docs/measurements/mpfix-v14-child-mfie-20261218/README.md). Validations précédentes acquises sous v13.
- Installation 2026-12-18 · DLL v15 `15FC2449642645CE29A80D008319033BEAFD96699D04E974632F6CB6CD428E44`, catalogue `2090C2C76D5EC16F82536FBE477D0A5A925D14CFE9030829F08254544AB7C917`. Efreeti G2 corrigé, logs objets au sol ajoutés ; [audit banques et restauration v14](../docs/measurements/efreeti-ground-v15-20261218/README.md). QA 7F41 et logs sol en attente.
- Catalogue suivant installé 2026-12-18 : `CD0FE6BED956AE8483F7F9A79BDD7FD58E49C6306068A975F68898ADAA32A37A`, DLL v15. Six IDs G2 corrigés : 7F43/52/53/54/55/60, QA série A ouverte. [Vérifications et retour catalogue](../docs/measurements/six-g2-palettes-20261218-v1/README.md).
- Installation 2026-12-18 · DLL v16 `866BF19994A4D2910340EE8ADBED1B07E26D2267A003AA875D38496FFAD78C67` ; clipping objets au sol corrigé pour les 67 assets. [Preuve et retour v15](../docs/measurements/ground-clip-v16-20261218/README.md). Catalogue identique ; retest de l’armure de cuir en attente.
- Installation 2026-12-18 · catalogue `4580D0013A34C4E931D627BEB3A9744B8664BA9C9BC01A244F272326CF017388`, DLL v16 conservée ; 31 IDs statiques/ambiants + 69 IDs à garde ciblée, 382 feuilles, 387 routes. [Audit, sonde, retour arrière](../docs/measurements/sprite-light-recalage-20261218-v1/README.md).
- Installation 2026-12-19 · DLL v17 `48C0A9E0C00FD7868A76B2B2A4188EC08FB348CFE60EE45932105F9D91A2075E` (registre eau v16 rétabli après premier retest) ; SPBLOOD et SPCHUNKS : remplacement HD des particules de mort, transfert palette et préchargement. Catalogues/INI conservés, QA effet seule ouverte. [Diagnostic, tests, retour v16](../docs/measurements/death-particles-path-20261219-v1/README.md).
- Installation 2026-12-19 · catalogue `C2A3F9440FBC3BCF44254DED1226BE084E41B92E1EE4FCD97FF3A967364783D1`, DLL v17 ; 7F40 : garde exhaustive 13 BAM, 4 intermédiaires recalés dans MGLMG13/21, 0 candidat résiduel sur 1 694 créneaux, 5 940 poses natives conservées. Reçu, audit et sauvegarde `.work/clua-sprites-r13/mini-golem-7f40-20261219-v1/` ; QA visuelle 7F40 en attente.
- Installation 2026-12-19 · DLL v18 `E1745662D125798A535346DFE53E587893350252C7532041C2CD846AE3250F9E` ; 4000/4010/4100/4101/4110/4200 : ombre semi-transparente native conservée, exclusion ciblée de la promotion alpha intérieure. Catalogue C2A3F944… et registre eau v17 identiques. Retour DLL `backups/bg2ee-installations/2026-12-19_mpfix-v17-before-seated-shadow/InfinityEngine-Enhancer.dll` (SHA v17 ci-dessus), build `.work/multipart-hd-fix-20261219-v18/`. Retest 6 IDs ouvert.
- Installation 2026-12-19 · DLL v19 `704C7C51EE549FA61540879551C2CB84E6391EEF010E3D8AF60261BDF90116F3` ; seuls 1200–1208 : masque assemblé, composantes d’ombre ≥300 texels avec ≥16 voisinages pleins de 7×7 conservées alpha127. 567 groupes / 61 609 poses, reproduction NumPy et sonde C++ concordantes ; 829 poses, 1 169 composantes, 828 158 texels préservés ; 1 475 540 texels promus maintenus. Pose v11 MDR13/01 frame21 : 2 811 promotions intactes. Catalogue C2A3F944… et registre eau identiques à v18. Audit/build `.work/multipart-hd-fix-20261219-v19/` ; retour `backups/bg2ee-installations/2026-12-19_mpfix-v18-before-dragon-shadow/InfinityEngine-Enhancer.dll`. QA 9 dragons ouverte.
- 331/331 IDs validés visuellement et dans les logs sur le catalogue actif et DLL v19 ; QA V2 terminée.
- Release candidate r14 : catalogue final figé, DLL v19 projetée, ZIP local Phase 6B réussie ; [reçu](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r14-area-animations-x2-splash.json). Qualification Steam du paquet encore ouverte.
- Clôture QA V2 : H/V/A validées, aucun retest sprite restant. Objets sol : repli GLEAT01 corrigé, validation logs v16 acquise. [Référence fonctionnelle figée v19/r14](../docs/measurements/sprite-final-v19-20261219-v1/README.md).

## Avancement

| Série | Validés | À contrôler | Total |
|---|---:|---:|---:|
| H | 195 | 0 | 195 |
| V | 78 | 0 | 78 |
| A | 58 | 0 | 58 |
| **Total** | **331** | **0** | **331** |

## Suivi des lots

| Lot | IDs | Statut | Observations |
|---|---:|---|---|
| H01 | 10 | Validé | 1000/1100/1300 acceptés ; 7 dragons v19 retestés, ombres/raccords/HD ×2/inter acceptés, zéro repli |
| H02 | 10 | Validé | 10/10 HD ×2, 30 i/s ; retest 3000 validé, zéro repli |
| H03 | 10 | Validé | 10/10 HD ×2, 30 i/s, aucun warning |
| H04 | 10 | Validé | 10/10 HD ×2, 30 i/s, aucun warning ; 6103 composite corps/arme/bouclier confirmé |
| H05 | 10 | Validé | 10/10 HD ×2, 9/10 intermédiaires logués ; 6305 HD, intermédiaire non observé dans cette session |
| H06 | 10 | Validé | 10/10 HD ×2, 9/10 intermédiaires logués ; 6406 feuilles utilisées sans intermédiaires |
| H07 | 10 | Validé | 10/10 HD ×2 et inter ; retest 7302 validé, zéro repli |
| H08 | 10 | Validé | HD 10/10 ; 7314 BURNING_MAN retest v14, deux banques acceptées et queue complétée, zéro repli logué |
| H09 | 10 | Validé | HD 10/10 et 10/10 intermédiaires logués ; aucun avertissement sprite |
| H10 | 10 | Validé | HD 10/10 ; 7A03 intermédiaire non journalisé ; CHWRAITH v14 HD, cadence native validée, zéro intermédiaire attendu |
| H11 | 10 | Validé | 10/10 HD ×2 et inter ; retest 7F00–7F05 validé, zéro repli |
| H12 | 10 | Validé | Retest visuel accepté ; 10/10 HD ×2, 9/10 intermédiaires logués (7F0A sans trace inter), aucun repli |
| H13 | 10 | Validé | Retest des 9 IDs recalés accepté ; 9/9 HD ×2 et intermédiaires logués, aucun repli |
| H14 | 10 | Validé | Retest visuel accepté ; 10/10 HD ×2 et intermédiaires logués, aucun repli ; diagnostic objets sol traité séparément en v16 |
| H15 | 10 | Validé | 7F35/36/3B retests acceptés ; 7F40 corrigé et retest visuel accepté, MGLMG13/21 nouvelles feuilles chargées HD ×2, inter confirmé, aucun repli |
| H16 | 10 | Validé | 6/6 retests HD ×2 et intermédiaires, visuel accepté ; BIRD D300 confirmé |
| H17 | 10 | Validé | 2/2 retests HD ×2 et intermédiaires, visuel accepté |
| H18 | 10 | Validé | 3/3 retests HD ×2 et intermédiaires, visuel accepté, aucun repli ; objets sol corrigés séparément |
| H19 | 10 | Validé | 2/2 retests HD ×2 et intermédiaires, visuel accepté, aucun repli |
| H20 | 5 | Validé | 2/2 retests HD ×2 et intermédiaires, visuel accepté, aucun repli ; EB20 validé précédemment |
| V01 | 10 | Validé | 10/10 HD ×2 et inter ; SARVOLO 2100 validé ; QSTA4200 : animation 4200 tronquée à la taille nativement (SHMCM, assis), screenshot conforme ; confirmation visuelle utilisateur acquise ; retests v18 4000/4010/4100/4101/4200 acceptés ; 5/5 HD ×2 et inter, aucune promotion alpha ni repli ; 5 autres IDs retestés sous v18, conformes |
| V02 | 10 | Validé | 10/10 HD ×2 et intermédiaires, aucun repli |
| V03 | 10 | Validé | 10/10 HD ×2 et intermédiaires, aucun repli |
| V04 | 10 | Validé | 10/10 HD ×2 et intermédiaires, aucun repli |
| V05 | 10 | Validé | 3/3 retests 7F18/7F2A/7F3D HD ×2 et intermédiaires, visuel accepté, aucun repli |
| V06 | 10 | Validé | 10/10 HD ×2, 9/10 inter ; C000 annexe vérifiée, pas journalisée dans la session |
| V07 | 10 | Validé | 10/10 HD ×2, 9/10 inter ; C500 annexe commune C000 vérifiée ; courtisane corrigée |
| V08 | 8 | Validé | 8/8 HD ×2 et inter ; CA00 Esclave corrigé, aucun repli |
| A01 | 10 | Validé | 10/10 HD ×2 et inter ; 1204/1207 palettes natives conformes et ombres v19 acceptées, zéro repli |
| A02 | 10 | Validé | 10/10 HD ×2 et inter ; retest 4110 v18 accepté, HD et inter confirmés |
| A03 | 10 | Validé | 10/10 HD ×2 et intermédiaires, aucun repli |
| A04 | 10 | Validé | 10/10 HD ×2 et inter ; 7F43 G2 HD |
| A05 | 10 | Validé | 10/10 HD ×2 et inter ; G2 HD sur les cinq IDs corrigés ; retest pixels acquis |
| A06 | 8 | Validé | 8/8 HD ×2, 7/8 inter journalisés ; CC04 annexes 55 créneaux vérifiées |

## Invocations H et V

H : CRE hostiles avec IA. V : CRE stock dont le comportement doit être observé. Codes V1 réutilisés ; témoins alternatifs explicitement signalés. Pour H01, invoquer une créature à la fois afin d’isoler les défauts.

### H01 · 001–010

- [x] `PWYVV01` · `0x1000` WYVERN_BIG
- [x] `DEMBAL02` · `0x1100` TANARRI
- [x] `DRAGRED` · `0x1200` DRAGON_RED
- [x] `HDRAGRED` · `0x1201` DRAGON_BLACK
- [x] `DRAGSILV` · `0x1202` DRAGON_SILVER
- [x] `FSDRAGON` · `0x1203` DRAGON_GREEN
- [x] `DRAGBLUE` · `0x1205` DRAGON_BLUE
- [x] `BAZDRA02` · `0x1206` DRAGON_BROWN
- [x] `DRAGPURP` · `0x1208` DRAGON_PURPLE
- [x] `DEMOGOR2` · `0x1300` DEMOGORGON

```lua
C:CreateCreature("PWYVV01")
C:CreateCreature("DEMBAL02")
C:CreateCreature("DRAGRED")
C:CreateCreature("HDRAGRED")
C:CreateCreature("DRAGSILV")
C:CreateCreature("FSDRAGON")
C:CreateCreature("DRAGBLUE")
C:CreateCreature("BAZDRA02")
C:CreateCreature("DRAGPURP")
C:CreateCreature("DEMOGOR2")
```

### H02 · 011–020

```lua
for _,r in ipairs({"FIRMON01","IOGREMAG","CAMBION1","ANKHEG01","JAHEI4","OBSHAL07","AMTCLER0","CHGOOD03","CHGOOD02","CHTAZ02"}) do C:CreateCreature(r) end
```

`FIRMON01` `0x2000` · `IOGREMAG` `0x2200` · `CAMBION1` `0x2300` · `ANKHEG01` `0x3000` · `JAHEI4` `0x5000` · `OBSHAL07` `0x5003` · `AMTCLER0` `0x5010` · `CHGOOD03` `0x5100` · `CHGOOD02` `0x5102` · `CHTAZ02` `0x5110`

### H03 · 021–030

```lua
for _,r in ipairs({"CHGOOD05","SUSUNEER","MAGCLE20","MAGE18Z","OBSHAL05","OBSHAL06","AR18PRIE","DOPCLE01","OBSHAL03","CEFALD01"}) do C:CreateCreature(r) end
```

`CHGOOD05` `0x5111` · `SUSUNEER` `0x5200` · `MAGCLE20` `0x5210` · `MAGE18Z` `0x5211` · `OBSHAL05` `0x5303` · `OBSHAL06` `0x5313` · `AR18PRIE` `0x6000` · `DOPCLE01` `0x6002` · `OBSHAL03` `0x6003` · `CEFALD01` `0x6010`

### H04 · 031–040

```lua
for _,r in ipairs({"DAGHAUN1","ALEX","BREG03","AR18DWAF","CHGOOD01","OHBBCLT3","AR18ARCH","DEMFIG02","ALHEL","C6DROW2"}) do C:CreateCreature(r) end
```

`DAGHAUN1` `0x6011` · `ALEX` `0x6100` · `BREG03` `0x6101` · `AR18DWAF` `0x6102` · `CHGOOD01` `0x6103` · `OHBBCLT3` `0x6105` · `AR18ARCH` `0x6110` · `DEMFIG02` `0x6111` · `ALHEL` `0x6200` · `C6DROW2` `0x6201`

### H05 · 041–050

```lua
for _,r in ipairs({"SLMAGE2","COWENF3","ARNWAR09","DOPMAG01","ARKANISG","OHRSHASS","DOPTHI01","TERMER04","HLKETTA","JAHEI1"}) do C:CreateCreature(r) end
```

`SLMAGE2` `0x6204` · `COWENF3` `0x6210` · `ARNWAR09` `0x6211` · `DOPMAG01` `0x6212` · `ARKANISG` `0x6300` · `OHRSHASS` `0x6301` · `DOPTHI01` `0x6302` · `TERMER04` `0x6305` · `HLKETTA` `0x6310` · `JAHEI1` `0x6311`

### H06 · 051–060

```lua
for _,r in ipairs({"COWENF1","FIRMON02","CHEVIL10","BODFGT01","SHALT01","AMMGRD03","OHBDMNK2","OGRHAL01","OGRILL01","BASLES01"}) do C:CreateCreature(r) end
```

`COWENF1` `0x6402` · `FIRMON02` `0x6403` · `CHEVIL10` `0x6404` · `BODFGT01` `0x6405` · `SHALT01` `0x6406` · `AMMGRD03` `0x6500` · `OHBDMNK2` `0x6510` · `OGRHAL01` `0x7000` · `OGRILL01` `0x7001` · `BASLES01` `0x7100`

### H07 · 061–070

```lua
for _,r in ipairs({"BASGRT01","GLBEAR2","TREVIL04","BEARCA01","ELEAR01","ELEARL01","HGMND2","ELFIR01","ELEFEL01","GOLMAG01"}) do C:CreateCreature(r) end
```

`BASGRT01` `0x7101` · `GLBEAR2` `0x7200` · `TREVIL04` `0x7201` · `BEARCA01` `0x7202` · `ELEAR01` `0x7300` · `ELEARL01` `0x7301` · `HGMND2` `0x7302` · `ELFIR01` `0x7310` · `ELEFEL01` `0x7311` · `GOLMAG01` `0x7312`

### H08 · 071–080

```lua
for _,r in ipairs({"GOLBUR01","ELAIR01","ELAIRL01","DOGWIL01","DOGWAR01","TELDOG","CHEVIL02","DOPGRE01","ETTER01","GHOLOR01"}) do C:CreateCreature(r) end
```

`GOLBUR01` `0x7314` · `ELAIR01` `0x7320` · `ELAIRL01` `0x7321` · `DOGWIL01` `0x7400` · `DOGWAR01` `0x7401` · `TELDOG` `0x7402` · `CHEVIL02` `0x7500` · `DOPGRE01` `0x7501` · `ETTER01` `0x7600` · `GHOLOR01` `0x7700`

### H09 · 081–090

```lua
for _,r in ipairs({"GHAST01","FIRWRA01","GIBBER01","GORJELF2","JELLMU","JELLOC","JELGRA01","OHHSPID1","SPIDHU01","SENSPI01"}) do C:CreateCreature(r) end
```

`GHAST01` `0x7702` · `FIRWRA01` `0x7703` · `GIBBER01` `0x7800` · `GORJELF2` `0x7901` · `JELLMU` `0x7902` · `JELLOC` `0x7903` · `JELGRA01` `0x7904` · `OHHSPID1` `0x7A00` · `SPIDHU01` `0x7A01` · `SENSPI01` `0x7A02`

### H10 · 091–100

```lua
for _,r in ipairs({"PLYSPID","SPIDWR01","PLYWOLF","WOLFWO01","HELLHO01","OBSICE03","WOLFVA01","WOLFDR01","OHHSHWL1","CHWRAITH"}) do C:CreateCreature(r) end
```

`PLYSPID` `0x7A03` · `SPIDWR01` `0x7A04` · `PLYWOLF` `0x7B00` · `WOLFWO01` `0x7B01` · `HELLHO01` `0x7B02` · `OBSICE03` `0x7B03` · `WOLFVA01` `0x7B04` · `WOLFDR01` `0x7B05` · `OHHSHWL1` `0x7B06` · `CHWRAITH` `0x7C00`

### H11 · 101–110

```lua
for _,r in ipairs({"TASLOI01","BHGHOUL5","C6WERE1","GORWOWE","CHALTROL","ELEILL01","BEHOLD01","AR18FAM","GOLADA01","GENDJI01"}) do C:CreateCreature(r) end
```

`TASLOI01` `0x7C01` · `BHGHOUL5` `0x7D00` · `C6WERE1` `0x7E00` · `GORWOWE` `0x7E01` · `CHALTROL` `0x7F00` · `ELEILL01` `0x7F01` · `BEHOLD01` `0x7F02` · `AR18FAM` `0x7F03` · `GOLADA01` `0x7F04` · `GENDJI01` `0x7F05`

### H12 · 111–120

```lua
for _,r in ipairs({"OHHDJINN","CLGOL01","ELEOTY01","CHEVIL04","C6GUEN","CATCHE01","ELEKUO01","FIRLCH01","DEMILICH","KPTROL06"}) do C:CreateCreature(r) end
```

`OHHDJINN` `0x7F06` · `CLGOL01` `0x7F07` · `ELEOTY01` `0x7F08` · `CHEVIL04` `0x7F09` · `C6GUEN` `0x7F0A` · `CATCHE01` `0x7F0B` · `ELEKUO01` `0x7F0C` · `FIRLCH01` `0x7F0D` · `DEMILICH` `0x7F0E` · `KPTROL06` `0x7F0F`

### H13 · 121–130

```lua
for _,r in ipairs({"RAKMAH01","KPUMB01","BODVAM01","GORSNAKE","GITH01","BAZGAU01","OHRMOOSE","BONEBLD","BODTAN","SAHKIN01"}) do C:CreateCreature(r) end
```

`RAKMAH01` `0x7F10` · `KPUMB01` `0x7F11` · `BODVAM01` `0x7F12` · `GORSNAKE` `0x7F13` · `GITH01` `0x7F14` · `BAZGAU01` `0x7F15` · `OHRMOOSE` `0x7F16` · `BONEBLD` `0x7F19` · `BODTAN` `0x7F22` · `SAHKIN01` `0x7F23`

### H14 · 131–140

```lua
for _,r in ipairs({"PIRSEA01","DROW01","GORKUO04","DROW02","AMNLEG01","DEMPIT01","OHHSPID2","CHEVIL08","CHGOOD09","HELLSLAY"}) do C:CreateCreature(r) end
```

`PIRSEA01` `0x7F24` · `DROW01` `0x7F27` · `GORKUO04` `0x7F28` · `DROW02` `0x7F29` · `AMNLEG01` `0x7F2C` · `DEMPIT01` `0x7F2E` · `OHHSPID2` `0x7F2F` · `CHEVIL08` `0x7F30` · `CHGOOD09` `0x7F31` · `HELLSLAY` `0x7F32`

### H15 · 141–150

```lua
for _,r in ipairs({"GORMISTI","MOOKFT02","CHEVIL09","EYEBHL01","GORGUA01","DEVMON01","FANGEL01","GIAFIR01","OHBGOL03","GENEFN01"}) do C:CreateCreature(r) end
```

`GORMISTI` `0x7F35` · `MOOKFT02` `0x7F36` · `CHEVIL09` `0x7F37` · `EYEBHL01` `0x7F38` · `GORGUA01` `0x7F3A` · `DEVMON01` `0x7F3B` · `FANGEL01` `0x7F3C` · `GIAFIR01` `0x7F3E` · `OHBGOL03` `0x7F40` · `GENEFN01` `0x7F41`

### H16 · 151–160

```lua
for _,r in ipairs({"AEGNOLL","AEMERHOB","CHEVIL01","OGRE01","PLYWYVRN","CARCRA01","CHICKER","RAT2","VORSQUIR","BIRD"}) do C:CreateCreature(r) end
```

`AEGNOLL` `0x8000` · `AEMERHOB` `0x8100` · `CHEVIL01` `0x8200` · `OGRE01` `0x9000` · `PLYWYVRN` `0xA000` · `CARCRA01` `0xA100` · `CHICKER` `0xC200` · `RAT2` `0xC300` · `VORSQUIR` `0xC400` · `BIRD` `0xD300` (remplace DECK, contrôleur de jeu de cartes sans dessin observé)

### H17 · 161–170

```lua
for _,r in ipairs({"PETTIN","DEMMAU01","GAROCK","MUMGRE01","DEMOSUM1","ROGTRO01","ABISRED1","ELEMCRYO","DEMGLA01","BANSHE01"}) do C:CreateCreature(r) end
```

`PETTIN` `0xE010` · `DEMMAU01` `0xE050` · `GAROCK` `0xE070` · `MUMGRE01` `0xE080` · `DEMOSUM1` `0xE090` · `ROGTRO01` `0xE0B0` · `ABISRED1` `0xE0E0` · `ELEMCRYO` `0xE0F0` · `DEMGLA01` `0xE0F1` · `BANSHE01` `0xE0F2`

### H18 · 171–180

```lua
for _,r in ipairs({"FSHORDE3","ELEHOB01","FSHORDE1","ICGOB02","ICLIZ01","ICMYC01","ICMYC02","ORC05","AR18FIG","RORCS01"}) do C:CreateCreature(r) end
```

`FSHORDE3` `0xE400` · `ELEHOB01` `0xE410` · `FSHORDE1` `0xE420` · `ICGOB02` `0xE430` · `ICLIZ01` `0xE500` · `ICMYC01` `0xE600` · `ICMYC02` `0xE610` · `ORC05` `0xE700` · `AR18FIG` `0xE710` · `RORCS01` `0xE720`

### H19 · 181–190

```lua
for _,r in ipairs({"ARMY01","SEWYAG02","SARGRD10","FIRARC01","FSHORDE5","HGSAL01","ICSALCOL","ICFUNG02","GRTOMB01","AR18SKEL"}) do C:CreateCreature(r) end
```

`ARMY01` `0xE800` · `SEWYAG02` `0xE810` · `SARGRD10` `0xE820` · `FIRARC01` `0xE830` · `FSHORDE5` `0xE840` · `HGSAL01` `0xE900` · `ICSALCOL` `0xE910` · `ICFUNG02` `0xEA00` · `GRTOMB01` `0xEB00` · `AR18SKEL` `0xEB10`

### H20 · 191–195

```lua
for _,r in ipairs({"DBONEF01","ICYUAN01","ICYUAN02","ICYUAN03","ELEMHYDR"}) do C:CreateCreature(r) end
```

`DBONEF01` `0xEB20` · `ICYUAN01` `0xED00` · `ICYUAN02` `0xED10` · `ICYUAN03` `0xED20` · `ELEMHYDR` `0xEF10`

### V01 · 001–010

```lua
for _,r in ipairs({"SARVOLO","COPCUST3","ELEPUZ03","PIRPIR01","CRODRU01","QSTA4200","CENTEO01","OHBBRANS","PPGIRL","KALAH2"}) do C:CreateCreature(r) end
```

`SARVOLO` `0x2100` (témoin ENDVOLO) · `COPCUST3` `0x4000` · `ELEPUZ03` `0x4010` · `PIRPIR01` `0x4100` · `CRODRU01` `0x4101` · `QSTA4200` `0x4200` (témoin GORALT1) · `CENTEO01` `0x4300` · `OHBBRANS` `0x4400` · `PPGIRL` `0x4410` · `KALAH2` `0x4600`

### V02 · 011–020

```lua
for _,r in ipairs({"ARNMAN07","UHRANG01","WALLA","VARA","CHALPC11","DANNO","CHALPC06","BFTOWN3","DUEMAG01","SHTH03"}) do C:CreateCreature(r) end
```

`ARNMAN07` `0x4700` · `UHRANG01` `0x4710` · `WALLA` `0x5002` · `VARA` `0x5013` · `CHALPC11` `0x5101` · `DANNO` `0x5103` · `CHALPC06` `0x5112` · `BFTOWN3` `0x5113` · `DUEMAG01` `0x5202` · `SHTH03` `0x5300`

### V03 · 021–030

```lua
for _,r in ipairs({"RNGWLF01","CEDRUID2","CYRANDO","OHBLARIS","BDPRST01","D1MOTHHA","LISSA","UHMER02","OHRDWS03","ESCORT2"}) do C:CreateCreature(r) end
```

`RNGWLF01` `0x5310` · `CEDRUID2` `0x6001` · `CYRANDO` `0x6004` · `OHBLARIS` `0x6005` · `BDPRST01` `0x6012` · `D1MOTHHA` `0x6013` · `LISSA` `0x6014` · `UHMER02` `0x6104` · `OHRDWS03` `0x6112` · `ESCORT2` `0x6113`

### V04 · 031–040

```lua
for _,r in ipairs({"MAJAN","BUNKIN","DADUER4","JAGA4","BEELOO","VVSHAD9","MAEGUY02","KYLIE","SLSHOP02","C6DRIZZ"}) do C:CreateCreature(r) end
```

`MAJAN` `0x6114` · `BUNKIN` `0x6115` · `DADUER4` `0x6202` · `JAGA4` `0x6303` · `BEELOO` `0x6304` · `VVSHAD9` `0x6312` · `MAEGUY02` `0x6313` · `KYLIE` `0x6314` · `SLSHOP02` `0x6315` · `C6DRIZZ` `0x6400`

### V05 · 041–050

```lua
for _,r in ipairs({"AMELM01","BEARPO01","FAMRAB","DEER01","FAMFER","PHEAS01","BARSAIL1","FAMFAI25","BATFORM1","FINMEL01"}) do C:CreateCreature(r) end
```

`AMELM01` `0x6401` · `BEARPO01` `0x7203` · `FAMRAB` `0x7F17` · `DEER01` `0x7F18` · `FAMFER` `0x7F20` · `PHEAS01` `0x7F21` · `BARSAIL1` `0x7F2A` · `FAMFAI25` `0x7F2D` · `BATFORM1` `0x7F39` · `FINMEL01` `0x7F3D`

### V06 · 051–060

```lua
for _,r in ipairs({"OHBDENNA","AMCOW","HORSE","ARNMAN01","FIGPIT","SHOP2","TOUR1","TOUR2","ANNO1","BATIN01"}) do C:CreateCreature(r) end
```

`OHBDENNA` `0x7F42` · `AMCOW` `0xB000` · `HORSE` `0xB100` · `ARNMAN01` `0xB200` · `FIGPIT` `0xB400` · `SHOP2` `0xB410` · `TOUR1` `0xB500` · `TOUR2` `0xB510` · `ANNO1` `0xB600` · `BATIN01` `0xC000`

### V07 · 061–070

```lua
for _,r in ipairs({"CAT","BATOUT01","PIRBOB01","SARPROVF","DASLAVE3","DASLAVE4","BERNARD","RERAK06","PIRFSH01","DASLAVE5"}) do C:CreateCreature(r) end
```

`CAT` `0xC100` · `BATOUT01` `0xC500` · `PIRBOB01` `0xC600` · `SARPROVF` `0xC610` · `DASLAVE3` `0xC700` · `DASLAVE4` `0xC710` · `BERNARD` `0xC800` · `RERAK06` `0xC810` · `PIRFSH01` `0xC900` · `DASLAVE5` `0xC910`

### V08 · 071–078

```lua
for _,r in ipairs({"DASLAVE6","RERAK05","PRIS02","EAGLE","OHNJEROM","VULTURE","BIRD_IN","BDSHA06C"}) do C:CreateCreature(r) end
```

`DASLAVE6` `0xCA00` · `RERAK05` `0xCA10` · `PRIS02` `0xCB00` · `EAGLE` `0xD000` · `OHNJEROM` `0xD100` · `VULTURE` `0xD200` · `BIRD_IN` `0xD400` · `BDSHA06C` `0xE265`

## Série A · 58 IDs sans CRE stock associé

Tester avec un CRE dédié ou un déclencheur natif vérifié. Chaque ID reste à contrôler jusqu’à sa validation explicite.

### A01

```lua
for _,r in ipairs({"QAA1003","QAA1004","QAA1102","QAA1103","QAA1104","QAA1204","QAA1207","QAA4002","QAA4012","QAA4102"}) do C:CreateCreature(r) end
```

- [x] `0x1003` WYVERN_WHITE_BIG · `QAA1003`
- [x] `0x1004` WYRMLING_ALBINO · `QAA1004`
- [x] `0x1102` FIEND_BLUE · `QAA1102`
- [x] `0x1103` FIEND_GREEN · `QAA1103`
- [x] `0x1104` FIEND_RED · `QAA1104`
- [x] `0x1204` DRAGON_AQUA · `QAA1204`
- [x] `0x1207` DRAGON_MULTICOLOR · `QAA1207`
- [x] `0x4002` STATIC_NOBLE_MAN_MATTE · `QAA4002`
- [x] `0x4012` STATIC_NOBLE_WOMAN_MATTE · `QAA4012`
- [x] `0x4102` STATIC_PEASANT_MAN_MATTE · `QAA4102`

### A02

```lua
for _,r in ipairs({"QAA4110","QAA4112","QAA4500","QAA4800","QAA5001","QAA5011","QAA5012","QAA5201","QAA5212","QAA5301"}) do C:CreateCreature(r) end
```

- [x] `0x4110` STATIC_PEASANT_WOMAN_CHAIR · `QAA4110`
- [x] `0x4112` STATIC_PEASANT_WOMAN_MATTE · `QAA4112`
- [x] `0x4500` SLEEPING_FAT_MAN_HUMAN · `QAA4500`
- [x] `0x4800` SLEEPING_MAN_HALFLING · `QAA4800`
- [x] `0x5001` CLERIC_MALE_ELF_LOW · `QAA5001`
- [x] `0x5011` CLERIC_FEMALE_ELF_LOW · `QAA5011`
- [x] `0x5012` CLERIC_FEMALE_DWARF_LOW · `QAA5012`
- [x] `0x5201` MAGE_MALE_ELF_LOW · `QAA5201`
- [x] `0x5212` MAGE_FEMALE_DWARF_LOW · `QAA5212`
- [x] `0x5301` THIEF_MALE_ELF_LOW · `QAA5301`

### A03

```lua
for _,r in ipairs({"QAA5302","QAA5311","QAA5312","QAA6015","QAA6205","QAA6214","QAA6215","QAA7313","QAA7601","QAA7602"}) do C:CreateCreature(r) end
```

- [x] `0x5302` THIEF_MALE_DWARF_LOW · `QAA5302`
- [x] `0x5311` THIEF_FEMALE_ELF_LOW · `QAA5311`
- [x] `0x5312` THIEF_FEMALE_DWARF_LOW · `QAA5312`
- [x] `0x6015` CLERIC_FEMALE_HALFORC · `QAA6015`
- [x] `0x6205` MAGE_MALE_HALFORC · `QAA6205`
- [x] `0x6214` MAGE_FEMALE_GNOME · `QAA6214`
- [x] `0x6215` MAGE_FEMALE_HALFORC · `QAA6215`
- [x] `0x7313` ELEMENTAL_FIRE_SMALL_PURPLE · `QAA7313`
- [x] `0x7601` MAUREZHI · `QAA7601`
- [x] `0x7602` MYRLOCHAR · `QAA7602`

### A04

```lua
for _,r in ipairs({"QAA7603","QAA7604","QAA7701","QAA7801","QAA7802","QAA7900","QAA7F3F","QMON7F43","QAA7F45","QAA7F46"}) do C:CreateCreature(r) end
```

- [x] `0x7603` DOG_GRAY · `QAA7603`
- [x] `0x7604` SPIDER_WATER · `QAA7604`
- [x] `0x7701` REVENANT · `QAA7701`
- [x] `0x7801` GIBBERLING_BROOD · `QAA7801`
- [x] `0x7802` BLACK_PUDDING · `QAA7802`
- [x] `0x7900` SLIME_GREEN · `QAA7900`
- [x] `0x7F3F` GIANT_YAGA-SHURA · `QAA7F3F`
- [x] `0x7F43` YOCHLOL · CRE test `QMON7F43`
- [x] `0x7F45` LAGOON_CREATURE · `QAA7F45`
- [x] `0x7F46` DEATH_TYRANT · `QAA7F46`

### A05

```lua
for _,r in ipairs({"QAA7F50","QAA7F51","QMON7F52","QMON7F53","QMON7F54","QMON7F55","QMON7F60","QAAA200","QAAB210","QAAB300"}) do C:CreateCreature(r) end
```

- [x] `0x7F50` NISHRUU · `QAA7F50`
- [x] `0x7F51` HAKEASHAR · `QAA7F51`
- [x] `0x7F52` SAILOR_GREEN · CRE test `QMON7F52`
- [x] `0x7F53` SAILOR_RED · CRE test `QMON7F53`
- [x] `0x7F54` SAILOR_DARK · CRE test `QMON7F54`
- [x] `0x7F55` CRUSADER_SOLDIER · CRE test `QMON7F55`
- [x] `0x7F60` SNAKE_WATER · CRE test `QMON7F60`
- [x] `0xA200` WYVERN_WHITE · `QAAA200`
- [x] `0xB210` STATIC_HARLOT_WOMAN · `QAAB210`
- [x] `0xB300` STATIC_BOY · `QAAB300`

### A06

```lua
for _,r in ipairs({"QAAB310","QAAB610","QAAB700","QAACC04","QAAE020","QAAE27F","QAAE28A","QAAE292"}) do C:CreateCreature(r) end
```

- [x] `0xB310` STATIC_GIRL · `QAAB310`
- [x] `0xB610` STATIC_NOBLE_WOMAN · `QAAB610`
- [x] `0xB700` STATIC_SLAVE · `QAAB700`
- [x] `0xCC04` RAT_OUTSIDE · `QAACC04`
- [x] `0xE020` DONOT_USE · `QAAE020`
- [x] `0xE27F` BOAR_WILD · `QAAE27F`
- [x] `0xE28A` TROLL_SPECTRAL · `QAAE28A`
- [x] `0xE292` ETTIN_GHOST · `QAAE292`

### Test groupé des six palettes G2 corrigées

CRE de test hostiles créés et installés dans `override`, dérivés de GENEFN01 sans script spécifique Efreeti. Invocations de combat permettant d'exercer les banques G2 ; identité visuelle par palette et nom. Aucun CRE stock modifié.

```lua
for _,r in ipairs({"QMON7F43","QMON7F52","QMON7F53","QMON7F54","QMON7F55","QMON7F60"}) do C:CreateCreature(r) end
```

## Journal des validations

- 2026-12-18 12:27:09–12:28:35 · H02–H04 : confirmation visuelle utilisateur ; 30/30 IDs composés HD ×2, 30/30 traces de frame intermédiaire ; zéro warning/erreur. Roturier 0x6103 : WQSC0G1/A1/A3/A5 intégrés au composite HD. Catalogue et DLL vérifiés.
- 2026-12-18 16:30:53–16:32:28 · H05–H07 : confirmation visuelle utilisateur ; 30/30 IDs composés HD ×2, 28/30 traces de frame intermédiaire ; zéro warning/erreur. 6305 : ressources équipées avec annexes, intermédiaire non journalisé dans cette session ; 6406 : CSHDG1/MDGU1G1/CSHDCA/MDGU1CA sans intermédiaires, composition HD confirmée.
- 2026-12-18 16:30:53–16:37:24 · H08–H10 : tous les IDs HD ×2 confirmés. Utilisateur : seul CHWRAITH présente un défaut visuel. H08 : 7314 MFIE, palette CRC 0947181D refusée, flags 80200D4, avertissement natif à 16:34:46.600 ; HD de nouveau à 16:34:49.908. H09 validé. H10 : 7A03 sans trace intermédiaire ; 7C00 MXVTG1 intermédiaires 206/205, aucun repli ; CHWRAITH.ITM équipé : opcodes 65 (Blur) et 40 (Slow), timing 2. Autres CRE stock partageant 7C00 : PPGUARD1, XVART01, XVARTSU, YSGP01. Proposition : désactivation interpolation pose/déplacement sur l’acteur spectral concerné, HD et Blur natif conservés ; aucun correctif appliqué.
- 2026-12-18 · MPFIX v14 compilée/installée ; 7 280 frames MFIE, 23 frames/184 texels de queue vérifiés. CHWRAITH interpolation désactivée sur resref CRE exact. Retest visuel et logs des deux exceptions en attente.
- 2026-12-18 16:48:49–16:49:46 · v14 : utilisateur valide CHWRAITH et Burning Man. CHWRAITH exemption loguée 16:48:58.277, 3 ressources HD ×2, zéro intermédiaire attendu. MFIE : banques G1 253/G2 252 acceptées, complétion de queue 16:49:44.136 (index 252), 10 traces HD, intermédiaire observé ; aucun avertissement/repli. H08 et H10 clos.
- 2026-12-18 16:51:56–16:53:47 · H11–H13 v14 : confirmation visuelle utilisateur ; 30/30 HD ×2, 30/30 intermédiaires logués ; zéro avertissement/erreur. Catalogue 63 869 routes.
- 2026-12-18 16:54:56–16:56:53 · H14–H16 v14 : 29/30 HD ×2, 27/30 inter logués. H14 armure sol : GLEAT01/GCHAN01/GCLCK02 présents dans registre 67 assets, dimensions stock identiques ; au moins un tas 3 couches HD, traces actuelles non attribuables à l’armure. Dévas MSOG/MASG HD et inter, zéro repli, contours perfectibles acceptés ; audit ombres v13 0 frame candidate sur leurs 34 BAMs. 7F41 GENEFN01 à 16:55:36.654 : MDJLG22, palette refusée, fallback ; sept BAMs MDJLG2/21–26 encodés MDJL_E1 au lieu de MDJL_E2 (247/256 RGB différents). D300 DECK aucun dessin logué, utiliser BIRD stock (RANDFLY). Aucun correctif appliqué.
- 2026-12-18 · v15 installée. 7F41 7 629 frames G2 E2 vérifiées, 11 781 slots/2 310 inter, 7 BAMs corrigés ; retest demandé. Audit banques : six autres IDs 7F43/52/53/54/55/60, 42 BAMs G2 à traiter. Logs `GROUND_ICON_DRAW` distinguent HD, vanilla et no-draw.
- 2026-12-18 17:10:11–17:10:53 · Efreeti v15 : 9 traces HD ×2 dont 3 G2 (MDJLG21, MDJLG22, MDJLG2), intermédiaire observé, zéro avertissement/repli. Validation logs acquise ; confirmation visuelle utilisateur non consignée.
- 2026-12-18 · Efreeti 7F41 validé visuellement par l’utilisateur après la session v15 conforme ; H15 clos.
- 2026-12-18 · six palettes G2 supplémentaires corrigées/installées, 42 feuilles HD/19 382 frames, 21 861 slots/6 611 inter vérifiés. Audit 130/130 routes conforme. QA visuelle six IDs en attente ; H15 Efreeti validé sur catalogue précédent.
- 2026-12-18 17:20:39–17:21:29 · les six CRE QMON corrigés sont validés visuellement par l’utilisateur. 6/6 HD ×2, G2/G21/G22 HD sur chaque ID (18 traces d’attaque), 6/6 intermédiaires logués et zéro avertissement/repli. A04 1/10, A05 5/10.
- 2026-12-18 17:22:19–17:24:12 · H17–H19 : 30/30 HD ×2 et intermédiaires, zéro avertissement créatures. Sol H18 17:23:11.381 : GROUND_ICON_DRAW vanilla GSW2H01,GTREAS01,GLEAT01 ; trois couches résolues, surface 54×27, cause `layer exceeds native pile surface`. GLEAT01 28×27 stock/HD ; un décalage hors surface provoque le rejet du tas entier. Tas GAROW01×3 HD à 17:23:29.061. Proposition : clipper chaque couche aux limites de la surface FX native avant composition, avec conservation du masque d’occlusion. Pas de correction installée.
- 2026-12-18 · MPFIX v16 installée ; clipping de toutes les couches du tas, 4 356 comparaisons/67 assets hors jeu réussies. Traces `GROUND_ICON_CLIP` et `GROUND_ICON_DRAW` pour vérifier la disparition du repli sur le tas GSW2H01/GTREAS01/GLEAT01. QA objets au sol ouverte.
- 2026-12-18 17:31:04–17:32:11 · retest v16 H17–H19 : 30/30 HD ×2, 28/30 intermédiaires logués (E070/E090 non observés dans cette session), aucun avertissement/erreur. Sol : 14/14 tas logués HD, 0 vanilla, 2 clips ; GLEAT01 à 17:31:42.514 origine (11,3), asset 28×27, surface 54×27, rectangle (11,3)–(39,27), composite GSW2H01/GAMUL02/GLEAT01 HD. Six tas avec armure cuir HD. Correctif confirmé côté moteur ; pas de nouvelle validation visuelle explicite. H17–H19 déjà validés, compteurs inchangés.
- 2026-12-18 17:33:50–17:34 puis redémarrage 17:35:03–17:35:33 · H20 : 5/5 HD, 4/5 inter (EB20 non journalisé). V01 : 8/10 HD + inter ; aucun dessin de 2100 ENDVOLO/4200 GORALT1 avant interruption. Plantage attribué par l’utilisateur à un PNJ invoqué ; aucun correctif demandé. V02 deuxième session : 10/10 HD + inter. Aucun avertissement sprite/repli natif dans les deux sessions ; avertissement EEex de démarrage récupéré. Sol GBELT01 clippé, tas GBULL03/GRING01/GBELT01 HD ; aucun repli sol. Validation visuelle H20/V01/V02 non explicitement consignée, compteur inchangé.
- 2026-12-18 17:37:40–17:38:18 · ENDVOLO et GORALT1 retest individuels : zéro trace 2100/4200, aucun repli ; dialogue GORALT1 possible (INPAIVSG → StartDialogNoSet). ENDVOLO CRE opcode 271 permanent (avatar supprimé), cas documenté 2026-10-04 ; SARVOLO même animation sans effets. GORALT1 MAGE01 équipé, opcode 20 invisibilité ; les 8 CRE stock 4200 portent MAGE01, dont certains ont aussi opcode 20 direct. Tests vanilla utilisateur à venir, aucun correctif ni validation visuelle déduite.

- 2026-12-18 17:40:46–17:41:10 · utilisateur confirme ENDVOLO/GORALT1 invisibles aussi en vanilla et SARVOLO visible. 2100 UVOLG1 HD ×2 BOX/NEAREST à 17:40:54.884 ; inter à 17:40:55.732 ; aucun repli sprite. 2100 validé. Témoin QSTA4200 ajouté dans override Steam dev : ARNMAN01 neutre sans effets/objets/scripts/dialogue, animation 4200, noms GORALT1 ; SHA256 61FC9F630ADD190C36B6F98D251A8794C27D10AE24EF1996137431491B28151F. Retest visuel et logs 4200 en attente.

- 2026-12-18 17:44:02–17:44:15 · QSTA4200 : SHMCM frame 006 native 24×28, HD 48×56 BOX/NEAREST, `Q3M_FAMILY_WITNESS` 1/1 couche complète ; intermédiaire 147 sequence 16 slot 29 ; zéro repli/avertissement créature. Screenshot Steam 20261218174414_1.jpg : demi-corps conforme aux 13 frames natives extraites de NPCAnim.bif (STATIC_HUMANCLERIC_MAN_CHAIR, 0x4200, 24–45×27–37). Aucun défaut de clipping ; partie inférieure absente de la source. V01 désormais 10/10 logs HD/inter ; confirmation utilisateur à consigner.

- 2026-12-18 · utilisateur valide explicitement H20, V01 et V02 ; logs conformes, 25/25 HD ×2 et 24/25 intermédiaires journalisés (EB20 non observé). V01 témoins SARVOLO/QSTA4200 validés. Total 210/331, reprise V03.

- 2026-12-18 17:49:16–17:50:26 · V03–V05 : confirmation visuelle utilisateur ; 30/30 HD ×2, 30/30 intermédiaires journalisés, aucun avertissement/erreur créature ni repli ; avertissement EEex de démarrage récupéré. Total 240/331, reprise V06.

- 2026-12-18 17:51:19–17:53:20 · V06–V08 : 28/28 HD ×2 et inter, zéro repli/avertissement créature. Utilisateur signale scène V06 et pixels blancs intermittents C610 SARPROVF / CB00 PRIS02. NPROHG1/E et NSLVHG1/E, owner 12, 488 créneaux intermédiaires : tous introduisent des couples I/F absents des deux poses HD natives de référence, y compris clairs selon palette BAM source (indicatif pour false-color). Simulation recette C : 479 recalages valides sans nouveau couple matière, 9 replis pose HD native. Proposition : généraliser la [recette C](../pipeline/recipes/creature-native-recalage-r13/README.md) aux familles owner 12/13 (31 IDs, 60 feuilles uniques), puis auditer les autres familles non traitées avant extension. Aucun correctif appliqué, compteur inchangé.

- 2026-12-18 · catalogue pixels clairs installé et sonde installée conforme : 272 452 créneaux natifs, 76 046 intermédiaires ; 136 745 frames HD natives et palettes identiques. 100 IDs modifiés dont 64 validés sur le catalogue précédent (H 55, V 6, A 3) ; retests ciblés dans le tableau, validations précédentes conservées dans le journal historique. 176/331 validations acquises sur le catalogue actif.

- 2026-12-19 12:46:43–12:47:49 · SARPROVF C610 confirmé corrigé par utilisateur, HD ×2 et inter actifs sans repli. PRIS02 CB00 est le Prisonnier, nom TLK FR 10710 ; correction du diagnostic : dans V08, Esclave = DASLAVE6 CA00 (NNOMHG1/E, nom TLK FR 13884/13885), déjà retraité dans le catalogue actif. Screenshot Steam 20261218175254_1.jpg. Retest DASLAVE6 attendu. 177/331 validés.

- 2026-12-19 12:48:34–12:48:44 · DASLAVE6 CA00 validé visuellement par utilisateur ; 12:48:41.905 NNOMHG1 HD ×2, couche complète ; inter 173 à 12:48:42.485. Aucun repli sprite. 178/331. Session précédente 12:46:43–12:48:10 : explosion de chair lors de la mort signalée ; seuls EFX_STREAM_DIAGNOSTIC SPDISPMA à 12:46:59 ; compteurs GPU 160 draws/79 uploads constants de 12:47:04 à 12:48:09. Effet de mort tardif hors rendu HD streamé ; SPCHUNKS/SPBLOOD/SPFLESHS déjà présents registre ×4 (190/110/122 frames). Resref et chemin natif exact non journalisés, piste particules/scope FX ; diagnostic distinct à effectuer.

- 2026-12-19 · v17 compilée et installée, 4/4 tests moteur effets, 180 phases registre réel et préchargement 300 frames conformes. Test explosion chair sur PRIS02 ou DASLAVE6 à faire ; traces `DEATH_FRAGMENT_DRAW`. Validation sprites 178/331 acquise sur catalogue inchangé.

- 2026-12-19 13:08:27–13:08:50 · utilisateur confirme explosion chair. SPBLOOD cinq IDs 0200–0240, 96/96 traces HD, 60/60 phases observées, 0 vanilla/no-draw ; palette réalisée, deux couches, 960 draws GPU, 0 CPU/draw miss, 0/8 firstSubmitMiss. SPCHUNKS pas retesté. 16 avertissements eau dus à la configuration CMake v17 initiale ; registre eau v16 rétabli (header SHA identique), objet recompilé puis DLL v17 corrigée installée ; autres objets/catalogues conservés. [Preuve](../docs/measurements/death-particles-path-20261219-v1/README.md).

- 2026-12-19 · SPBLOOD/X33N31 contours Bézier contraints installés ; 220 backings, alpha reconstruite avant mélange des clés, 240 phases vérifiées au registre réel ; registre/cycles constructeur, DLL v17 et catalogue créatures conservés. [Comparaison, preuve et retour](../effects/batches/spblood-bezier-20261219-v1/README.md). QA visuelle explosion lissée ouverte.

- 2026-12-19 13:30:01–13:30:37 · explosion SPBLOOD contours Bézier validée visuellement par utilisateur ; 96/96 traces HD, 5 IDs 0200–0240, 60/60 phases liées, 3 408 draws HD, 0 CPU/draw miss, 0/16 firstSubmitMiss. Palette native appliquée (deux empreintes), 300 frames mort préchargées. Aucun repli signalé ; avertissement EEex de démarrage récupéré, zéro avertissement eau (registre v16 restauré confirmé). Correction effet validée ; compteur sprites 178/331 inchangé. Reprise V06–V08.

- 2026-12-19 13:31:46–13:33:07 · V06–V08 validés visuellement par utilisateur ; 28/28 HD ×2, 26/28 intermédiaires logués ; C000/C500 ABATG1/E partagent les mêmes feuilles actives (6/4 créneaux intermédiaires), HD confirmé et annexes vérifiées. Zéro repli sprite, avertissement EEex de démarrage récupéré, zéro avertissement eau. 204/331 validés. A01–A03 : 30 CRE `QAAxxxx` neutres installés et SHA vérifiés, ARNMAN01 sans scripts, dialogue, objets ou effets ; fichier `.work/qa-series-a01-a03-20261219-v1/installed.json`.

- 2026-12-19 13:38:17–13:40:10 · A01–A03 : 30/30 HD ×2 et 30/30 intermédiaires, aucun repli vanilla ; A02/A03 validés par utilisateur. A01 palette dragon suspectée : capture Steam 20261219134005_1.jpg = 1207 DRAGON_MULTICOLOR (central), 1204 DRAGON_AQUA à droite. Comparaison stock BAM des neuf parties MDR12[1–9]00 frame 1/0 et reconstruction HD avec BMP natifs MDR1_MC2/AQ2 : mêmes teintes violettes/vertes/bleues et mouchetures intrinsèques au MC. 567/567 routes de chacun des deux IDs : palette HD source identique aux banques natives suffixes 1–5, 0 écart RGB. À 13:40:05.977 : 1207 9 HD/8 gutters/0 native ; 1204 4 HD/4 gutters/0 native pour parties visibles. Une voie NEAREST HD=9 à 13:39:23, aucun retour x1. Comparatifs `.work/qa-dragon-palette-20261219/0x1207-native-hd.png` et `0x1204-native-hd.png`. A01 logs conformes, confirmation visuelle utilisateur en attente ; 224/331.

- 2026-12-19 · A01 validé explicitement par utilisateur après comparaison du Dragon multicolore avec la palette native et logs 10/10 HD/inter conformes. 234/331. A04–A06 : 22 CRE neutres `QAAxxxx` ajoutés et six témoins QMON hostiles G2 existants vérifiés ; 28 commandes groupées disponibles. Reçu `.work/qa-series-a04-a06-20261219-v1/installed.json`.

- 2026-12-19 13:55:46–13:56:57 · A04–A06 : validation visuelle utilisateur ; 28/28 HD ×2, 27/28 inter journalisés, aucun repli ; CC04 ARATG1 HD, annexes ARATG1/G1E/INV 29+24+2 créneaux présentes. Les six palettes G2 ont au moins une trace G2 HD (7F43 et 7F52–55/60). Avertissement EEex de démarrage récupéré, zéro avertissement eau. Série A 58/58, total 259/331 ; reprise ciblée H02 3000, H07 7302, H11 7F00–7F05.

- 2026-12-19 14:00:06–14:01:09 · retests H02 (3000), H07 (7302), H11 (7F00–7F05) validés par utilisateur ; 8/8 HD ×2 et intermédiaires, zéro repli, seul avertissement EEex de démarrage récupéré. Total 267/331 ; reprise ciblée H12, H13, H14.

- 2026-12-19 14:02:52–14:03:46 · retests H12–H14 validés par utilisateur ; 29/29 HD ×2, 28/29 intermédiaires (7F0A sans trace), zéro repli sprite ; seul avertissement EEex de démarrage récupéré. Total 296/331 ; reprise ciblée H15–H17 (BIRD pour D300).

- 2026-12-19 14:05:50–14:06:47 · H15–H17 : 12/12 HD ×2 et inter, zéro repli, avertissement EEex de démarrage récupéré. 11 IDs visuellement acceptés ; OHBGOL03 7F40 clignote. Audit exhaustif catalogue actif 4580D001… : 1 694 créneaux, 4 candidats isolés MGLMG13 (3)/MGLMG21 (1), MGLMG14 déjà corrigé par garde échantillonnée. Retest 7F40 ouvert ; total 307/331.

- 2026-12-19 14:15:10–14:15:30 · retest OHBGOL03 7F40 accepté par utilisateur ; 7 BAM HD ×2, inter 30 i/s à 14:15:20.929, feuilles corrigées MGLMG21 shard 13377 et MGLMG13 shard 13376 chargées et dessinées HD, zéro repli, seul avertissement EEex de démarrage récupéré. H15 10/10 ; total 308/331. Reprise H18–H20.

- 2026-12-19 14:16:59–14:17:37 · retests H18–H20 acceptés par utilisateur ; 7/7 HD ×2 et intermédiaires, zéro repli, seul avertissement EEex de démarrage récupéré. Total 315/331. Restent V01/V05 (6) et H01 individuellement (10).

- 2026-12-19 14:19:42–14:20:25 · V01/V05 : 6/6 HD ×2 et inter, zéro repli, screenshots 14:20:04/06 : 4000 SNOMC entre-jambes noir intermittent. Promotion alpha 128→255 : 189/223/0 texels frames 5/6/7 et 209/0 frames 425/427. Audit famille assise : 4100/4110 aussi grandes composantes ; exception limitée aux six IDs v18. Compilation réussie, SHA registre eau identique, SHA DLL installée et sauvegarde v17 vérifiés.

- 2026-12-19 14:31:09–14:31:51 · 6/6 assis v18 acceptés visuellement ; 6/6 HD ×2 et intermédiaires, zéro promotion alpha intérieure sur ces IDs, zéro repli, seul avertissement EEex de démarrage récupéré. V01 et A02 validés, total 318/331. Restent H01 (10 individuellement), V05 (3 IDs recalés).

- 2026-12-19 14:33:13–14:33:53 · V01 complément (2100/4300/4400/4410/4600) et V05 (7F18/7F2A/7F3D) acceptés visuellement ; 8/8 HD ×2 et intermédiaires, zéro repli, seul avertissement EEex de démarrage récupéré. V 78/78 ; total 321/331. Reste H01 (10, individuellement).

- 2026-12-19 14:34:36–14:38:18 · H01 : 10/10 HD ×2, inter, raccords acceptés, zéro repli ; 1000/1100/1300 visuellement validés. Captures 14:36:29/14:37:10/14:37:20 : ombres opaques entre bras/torse dragons ; promotion multipart indice 1 alpha127→255. MDR12/00 frame0 îlot 507 texels, MDR32/00 frame0 îlot 649 ; stock correspondant indice1 (501/511 et 756/776 texels candidats). Pose v11 MDR13/01 frame21 : 2 811 texels répartis en 185 îlots, max 264. Distinguer ombre de creux anatomique et petits détails de matière ; traiter les 9 variantes 1200–1208 après audit, préserver pose v11. Total 324/331.

- 2026-12-19 14:49:26–14:51:23 · les 9 dragons 1200–1208 sont visuellement acceptés sous v19 (ombres corrigées, pixels transparents et raccords OK) ; 9/9 intermédiaires, 756 passes HD et 704 marges HD dans les traces échantillonnées, 0 passe native et 0 repli shader. 30 traces MPFIX v19 de préservation alpha, toutes variantes touchées ; seul avertissement EEex de démarrage récupéré. H01/A01 validés, H 195/195, V 78/78, A 58/58, total 331/331. QA V2 terminée.
