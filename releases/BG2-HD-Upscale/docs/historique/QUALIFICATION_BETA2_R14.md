# Qualification Steam · bêta.2 r14 décor ×2 splash

> **Archive, ne pas utiliser pour préparer une release.** État courant : [PROCHAINE_RELEASE.md](../PROCHAINE_RELEASE.md).

**État : installation Steam neuve testée partiellement ; M09 et C01 corrigés et acceptés sous DLL v21.** ZIP r14 `9F6027C6C35B90D23221C9A50FDC84DDDF45986C06698542D57C65E3C3F69B86`, 19 301 563 865 o ; [reçu](../../manifests/local-archive-beta.2-r14-area-animations-x2-splash.json). DLL v19 `704C7C51…`, catalogue créatures `C2A3F944…`. Steam dev : QA sprites 331/331 déjà acquise ; ici, validation du paquet sur 15 familles et cas sensibles sélectionnés. Les tests de scènes et de décor couvrent aussi les ajouts r5–r13 hérités. [Périmètre exact](RELEASES_1.0.0.md#relecture-des-notes-historiques-et-contrôle-du-zip-r14-2026-12-19).

- Préalable désinstallation vérifié : [snapshot indépendant du Steam dev v19 et profil de jeu, comparaison r14](../../../../docs/SAUVEGARDE_INSTALLATIONS_BG2EE.md#référence-avant-désinstallation-steam-et-test-r14--2026-12-19). `completed.json` présent, sources de release détachées de Steam.

Noter le résultat par ID (`OK`, `BUG`, `NON TESTÉ`) et l'heure si anomalie. Utiliser une sauvegarde de test et la recharger entre combats, changements de scène et effets persistants. Les commandes CLUA supposent la console active ; **aucun CRE témoin QAA/QMON/QSTA du dev n'est nécessaire**. Les 20 CRE et 8 SPL listés ci-dessous existent dans la KEY stock BG2EE. La téléportation ouvre une carte, le déclenchement d'une cinématique nécessite souvent une sauvegarde prise avant l'événement.

## 1. Installation neuve, lancement, interface

| ID | Test | Résultat attendu |
|---|---|---|
| [ ] I01 | Installation Steam propre, vérifier le SHA du ZIP, extraire, ouvrir `Install-BG2HD-GUI.exe`, sélectionner l'installation complète avec sprites HD + 30 i/s et ouverture rapide. | Sélection complète, bootstrap EEex si demandé, WeiDU sans arrêt ni composants manquants. |
| [ ] I02 | Avant validation du choix, cocher une carte ayant une animation personnalisée, puis la décocher dans l'autre rubrique. Tester la dépendance sprites HD/30 i/s. | Sélections synchronisées ; 30 i/s disponible seulement avec HD, décochage HD désactive 30 i/s. Revenir à la sélection complète. |
| [ ] I03 | Lancer depuis Steam puis le raccourci BG2 HD ; premier profil vidéo neuf. | Splash Athkatla, barre des tâches et icône normales ; aucun écran bloqué, aucune fenêtre console parasite, plein écran initial. |
| [ ] I04 | Menu principal, fond large GUIBG, logo et sélecteur. | Aucun atlas manquant ni trait parasite ; trois boutons du bas alignés. |
| [ ] I05 | Nouveau panneau BG2 HD Options (Échap/EEex), naviguer, cocher/décocher/revenir. | Panneau lisible, boutons alignés, réglages persistants, état des composants correct. Vérifier les chaînes chinoises, coréennes, russes et ukrainiennes en changeant de langue si disponible. |
| [ ] I06 | Jeu : marqueurs de carte, boutons HUD (normal/survol/grisé), loupe/cadenas/groupe, mettre/retirer la pause. | Boutons HD sans carré parasite ; horloge animée, alignée, coches complètes. |
| [ ] I07 | Options : comparer trois états sprites avec un même personnage en mouvement : HD + 30 i/s, HD seul, HD désactivé. Appliquer le redémarrage indiqué, relancer et remettre HD + 30 i/s. | Sélection indépendante, HD seul garde les images natives agrandies, cadence native quand 30 i/s coupé ; HD+30 i/s réactivable. |
| [ ] I08 | Choisir le mode fenêtré/plein écran, quitter puis redémarrer. | Profil existant respecté. Chargement, défilement, zoom et reprise après pause stables. |
| [ ] I09 | Survol/clic de « Report a Bug », ouvrir le formulaire avec une zone chargée, puis le fermer sans envoi. | Curseur main Windows, retour du curseur du jeu, formulaire au premier plan, zone et journaux proposés. |

## 2. Sprites · contrôle ciblé, 15 familles / 20 CRE stock

Tester dans un espace dégagé (par exemple une carte de test habituelle). Dépauser, regarder quelques secondes au repos, en rotation, en déplacement et en combat lorsqu'applicable ; inspecter de près puis revenir au zoom normal. Invoquer les grandes créatures individuellement ; les autres groupes sont des petits lots à recharger entre eux. Critère commun : HD stable, 30 i/s sur les cycles animés, alpha/ombres/palettes/équipement cohérents, aucune couture ni retour vanilla. Une animation réellement fixe conserve naturellement sa cadence ; CHWRAITH doit conserver sa saccade spectrale native.

### S01 · Multiparties (2 familles, 3 CRE)

```lua
C:CreateCreature("PWYVV01")
C:CreateCreature("DEMBAL02")
C:CreateCreature("DRAGSILV")
```

Une ligne à la fois. Wyverne géante et tanar'ri (4 parties), dragon argenté (9 parties). Observer raccords sur les ailes/membres lors des changements de pose, absence de trous et d'aplats noirs entre bras et torse, transparence des ombres portées. [ ] S01

### S02 · Character, CharacterOld, MonsterLayered, Ankheg (4 familles, 4 CRE)

```lua
for _,r in ipairs({"CHGOOD01","BODFGT01","IOGREMAG","ANKHEG01"}) do C:CreateCreature(r) end
```

Halfling équipé du bouclier WQS (corps/arme/bouclier en composite), gardesinistre (compatibilité Box), ogre mage (couches), ankheg (sol, sortie/enfouissement, contour). [ ] S02

### S03 · MonsterOld, MonsterLarge, MonsterLarge16, MonsterIcewind (4 familles, 4 CRE)

```lua
for _,r in ipairs({"OGRHAL01","OGRE01","CARCRA01","DEMGLA01"}) do C:CreateCreature(r) end
```

Demi-ogre, ogre, charognard, glabrezu. Contrôler déplacement, attaque, lisibilité des contours, recalage et composants superposés. [ ] S03

### S04 · Monster (1 famille, 3 régressions clés)

```lua
for _,r in ipairs({"GENEFN01","OHBGOL03","GOLBUR01"}) do C:CreateCreature(r) end
```

Efreeti (palette G2 et attaques), golem d'argile mineur (absence de scintillement), Burning Man (palettes courtes, flammes HD). [ ] S04

### S05 · TownStatic, Ambient, AmbientStatic, Flying + exception spectrale (4 familles, 5 CRE)

```lua
for _,r in ipairs({"COPCUST3","SARPROVF","TOUR1","BIRD","CHWRAITH"}) do C:CreateCreature(r) end
```

Gentilhomme assis (ombre semi-transparente entre les jambes), courtisane (aucun pixel blanc clignotant), roturier statique, oiseau (attendre son vol), esprit enfant (flou/saccades d'origine). [ ] S05

### S06 · Mort d'un sprite et effet associé (1 CRE supplémentaire)

```lua
C:CreateCreature("PRIS02")
```

Vérifier l'esclave en mouvement (pas de petits pixels clairs), puis le tuer en jeu sur sauvegarde jetable jusqu'à une animation réelle d'explosion de chair. SPBLOOD : fragments HD, contours lissés, transparence et cadence stables. Si la mort ne produit pas de fragments, noter « non déclenché » et retenter avec une cible appropriée. [ ] S06

## 3. Objets au sol, sorts, projectiles

| ID | Essai | Contrôle |
|---|---|---|
| [ ] E01 | Créer `LEAT01`, `CHAN01`, `PLAT01`, `SHLD01`, les déposer au sol isolément puis en tas et près d'un personnage/décor ; surligner avec Tab. | Armure de cuir et autres objets HD, pas de découpe ou de retour vanilla, masques d'occlusion et contours lissés. |
| [ ] E02 | Peau de pierre (SPWI408) sur le lanceur. | Bord Bézier lisse, effet attaché à la cible, pas de pixels parasites. |
| [ ] E03 | Sort Toile d'araignée à AR0202 ou dans un espace dégagé ; tester à l'impact, déploiement complet et disparition. | Toile HD dès l'impact, première phase affichée, pas de flash vanilla. |
| [ ] E04 | Missile magique puis Boule de feu sur une cible distante. | Vol fluide, trajectoire et impact natifs synchronisés ; pas de retour vanilla pendant le vol. |
| [ ] E05 | Éclairs en chaîne : trois ennemis vivants proches. | Déplacement et rebonds fluides, traînées correctes, impacts synchronisés. |
| [ ] E06 | Piège à crâne : poser puis faire approcher un ennemi vivant. | Vol, tête de mort et fragments au déclenchement HD, première phase présente. |
| [ ] E07 | Piège temporel : utiliser la capacité du voleur (SPCL912) sur un terrain approprié, puis déclencher réellement le piège. | Début et fin de l'effet, pas de chargement tardif. |
| [ ] E08 | Colonne de feu sur cible distante (SPPR503). | Chute puis impact/dispersion corrects ; première phase affichée, pas de repli. |
| [ ] E09 | Briser le voleur pétrifié de la Promenade AR0700 (sur sauvegarde appropriée). | Éclats SPCHUNKS bruns avec la palette native et en HD, aucune teinte blanche erronée. |

Codes pratiques pour E01 :

```lua
for _,r in ipairs({"LEAT01","CHAN01","PLAT01","SHLD01"}) do C:CreateItem(r) end
```

Pour E02–E08 : sélectionner le lanceur, placer Player2 à distance si le groupe le permet, utiliser une seule ligne à la fois. Les sorts ciblant une zone peuvent aussi être lancés à la main au sol ; les pièges doivent être réellement déclenchés.

```lua
C:Eval('ForceSpellRES("SPWI408",Player1)',0)
C:Eval('ForceSpellRES("SPWI215",Player2)',0)
C:Eval('ForceSpellRES("SPWI112",Player2)',0)
C:Eval('ForceSpellRES("SPWI304",Player2)',0)
C:Eval('ForceSpellRES("SPWI313",Player2)',0)
C:Eval('ForceSpellRES("SPPR503",Player2)',0)
```

Pour E05 (rebonds), cibler des ennemis véritables plutôt que Player2 :

```lua
for i=1,3 do C:CreateCreature("OGRE01") end
C:Eval('ForceSpellRES("SPWI615",NearestEnemyOf(Myself))',0)
```

Piège temporel : si le personnage possède la capacité, l'utiliser par son bouton d'aptitude ; `SPCL912` est le resref stock. Un effet visuellement absent avant son déclenchement ne suffit pas à conclure.

## 4. Cartes, eau, décor et ouverture rapide

Déplacement direct : `C:MoveToArea("ARxxxx")` (remplacer le code par celui de la ligne). Tester à zoom normal et rapproché, mouvement de caméra, immobile et pause. Pour la pluie/nuit, utiliser une sauvegarde déjà dans ces conditions ou attendre le changement naturel. Noter le jour/nuit et sec/pluie effectivement observés. Les paramètres du lot Eau r10 sont repris dans r14, pas de retest de ses 63 lignes.

| ID | Zone(s) / élément | Contrôle |
|---|---|---|
| [ ] M01 | AR0603, AR1401, AR5204 | Bord du bassin AR0603, raccords/lave AR1401-AR5204 à vitesse ×3, aucune jonction dure/saut. |
| [ ] M02 | AR0512, AR1604 | Eau des alias secs Helm/Umberlee (q=0,10) ; raccords, ondulation modérée. |
| [ ] M03 | AR1000 et AR3000, sec/pluie ; AR1000N si possible | Dérive et amplitude sous la pluie, mêmes bords et transparence ; ouverture rapide au zoom carte locale, fermeture → retour HD. |
| [ ] M04 | AR0413 | Écran de carte locale (zoom) : absence des tuiles noires du secteur corrigé ; en jeu huile/occlusion ; retourner au terrain HD après fermeture. |
| [ ] M05 | AR1600, AR0204, AR2102 | Port de Brynnlaw, lac et grotte : absence des carrés bleus/raccords noirs, extérieur propre, défilement. |
| [ ] M06 | AR0309 | Les deux papillons BUTRFLY, autour de (940,335) et (980,381) : fond transparent, deux variantes correctes. |
| [ ] M07 | AR2300 | Cascade droite FALL2 : fondu du raccord supérieur continu, pas de liseré sombre/stipple ou de repli ; BAM correspondant. |
| [ ] M08 | AR2804 | Cascade à raccord x2 validé, pas de couture ; vérifier l'animation et l'occlusion. |
| [x] M09 | OH7300 | Brumes multiples HD ×2, alias OH73NECR sans rectangle ni disparition ; corrigées et acceptées sous v21 le 2026-12-19 (trace `scale=x2`, ancien SAV). |
| [ ] M10 | AR0408 puis AR0703 | Jet des temples d'Ilmater, gouttes et vasque fluides, alignées ; un autre bassin ordinaire reste normal. |
| [ ] M11 | AR0516 | SPHINCT/SPHINCT2 ×4, masquage par le décor correct, la partie inférieure ne passe pas devant les objets opaques. |
| [ ] M12 | Une carte HD puis une zone vanilla | Temps/continuité au changement de zone, ouverture/fermeture de carte locale et retour terrain ; à sec et sous la pluie quand possible. |

## 5. Animations personnalisées, ponts et cinématiques

Vérifier particulièrement les fondus, teinte jour/nuit, son soumis au volume Effets, reprise du contrôle/HUD et déclenchement des scripts. Ces tests nécessitent une sauvegarde de jeu liée à la scène. Les diagnostics console isolent le rendu ; ils ne prouvent pas le déclenchement normal. [Détails des scènes et QA](../../../../maps/custom-animations/SUIVI.md).

| ID | Zone | Action / résultat attendu |
|---|---|---|
| [x] C01 | AR1300, AR1304 | Dans chaque zone, pont-levis : F9 pour la prévisualisation d'ouverture, puis ouverture/fermeture native si possible. Jour et nuit ; aucune image flash, teinte raccordée à la carte, son et HUD. Projection Carte et rectangle vert acceptés avec v21 le 2026-12-19. |
| [ ] C02 | AR0204 | Résoudre le puzzle du pont (`BridgeOpen`) et observer tablier/son, caméra, blocage temporaire du déplacement, restitution HUD. |
| [ ] C03 | AR1504, AR1512, AR1514 | Mur et blocs piégés de Spellhold : fermeture et réouverture ; AR1512 via PPCRUS1, AR1514 via console si nécessaire ; bon plan de profondeur. |
| [ ] C04 | AR2100 | Déclenchement du scellement du puits de l'Ombreterre, caméra/HUD et fermeture sous les sprites. |
| [ ] C05 | AR2102 | Métamorphose d'Adalon ; fondu/transition au sprite humain, sous les autres sprites, puis dialogue. |
| [ ] C06 | AR2800 | GATE02 en jour puis nuit ; ouvrir/fermer, teinte de nuit cohérente (raccord approximatif accepté). Commandes ci-dessous. |
| [ ] C07 | AR2806 | Croissance des branches VINE et parasites (attente/mort), jour et nuit. Utiliser le test natif avec l'objet MISCB4, puis les globals pour isoler si nécessaire. |
| [ ] C08 | AR2900 | Yeux EYE01–05, pétrification et fermeture sous les sprites, raccords et fondus. |
| [ ] C09 | AR3017 | Briser la cloche de Carston, raccord à l'état brisé, pas de mauvais ordre de couche. Le léger contour déjà accepté reste une réserve connue. |
| [ ] C10 | AR3021 | Utiliser l'Huile rouge PLOT04B sur les capsules, ouverture EGG01/02 sous les sprites, libération naturelle. |
| [ ] C11 | AR0606 → AR0607 | Fin de l'illusion de Kalah : sauver juste avant le combat final. Vidéo ×2, fondus du groupe sur place, placement et reprise en AR0607. |
| [ ] C12 | AR0603 → AR0700 | Sortie du donjon : embuscade, incantation/Comète, effondrement, quatre assaillants sous fumée, reprise CUT01A ; inclure E09 si possible. |
| [ ] C13 | AR1607 → AR2300 | Naufrage Saemon : sauvegarde AR1600 avant dialogue, `StealShip=1`, `AsylumPlot=78` si déjà dans les conditions légitimes ; transition naturelle, écume, fondu final, arrivée AR2300. |
| [ ] C14 | AR2804 → AR2805 | Vidange du bassin : déclencher CUT55A en progression normale, tremblement, cadrage/fondus, raccord sans cadres noirs et son de cascade. |
| [ ] C15 | Films / audio | Une cinématique de film WBM, un écran avec sous-titres (INTRO15F/END15FPS/MELISSAN selon disponibilité), vérifier lecture, son et centrage. |

Commandes de diagnostic pont-levis : ouvrir la zone, placer la caméra sur le pont et appuyer F9 ; refaire pour la nuit et l'autre variante.

```lua
C:MoveToArea("AR1300")
C:MoveToArea("AR1304")
```

C06, grille de Suldanessellar (commandes déjà utilisées en QA) :

```lua
C:MoveToArea("AR2800")
C:Eval('MoveViewPoint([2520.1248],0)')
C:Eval('CloseDoor("Gate02")')
C:Eval('Unlock("Gate02")')
C:Eval('OpenDoor("Gate02")')
```

C07, branche-pont :

```lua
C:CreateItem("MISCB4",1)
C:Eval('MoveBetweenAreas("AR2806",[3736.308],2)',0)
C:SetGlobal("Vine1Open","GLOBAL",1)
C:SetGlobal("Vine2Open","GLOBAL",1)
C:SetGlobal("Vine3Open","GLOBAL",1)
C:SetGlobal("Vine4Open","GLOBAL",1)
```

Une commande de branche à la fois ; attendre le raccord de fin. Ne pas modifier les globals dans la sauvegarde de référence.

## 6. Cycle Steam, réparation et retrait (en dernier)

À réaliser après les essais visuels sur une copie de test ou une installation pouvant être restaurée. La mise à niveau r13 → r14 exige un état r13 distinct ; une installation r14 neuve ne valide pas cette transition.

| ID | Essai | Attendu |
|---|---|---|
| [ ] L01 | Charger une sauvegarde vanilla copiée sous r14, changer d'aire, enregistrer dans un nouveau slot, quitter puis recharger. | Sauvegarde compatible, aucune dépendance mystérieuse aux CRE témoins, pas de blocage. |
| [ ] L02 | Quitter le jeu, vérifier l'intégrité dans Steam, fermer Steam, lancer la réparation par l'installateur. | Réparation possible, journal accessible, barre/progression cohérentes, relance Steam normale. |
| [ ] L03 | Sur une copie r13 ×2, extraire r14 et effectuer la mise à niveau avec la sélection existante. | Aucune erreur WeiDU, composants 4200 et 4100 actualisés ; vérification d'un dragon, d'un sort et d'un décor après upgrade. |
| [ ] L04 | Désinstallation partielle : retirer un composant/animation de carte ; tester ensuite complétion de l'installation. | Sélection/état corrects, ressources partagées conservées si un autre propriétaire est encore présent ; affichage « Compléter l'installation » si partielle. |
| [ ] L05 | Désinstallation complète jusqu'au vanilla via `Uninstall-BG2HD-GUI.exe`. Puis lancement Steam, chargement de la sauvegarde test, nouvelle sauvegarde et rechargement. | Retour vanilla fonctionnel, aucun asset HD chargé, scripts et sauvegardes lisibles. Vérifier aussi retour avec EEex conservé si une copie indépendante est disponible. |

Contrôle facultatif de la compatibilité des slots créés :

```powershell
pwsh -NoProfile -File .\tools\Test-BG2HD-FutureSaveCompatibility.ps1 -SaveDirectory 'CHEMIN_DU_SLOT_TEST'
```

## Retour à l'assistant

Indiquer les IDs passés et les défauts constatés (`S04 : mini-golem OK`, `M07 : couture`, etc.). Garder les journaux `InfinityEngine-Enhancer.log`, `InfinityLoader-startup.log`, `setup-bg2hd.debug` et les captures Steam correspondantes. Les tests non déclenchés ou sans sauvegarde adaptée restent ouverts. Le statut de qualification sera mis à jour à partir des retours visuels et des logs, sans rouvrir la QA exhaustive des 331 sprites.
