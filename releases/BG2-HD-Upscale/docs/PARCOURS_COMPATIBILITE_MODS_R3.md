# Parcours ingame de compatibilité · BG2 HD 1.0.0 r3

État 2026-12-23 : parcours détaillé conçu ; [express automatisé](PARCOURS_COMPATIBILITE_EXPRESS_R3.md) validé sur r3 seule, avec six modules optionnels et 15 branches destructives (dont A01, A02, A04, A07a). [Reprise du pilote](REPRISE_AUTOMATISATION_COMPAT_R3.md) · [résultats vérifiés](RESULTATS_REFERENCE_COMPAT_R3.md) · [matrice des 31 mods](PLAN_COMPATIBILITE_MODS.md#liste-de-suivi-r3) · [rapport historique](../../../docs/COMPATIBILITE_MODS.md) · [qualification de référence des assets](historique/QUALIFICATION_BETA2_R14.md). Les branches propres aux mods restent à exécuter.

## 1. Stratégie et ordre

Objectif : reproduire les interactions entre les mods et le rendu HD, les scripts/cinématiques, le HUD, les transitions, la sauvegarde et l'installation WeiDU. Une batterie commune courte, puis les modules nécessaires à chaque mod. Sélection des composants indiquée en §5 ; les IDs désignent les versions examinées, à vérifier sur la version réellement téléchargée.

| Passe | Configuration | Parcours |
|---|---|---|
| T0 | BG2EE + EEex ; puis même base + r3 complète | B00–B06, équivalents stock des scènes A01–A07, témoins image/logs |
| T1 | Mod seul + EEex, puis même mod + r3 complète | B00, B01, B06 + modules §5 selon les composants installés |
| T2 | r3 avant mod, sur clone séparé | Seulement si remplacement de ressources, patch commun, autre ordre fréquent ou anomalie T1. BGGO, AI Denoised, UI, BSV, Cosmetic, UB en priorité |
| T3 | r3 avec sélections adaptées (carte, animation, atlas ou sprites) | Si T1/T2 révèlent un conflit ; déterminer la sélection compatible et ce que perd le joueur |
| T4 | Combinaison représentative | Fixpack → UB → quêtes/NPC → SR/IR → Ascension → SCS → Tweaks et UI compatible selon leurs readmes, EEex + r3 au rang qualifié. Activer les modules concernés ; résultat propre à cette combinaison |
| T5 | EET dédié | E01–E03 + B01–B06/A01–A03 côté BG2 ; aucune réutilisation de slots BG2EE ordinaires |

Variantes incompatibles à qualifier séparément : LeUI / Infinity UI++ ; SCS tactique / Tactics Remix tactique ([source auteur](https://www.morpheus-mart.com/tactics-remix)) ; BGGO / AI Denoised ; IWDification / packs IWD de SCS ou Talents (les TP2 les rendent mutuellement exclusifs) ; BSV avec SR/IR si le composant l'exige. Pour BP-BGT Worldmap, installer après les extensions de zones requises. Pour EET, suivre §6.

Optimisation : conserver une seule copie scratch réinitialisable par variante et un état `mod+EEex` restaurable. Éviter la réinstallation entre deux points de contrôle de la même configuration. Temps cible hors installation : B00/B01/B06 ~5–8 min, module court ~1–3 min, module avec dialogue/transition ~3–8 min ; première création des checkpoints longue, à amortir. Exécution en série, contrôles visuels sur captures et clips courts.

### Checkpoints à créer sur chaque configuration effective

| Slot logique | État attendu | Utilisation |
|---|---|---|
| `Q-DUNGEON` | Nouvelle SoA, intro terminée, PC + Imoen, `AR0602` | A01, A02 ; les mods d'introduction ont leur slot antérieur |
| `Q-PROM` | `AR0700` après CUT01/CUT01A, chapitre 2 si validé en jeu, cirque intact, 2 personnages | A03, B01, régions d'Athkatla |
| `Q-CIRCUS2` / `Q-CIRCUS6` | `AR0606` avant défaite de Kalah, groupe 2 / 6, dialogue initial terminé | A03 sous animation active et inactive |
| `Q-ARENA` | Groupe de test guerrier + mage/clerc, 2–6 membres, inventaire libre, zone dégagée `AR1100` | B02–B05 ; copies indépendantes pour chaque combat/effet persistant |
| `Q-SPELLHOLD` | `AR1514`, Bodhi présente, `AsylumPlot=40`, chasse non déclenchée | A04 |
| `Q-PRE-C6-BODHI` | Chapitre 6, Bodhi `c6bodhi` encore vivante ; cimetière non altéré par un essai | D06 |
| `Q-FRESH-TOB` / `Q-GROMNIR` | Début ToB naturel `AR4000` / `AR5002` avant combat, présentation de Mélissanne terminée | A07 |
| `Q-AMK` | ToB chapitre 9, Amkethran accessible, Sendai/Abazigal vivants | A08 |
| `Q-THRONE` | Entrée naturelle `AR6200`, avant première phase du combat final | A07 |
| `Q-SCENE-*` | Avant déclencheur natif de scène supplémentaire A05/A06, avec les acteurs, objets et variables de quête requis | Régressions sur demande des composants |

Créer le slot depuis la version modée définitive. Une ARE déjà enregistrée dans `BALDUR.SAV` peut conserver des acteurs, entrées et scripts anciens. Réutiliser les anciens profils uniquement comme référence ou si identité des ressources/STRREF et état de quête établis ; le ZIP de profils UB est sous `backups/compat-tests/2026-12-05-ub-v28/retained-evidence/test-profiles.zip`. Pas d'écriture sur les slots sources. Pour les mods d'équipement/sorts, le groupe Q-ARENA est préparé via création de personnage et progression de niveau réelles ; XP accélérée possible avec `C:SetCurrentXP(3000000)` sur la sélection, puis valider les montées de niveaux et remplir les livres de sorts dans l'UI. Mode Histoire utilisable pour certains scénarios de quête, difficulté réelle pour l'IA et RR.

## 2. Commandes et convention de preuve

Console : dans le `Baldur.lua` du profil isolé, `SetPrivateProfileString('Program Options','Debug Mode','1')`, puis `Ctrl+Espace`. Sélectionner tout le groupe pour `C:MoveToArea`; placer la souris à un endroit libre avant `C:CreateCreature`. Une instruction à la fois, console fermée et jeu dépausé entre les actions. `C:Eval` index 0 = Player1, index 1 = Player2. [Console EE / Eval](https://www.gibberlings3.net/forums/topic/37423-ee-how-to-editing-your-save-game-via-the-console/) · [actions IESDP](https://iesdp.bgforge.net/scripting/actions/bgeeactions).

Légende : **N** = événement natif via entrée, dialogue, mort ou action réellement jouée ; **D** = injection/diagnostic (rendu ou branche isolée) ; **S** = commande/identifiant provenant du jeu stock, des sondes historiques ou d'une source amont, à confirmer dans le jeu modé. Les commandes de ce document sont préparées, aucune validation d'exécution r3 n'est inférée.

```lua
-- Lecture, réutilisable en console EEex. Exécuter seulement si une partie est chargée.
local a=EEex_Area_GetVisible(); local p=EEex_Sprite_GetInPortrait(0); print(a.m_resref:get(),p.m_pos.x,p.m_pos.y)
print(EEex_GameState_GetGlobalInt("Chapter"))
print(EEex_Trigger_EvalConditionalStringAsAIBase('See([ENEMY])',EEex_Sprite_GetInPortrait(0)))
C:GetGlobal("TELEKA","GLOBAL")
-- Déplacement local de Player1 / caméra
C:Eval('JumpToPoint([1960.2144])',0)
C:Eval('MoveViewPoint([1960.2144],INSTANT)',0)
-- Temps et météo physique, dans une ARE extérieure qui supporte ces états
C:Eval('DayNight(NOON)',0)
C:Eval('DayNight(NIGHT)',0)
C:Eval('Weather(RAIN)',0)
C:Eval('Weather(NOWEATHER)',0)
```

Pour une arrivée précise multi-personnages, reprendre le modèle `LeaveAreaLUA` des sondes historiques. Exemple Q-PROM → cirque (position historique). Exécuter le bloc en une action ; attendre arrivée de tous les portraits.

```lua
local q,p=EEex_Action_QueueResponseStringOnAIBase,EEex_Sprite_GetInPortrait(0)
for i=2,6 do if EEex_Sprite_GetInPortrait(i-1) then q(('ActionOverride(Player%d,LeaveAreaLUA("AR0606","",[%d.520],S))'):format(i,440+(i-1)*12),p) end end
q('LeaveAreaLUA("AR0606","",[440.520],S)',p)
```

Variante historique si transfert direct échoue : `LeaveAreaLUAPanic` suivi de `LeaveAreaLUA` pour Player1, après mise en file des compagnons. Vérifier l'aire et la position **de chaque membre** avant de continuer. Ce bloc adapte les sondes d'origine ; il reste à exercer sur r3. Les commandes `C:MoveToArea` constituent l'alternative pour une téléportation générale sans coordonnées.

### Extension de l'automatisation existante

- Entrée d'un module : checkpoint, zone, membres, variables pré-événement, composants/version ; attendre le retour du HUD et la fin des dialogues/cinématiques. Les clones des essais précédents utilisaient des profils isolés sans Steam Cloud ; réserver le lancement Steam à la configuration réellement isolée et qualifiée pour celui-ci.
- Source d'API déjà employée en bêta : `EEex_AIBase_AddScriptingObjectUpdatedListener`, `EEex_Area_GetVisible`, `EEex_Sprite_GetInPortrait`, `EEex_Action_QueueResponseStringOnAIBase`, `EEex_Trigger_EvalConditionalStringAsAIBase`, `Infinity_GetClockTicks`. Sondes locales `backups/compat-tests/2026-12-{05,06}-*/**/*QA*lua` et `UB28-full-party-probe.lua` ; pilotage par fichier texte dans `Fixpack-QA-probe.lua`. Le callback `BG2HDOptions.sampleBetaLocation` utilisé en bêta a été retiré en finale ; choisir un callback EEex actif et indépendant des UI.
- Réutiliser le pilote Python/Lua décrit dans [REPRISE_AUTOMATISATION_COMPAT_R3.md](REPRISE_AUTOMATISATION_COMPAT_R3.md). Poll Python 180 ms, ordre émis une fois, accusé fondé sur l'état réel et les jetons d'action. Timeout = capture + logs + arrêt, reprise depuis checkpoint. Aucun reset automatique des globals de quête pour masquer un échec.
- Menus et dialogues par API native autant que possible, choix confirmé par état attendu. Passer les intros et conserver les scènes dont le rendu est testé. Le moteur peut continuer à rendre durant un dialogue : pas d'avance au seul chronomètre. L'apparition du bon acteur et ses premières actions doivent être observées avant un `Kill` forcé.
- Preuves : log `InfinityEngine-Enhancer.log`, `InfinityLoader-startup.log`, `WeiDU.log`, `SETUP-BG2HD.DEBUG`, capture/clip si anomalie, compteur d'images de la scène, résultat `OK` / `BUG` / `BLOQUÉ` / `NON DÉCLENCHÉ` / `NON TESTÉ`. Pour un mod qui change l'asset, comparer au même mod sans HD (fallback conforme acceptable si le rendu modé reste correct) ; pour l'asset stock inchangé, vérifier maintien HD. Le succès du rendu seul ne qualifie pas le déclenchement N.
- Resrefs stock principaux ci-dessous contrôlés en lecture dans `config://bg2ee_game_root/chitin.key` avec le lecteur `pipeline/scripts/build_graphics_inventory.py::KeyIndex` et les intitulés dans `lang/en_US/dialog.tlk`. Les fichiers spécifiques des mods proviennent des sources citées ; confirmation contre `override` puis KEY installée avant emploi.

## 3. Batterie commune courte

| ID | Action / commande | Résultat mesurable |
|---|---|---|
| B00 | Lancement Steam / InfinityLoader, sélecteur, intro, nouvelle partie, retour/chargement. Comparer mod+EEex puis +HD | Exécutable/EEex corrects, aucun script/UI manquant, intro audio/vidéo, HUD et contrôles accessibles |
| B01 | Dans Q-PROM, ouvrir menu Échap → options BG2 HD (ou EEex → BG2 HD), inventaire, fiche, livre arcanes/divin, journal, carte locale/monde, butin rapide, pause. Tester fenêtre 1600×900 puis 1024×768 et plein écran. Voir U01 | Pas de mauvais atlas, découpe, superposition bloquante ou erreur Lua ; valeurs des options persistantes après redémarrage |
| B02 | Q-ARENA : `C:CreateItem` de groupe d'objets ci-dessous. Équiper, attaquer, changer de main, déposer/ramasser, quitter/recharger | Silhouette, palette, 2 mains, superpositions, 30 i/s si HD actif ; icônes et resrefs réellement attendus, objets au sol et contours |
| B03 | Q-ARENA : sorts de la batterie ci-dessous sur cibles vivantes et à distance ; recharger entre familles | Effets persistants attachés, vol, impact, rebond, transparence, pas de flash stock tardif ni double son ; état du sort vérifié dans journal/effets |
| B04 | Q-ARENA : `C:CreateCreature("OGRE01")`, `C:CreateCreature("DEMBAL02")`, `C:CreateCreature("DRAGSILV")` séparément ; mouvement/attaque/mort | Sprite composite ou multi-parties, couches, ombres cohérentes ; 30 i/s quand prévu ; aucun artefact/plantage |
| B05 | Cartes sélectionnées G01 : téléportation, zoom, caméra, eau, météo, carte locale/monde. Retour `AR0700` | Arrivée complète du groupe, temps d'ouverture, tuiles/occlusion/éclairage cohérents, ressources modées visibles si présentes |
| B06 | Nouveau slot, quitter complètement, relancer et charger. Si conflit d'installation : retirer uniquement BG2 HD sur le clone, conserver EEex/mods, recharger le slot, vérifier ressources et journal WeiDU | État quête, équipement, scripts, dialogues et HUD stables ; mod conservé. Pour l'essai de sauvegarde BG2 HD, outil existant `tools/Test-BG2HD-FutureSaveCompatibility.ps1 -SaveDirectory '<slot>'` |

B02 · guerrier avec inventaire libre ; commande par lot possible, puis actions UI d'équipement.

```lua
for _,r in ipairs({"LEAT01","CHAN01","PLAT01","HELM01","SHLD01","SW1H01","SW2H01","SW1H51","AX1H13"}) do C:CreateItem(r,1) end
C:CreateItem("BOW01",1)
C:CreateItem("AROW04",20)
C:CreateItem("XBOW01",1)
C:CreateItem("BOLT03",20)
```

Séquence : épée à une main + bouclier → épée à deux mains → deux armes → arc/arbalète → inventaire et sol. Utiliser une classe autorisant l'arme. Identifier les objets si nécessaire. Pour les objets à charges, quantité/charges selon l'ITM et vérifier le compteur. Les sorts/projectiles d'équipement doivent provenir d'une attaque effective.

B03 · sorts stock ; lancer depuis PC mage/clerc ou utiliser les commandes `ForceSpellRES` sur un acteur stable. `Player2` présent et distant ; recharger après effet persistant, dégât ou dissipation. Les sorts au sol peuvent être lancés manuellement à la position voulue. Ne pas utiliser `ApplySpellRES` pour prouver un projectile : il applique directement les effets.

```lua
C:Eval('ForceSpellRES("SPWI408",Player1)',0) -- peau de pierre
C:Eval('ForceSpellRES("SPWI112",Player2)',0) -- projectile magique
C:Eval('ForceSpellRES("SPWI215",Player2)',0) -- toile
C:Eval('ForceSpellRES("SPWI304",Player2)',0) -- boule de feu
C:Eval('ForceSpellRES("SPWI211",Player2)',0) -- flèche acide
C:Eval('ForceSpellRES("SPWI313",Player2)',0) -- piège à crâne : approcher une cible hostile ensuite
C:Eval('ForceSpellRES("SPPR503",Player2)',0) -- colonne de feu
```

Pour chaîne d'éclairs, créer trois `OGRE01` espacés, attendre hostilité et lancer `C:Eval('ForceSpellRES("SPWI615",NearestEnemyOf(Myself))',0)`. Si le `ForceSpellRES` échoue (cible, portée, silence, protection, script), relancer le sort réellement via le livre de sorts après rechargement. Piège temporel `SPCL912` : capacité native du voleur haut niveau, faire réellement pénétrer un ennemi dans le piège. [Batterie de référence](historique/QUALIFICATION_BETA2_R14.md#3-objets-au-sol-sorts-projectiles).

## 4. Branches principales du parcours

### A01–A04 · Donjon, ville, cirque et Spellhold

| ID | Précondition / commandes | Déroulement N et assertions |
|---|---|---|
| A01 | Q-DUNGEON. `C:Eval('JumpToPoint([1960.2144])',0)` ; `C:Eval('JumpToPoint([1972.2144])',1)` ; caméra `[1960.2144]` | Duergars attaquent Imoen/PC ; laisser ≥10 s et relever sorts, attaques et rendu. SCS : choisir Tactique dans son menu, `DMWW_genai_difficulty=3` sur v35.21, vérifier après reprise. |
| A02 | Q-DUNGEON, tous sélectionnés ; `C:MoveToArea("AR0603")`, puis `C:Eval('JumpToPoint([3260.1448])',0)` et autres membres proches (coordonnées sonde Fixpack). Pour déplacement groupé précis, adapter AR0606 du §2 à `AR0603,3260,1448` | Cliquer sortie réelle. `TELE0700` → `CUT01` sur `AR0700` → `CUT01A`, Comète/effondrement/fumée, enlèvement d'Imoen, dialogue de Ler, retour du contrôle. Créer Q-PROM. Le téléport direct `AR0700` est le diagnostic D terrain. |
| A03 | Q-PROM → Q-CIRCUS2/6 par transfert §2 ; attendre placement et dialogue, vérifier combat. `C:Eval('ActionOverride("KalahIllusion",Kill(Myself))',0)` seulement après apparition/hostilité | Laisser le script du jeu lancer `CUT86A`, 158 images sur témoin historique, arrivée réelle `AR0607`, `TELEKA=1`, `CIRCUSENDED>0` après dialogues. Recruter Aerie (remplacer un compagnon dans Q-CIRCUS6), sortie native vers `AR0700`. UB : Myara et journal, `U!KGIRLSPAWN=1`. Rejouer depuis checkpoint avec `EnableCustomAnimationAR0606=false`, à 2 puis 6 si UB/le mod touche HUD/recrutement ; réactiver ensuite. Aucun ordre avant la fin des dialogues. |
| A04 | Q-SPELLHOLD. Confirmer `C:GetGlobal("AsylumPlot","GLOBAL")` = 40, acteur Bodhi présent dans `AR1514`, approche et dialogue réels. Après dialogue, `C:MoveToArea("AR1504")`. D si besoin, `C:SetGlobal("1504TrapStop","GLOBAL",0)` sur reprise jetable | UB : `J#BodhiUltimatum=1`, `AsylumPlot=41`, timer BodhiHunts armé ; mur `Wall01`/`TRAP01`, au moins une fermeture + réouverture, déplacement, apparition et sortie par `AR1510`. Si Kalah ou chasse n'a pas démarré, conserver le résultat NON DÉCLENCHÉ. |

Diagnostics D après reprise du slot : `C:Eval('CloseDoor("Wall01")',0)` / `C:Eval('OpenDoor("Wall01")',0)` en `AR1504`, attendre la fin d'un clip entre deux actions. Pour cinématique directe uniquement sur checkpoint compatible : `C:Eval('StartCutSceneMode()',0)` puis `C:Eval('StartCutScene("CUT86A")',0)` à documenter comme D si employé ; le décès naturel de Kalah est le chemin prioritaire A03.

### A05–A06 · Autres scènes SoA, Tour de Garde

Brancher selon le recouvrement réel des scripts/ARE/WED par le mod. Les scènes non recouvertes servent une fois dans T0. Sources des déclencheurs : [scènes validées](../../../maps/custom-animations/SUIVI.md) · [contrats/commandes](historique/QUALIFICATION_BETA2_R14.md#5-animations-personnalisées-ponts-et-cinématiques).

| ID | Zone / commandes préparées (D si injection) | Événement N / contrôle |
|---|---|---|
| A05a | `C:MoveToArea("AR0204")` ; `C:GetGlobal("BridgeOpen","AR0204")` ; D sur slot intact `C:SetGlobal("BridgeOpen","AR0204",1)` | Résoudre l'énigme du pont depuis Q-SCENE ; script `AR0204` change `Bridge01`, son, blocage temporaire/retour de circulation |
| A05b | `C:MoveToArea("AR1300")` puis `AR1304` sur checkpoint distinct ; `C:Eval('DayNight(NIGHT)',0)` ; D `C:Eval('OpenDoor("Bridge01")',0)` puis `C:Eval('CloseDoor("Bridge01")',0)` | Ouvrir/fermer pont-levis avec mécanisme réel, jour/nuit. `GLOBALBridgeOpen` (AR1300) et `KeepPlot`/Roenall (AR1304) ; le script peut rétablir l'état de quête, F9 aperçu D si disponible. Jonctions et lumière sur les deux variantes |
| A05c | `C:MoveToArea("AR2100")`, checkpoint combat du Balor `udbalor`, `EarQ1=1` ; D `C:Eval('ActionOverride("udbalor",Kill(Myself))',0)` après attaque. Puis checkpoint `AR2102` ; lire `C:GetGlobal("PlayerLooksLikeDrow","GLOBAL")` et `C:GetGlobal("changed","AR2102")` | Scellement du puits : `EarQ1=2`, `Door03`/`DemonPit`. Adalon : dialogue natif, transformation, `PlayerLooksLikeDrow=1`, `changed@AR2102=1` ; D seulement sur reprise avant dialogue, avec Adalon réelle présente : `C:SetGlobal("PlayerLooksLikeDrow","GLOBAL",1)` (force la branche du script) |
| A05d | `C:MoveToArea("AR1600")`, `C:GetGlobal("StealShip","GLOBAL")`, `C:GetGlobal("AsylumPlot","GLOBAL")` | Q-SCENE pré-Saemon, `StealShip=1`, `AsylumPlot=78` si situation légitime. Accepter le départ par dialogue, `AR1607` CUT41R → `AR2300`, naufrage, son, fondu, reprise |
| A05e | `C:MoveToArea("AR2800")` ; `C:Eval('MoveViewPoint([2520.1248],0)',0)` ; `C:Eval('CloseDoor("Gate02")',0)` ; `C:Eval('Unlock("Gate02")',0)` ; `C:Eval('OpenDoor("Gate02")',0)` | D fermeture/ouverture grille GATE02 avec état final correct. N par mécanisme de quête sur Q-SCENE. Nuit et jour, attendre fin d'animation |
| A05f | `C:MoveToArea("AR2804")` ou Q-SCENE pré-bassin ; D sur bassin intact `C:SetGlobal("StopWaterfall","GLOBAL",2)` | Le script AR2804 passe `StopWaterfall=3` et lance CUT55A vers AR2805. Secousse, caméra, son, raccord final. Déclenchement N par mécanisme de quête sans setter |
| A05g | `C:MoveToArea("AR2806")` ; `C:CreateItem("MISCB4",1)` ; `C:Eval('JumpToPoint([3736.308])',0)` ; D `C:SetGlobal("Vine1Open","GLOBAL",1)` puis `Vine2Open`/3/4 individuellement ; `C:SetGlobal("Parasite1","GLOBAL",3)` pour D mort parasite (2/3 idem, recharge par cas) | Branches N via noix et parasites ; chaque branche et mort parasite, jour/nuit, sprites et occlusion. Recharger entre états D |
| A05h | `C:MoveToArea("AR2900")` depuis checkpoint Enfer ; D `C:Eval('CloseDoor("Eye01")',0)` puis `Eye02` à `Eye05` par cas ; relever `TearEye1` à `TearEye5` | Épreuves/cinématiques natives, yeux et pétrification sous sprites. Pour D, le script stock réouvre les yeux à `TearEye*=0` ; utiliser un checkpoint après épreuve appropriée pour garder l'état demandé |
| A06a | `C:MoveToArea("AR3017")` ; `C:CreateItem("PLOT04D",1)` | Cliquer cloche Carston intacte puis choisir six coups ; `BellJar=1` → `CUT210A` → `Glass01`, débris et retour HUD. [Contrat local](../../../maps/AR3017/README.md) |
| A06b | `C:MoveToArea("AR3021")` ; `C:CreateItem("PLOT04B",1)` | Utiliser l'Huile rouge sur les capsules, ouverture EGG01/02, libération réelle et reprise du combat |

Sources complémentaires des commandes D A05 : BCS stock `AR0204, AR1300, AR1304, AR2100, AR2102, AR2804, AR2806, AR2900`, lus depuis la KEY locale. Confirmer le même contrat dans les BCS effectifs d'une configuration modée avant d'injecter les variables.

### A07–A08 · ToB et combat final

**A07a Illasera** : nouvelle partie ToB Q-FRESH-TOB, `AR4000`. Dialogue des esprits puis entrée native d'Illasera, équipe hostile. Attendre ≥7 s de combat et relever les sorts. Pour accélérer la victoire, émettre une ligne pour chaque acteur réellement présent (Ascension 2.1.0, [sonde historique](../../../docs/COMPATIBILITE_MODS.md#ascension-v210-avec-sword-coast-stratagems-v3521)).

```lua
C:Eval('ActionOverride("Illasera",Kill(Myself))',0)
C:Eval('ActionOverride("zilmag01",Kill(Myself))',0)
C:Eval('ActionOverride("zilarc01",Kill(Myself))',0)
C:Eval('ActionOverride("zilfgt01",Kill(Myself))',0)
C:Eval('ActionOverride("zilfgt02",Kill(Myself))',0)
C:GetGlobal("SPRITE_IS_DEADillasera","GLOBAL")
```

Attendre le délai `DREAMSOLARTIMER`, passage natif `AR4500`, dialogue Solaire et Sarevok terminé. Aucune téléportation avant sortie complète du mode cinématique. Observer animations de décor et HUD rétabli.

**A07b Gromnir** : entrer à Saradush `AR5000` via la progression ToB ; faire introductions, puis palais. Sur reprise Q-GROMNIR uniquement, téléport `AR5002` et `C:Eval('JumpToPoint([570.690])',0)` possible pour le diagnostic. Dialogue/combat naturel, laisser ≥15 s, puis `C:Eval('ActionOverride("Gromnir",Kill(Myself))',0)` si besoin. Attendu : `SPRITE_IS_DEADGromnir=1`, `AddXP@AR5002=1`, `DEATHOFGROMNIR=1`, `MEL01GROMNIRDEATH=1`, dialogue Mélissanne, `MELISSANYAGAKILLJOB=1`, carte monde mise à jour. D uniquement si la présentation est terminée mais l'hostilité ne démarre pas : `C:Eval('ActionOverride("Gromnir",Enemy())',0)` (ancienne sonde fait aussi `ramaz`, `karun`).

**A07c finale Ascension** : Q-THRONE, progression naturelle par `AR4500` → `AR6200`. Références amont `FINIREN`, `FINBODH`, `FINSOLAR`, `FINSOLA2`, `FINSOLA3`, `FinalFight` local AR6200 ; lire `C:GetGlobal("FinalFight","AR6200")` et `C:GetGlobal("FIN_irenicus_fight_over","AR6200")` à chaque phase. Pour accélérer les ennemis présents après combat, `C:Eval('ActionOverride("finiren",Kill(Myself))',0)`, etc. seulement s'ils doivent être ennemis dans la branche choisie (Bodhi/Balthazar éventuellement alliés). Laisser scripts faire transitions, réservoirs/pools, démons, Mélissanne (`finmel2`), fin et épilogues. En phase ultérieure, exercer attaques/effets du groupe, ne pas forcer aveuglément `FinalFight=6` ou la mort de Mélissanne avant que le script la rende vulnérable. [Source du gestionnaire de phases](https://github.com/Gibberlings3/Ascension/blob/master/ascension/ascensionmain/baf/plot/AR6200.baf).

**A08 Wheels of Prophecy** : Q-AMK, `C:MoveToArea("AR5500")`, laisser le garde/cité engager la branche ; accéder par une option réelle avant la mort de Sendai/Abazigal, notamment dialogues des contrebandiers (`AR5504`) et monastère (`AR5505`). Diagnostics de localisation : `C:MoveToArea("AR5504")`, `C:MoveToArea("AR5505")` depuis leurs checkpoints. Lire `C:GetGlobal("DMWWSmugglerStatus","GLOBAL")`, `C:GetGlobal("DMWWOpenedMonastery","GLOBAL")`, `C:GetGlobal("DMWWBalthFirst","GLOBAL")`. Pour la rencontre anticipée non hostile, `DMWWBalthFirst=1` après départ et retour vivant hors du monastère ; vérifier une seconde entrée et retour poche planaire. Variante combat si composant Ascension installé en combinaison séparée. [Scripts Amkethran](https://github.com/Gibberlings3/WheelsOfProphecy/tree/master/wheels/amkethran) · [dialogue Balthazar](https://github.com/Gibberlings3/WheelsOfProphecy/blob/master/wheels/dialogues/balthadd.d).

### G01 · Graphismes de cartes modées

Plan court : enchaîner les cartes ci-dessous dans T0 puis comparer, avec reprise d'un checkpoint quand un état natif est nécessaire. Même échelle, coordonnées de caméra consignées dans témoin, capture jour/nuit/effet réel.

| Zone et commandes | Cible |
|---|---|
| `C:MoveToArea("AR0700")` / `AR0300` / `AR1000` ; DayNight NOON/NIGHT, Weather RAIN/NOWEATHER | Quartiers, éclairage, portes, fenêtres, occlusion, WMP et eau/pluie ; comparer mods de décors |
| `C:MoveToArea("AR1300")`, `AR1304` ; A05b | Exemple de ressources nocturnes modées explicitement fournies par BGGO pour AR1300 ; pont et tuiles HD compatibles ou fallback correctement identifié |
| `C:MoveToArea("AR0603")` / `AR1600` / `AR0204` | Eau, bords, alpha des overlays, jointures, textures secondaires, animations sur tuiles remplacées |
| `C:MoveToArea("AR0413")` / `AR0408` / `AR0703` | Carte locale et retour terrain ; jets d'Ilmater, régression tuiles noires |
| `C:MoveToArea("AR0700")` puis zone réellement nouvelle du mod (D01–D05) | HD stock → ressources propres mod → retour HD stock, pas de substitution au mauvais resref ni carry-over d'une carte précédente |

Pour BGGO/AI Denoised : confronter les zones réellement remplacées à la liste du TP2/override, établir ARE/WED/TIS/PVRZ/LM/SR/HT actifs. Deux ordres si installation possible. Comparer au mod seul : état jour/nuit, portes ouvertes/fermées, carte locale (MOS), collision, matériaux; identifier composant local HD à désactiver si recouvrement incompatible. [BGGO](https://github.com/SpellholdStudios/BGGOEET) · [AI Denoised](https://github.com/WillScarlettOhara/BG2EE_AI_Denoised_Areas).

### U01–U03 · Interface, équipement et magie modés

| ID | Parcours | Assertion |
|---|---|---|
| U01 | B01 puis A03 ; nouveau personnage (sélection portrait, classe), sélection/désélection, options moteur via accès réel ; basculer HUD/atlas 100/110/120/125 sur clone si conflit ; Kalah active/inactive | UI.MENU/Lua effectifs, affichage correct, contrôles, dialogues à choix et fin de cinématique, état persistant. LeUI/Infinity UI++ indépendants |
| U02 | B02 ; pour Tweaks historiques, casque invisible sur avatar mais équipé, Imoen mage, mouvement changé, variante épée bâtarde via aptitude/objet selon composant #2020, bouclier présent mais rangé en mode 2 mains. Pour IR/Cosmetic, équipements ci-dessous | Diff d'icône, paperdoll, couleurs de l'arme, palette, effet à l'impact, projectile et reflet préservés |
| U03 | Mage/cleric haut niveau réel : ouvrir menu Bubb, chercher projectile magique (FR/EN), choisir, cibler, annuler puis lancer ; aptitude de séquenceur/contingence si présente (`SPWI420`, `SPWI809`, `SPWI908`). Répéter après changement de portrait, pause et rechargement. Pour ToF : nouvelle partie avec sous-race, kit, feat, passer un niveau et sélectionner HLA, vérifier livre et icônes | Barres/raccourcis, sorts disponibles, description et ciblage cohérents ; le menu natif déclenche effectivement B03 ; aucune erreur Lua ni actionbar bloquée |

Objets ciblés U02 : IR/Cosmetic modifient ces ressources stock (cf. [IR](https://github.com/Gibberlings3/ItemRevisions) et [Cosmetic TP2](https://github.com/DaerosTrollkiller/EE_Cosmetic_Item_Enhancement/blob/master/ee_cosmetic_enhancements/ee_cosmetic_enhancements.tp2)).

```lua
for _,r in ipairs({"SW1H51","SW1H63","SW1H60","AX1H12","AX1H13","BLUN22","SHLD24","CLCK26"}) do C:CreateItem(r,1) end
C:CreateItem("AROW04",20)
C:CreateItem("BOLT03",20)
```

Équiper une arme à la fois, observer main/ombre/flash contre un OGRE01 ; attaquer avec projectiles acid/électrique, tester avec et sans bouclier de réflexion `SHLD24` et cape `CLCK26` (la règle exacte change selon mod). Une cible amie peut s'équiper du bouclier sur slot jetable. Lire le log de combat pour la réflexion/impact ; comparer avec les mêmes composants sans HD. Ne pas utiliser `Kill` pour qualifier l'effet d'impact.

**U04 protections SR/BSV/Cosmetic** : PC mage + lanceur secondaire, recharger entre chaque protection ; lancer réellement sur Player1, caméra centrée et en mouvement. Sources [SR](https://github.com/Gibberlings3/SpellRevisions) · [Better Spell Visuals](https://github.com/subtledoctor/Better-Spell-Visuals) · [description Cosmetic](https://forums.beamdog.com/discussion/80271/mod-enhanced-edition-cosmetic-enhancements-v1-0-2-released).

```lua
C:Eval('ForceSpellRES("SPWI318",Player1)',0) -- déviation mineure
C:Eval('ForceSpellRES("SPWI406",Player1)',0) -- globe mineur
C:Eval('ForceSpellRES("SPWI602",Player1)',0) -- globe majeur
C:Eval('ForceSpellRES("SPWI618",Player1)',0) -- déviation
C:Eval('ForceSpellRES("SPWI701",Player1)',0) -- renvoi
C:Eval('ForceSpellRES("SPWI902",Player1)',0) -- piège à sorts
C:Eval('ForceSpellRES("SPPR613",Player1)',0) -- miroir physique
```

Après chaque protection, faire `C:Eval('ForceSpellRES("SPWI112",Player1)',1)` puis, si applicable, `C:Eval('ForceSpellRES("SPWI513",Player1)',1)` ou antimagie réellement appropriée selon la description modée. Observer arrivée, absorption/renvoi/dissipation et disparition des visuels. Pour SR/BSV collecter les ressources du set installé (SPL/VVC/BAM/PRO/EFF), donc pas d'attente imposée d'un effet stock si le mod l'a remplacé.

**U05 sorts importés IWDification/ToF/aTweaks** : IWDification #10 (incantations), #30/40 (arcane/divin), #70/90 (formes), #130 (mort élémentaire), selon TP2 courant. Refaire B03 avec animation de casting IWD, lancer nouvel arcane/soin/divin/zone. Les n° SPL de `ADD_SPELL` dépendent des composants ; utiliser les symboles (vérifier leur présence dans `SPELL.IDS`) ou résoudre leur valeur en resref. [IDS IWD source](https://github.com/Gibberlings3/IWDification/blob/master/iwdification/iwdspells/data/iwdee_spell.ids).

```lua
C:Eval('ForceSpell(Player2,WIZARD_ICELANCE)',0)
C:Eval('ForceSpell(Player2,WIZARD_SNILLOCS_SNOWBALL_SWARM)',0)
C:Eval('ForceSpell(Player2,WIZARD_SHROUD_OF_FLAME)',0)
C:Eval('ForceSpell(Player1,CLERIC_ENTROPY_SHIELD)',0)
C:Eval('ForceSpell(Player1,CLERIC_STATIC_CHARGE)',0)
C:Eval('ForceSpellRES("SPWI416",Player1)',0) -- Polymorph Self. Sélectionner forme nouvelle dans l'UI
C:Eval('ForceSpellRES("SPWI620",Player2)',0) -- élémentaire feu, cibler une position libre
```

Pour changer de forme sans contourner le mécanisme de mod : aptitude réellement distribuée dans l'UI, marcher/attaquer, revenir forme initiale ; refaire inventaire. Pour aTweaks #150 ou #152 (alternatives), #155/#156, #160, #190, #300 ou #322/323/324 et #310 selon disponibilité : `C:CreateCreature("DEMBAL02")`, `C:CreateCreature("DEMGLA01")`, `C:CreateCreature("SKELWA01")`, `C:CreateCreature("MINDFL01")` un à un et dans un espace libre ; démon/élémentaire réellement invoqué via `SPWI807` (Summon Fiend) ou `SPWI905` (Gate), protéger les alliés si nécessaire, attendre gating et animation de mort. [TP2 aTweaks](https://github.com/FredrikLindgren/aTweaks/blob/master/atweaks/setup-atweaks.tp2). Tester vitesse du visuel d'invocation, contrôle, palette et durée selon mod.

## 5. Parcours des contenus spécifiques et matrice par mod

### D01 · Southern Edge

Q-PROM → carte monde du chapitre 2 ; utiliser la destination Southern Edge. `C:MoveToArea("L#ND01")` (D si accès absent). Entrer/sortir d'une boutique ou auberge, dialoguer avec Amaretto et prendre une quête, marcher vers la sortie réelle et revenir `AR0700`. Comparer cartes WMP, marqueurs, temps de voyage, zoom, jour/nuit si ARE le permet, nouvel intérieur, dialogue/journal et sauvegarde. [Source du resref et liens de trajet](https://forums.beamdog.com/discussion/62845/mod-athkatlan-grounds-southern-edge/p2).

### D02 · Kelsey

Depuis Q-PROM sans visite d'AR1000 : `C:MoveToArea("AR1000")`, laisser le script créer l'acteur, `C:Eval('JumpToPoint([1982.1982])',0)` puis dialogue/recrutement normal avec place libre. Vérifier `C:GetGlobal("J#KelseyExists","AR1000")` = 1 et une seule instance. Variantes d'XP d'après le BAF : ≤400 000 `J#Klsy09`, ≤800 000 `J#Klsy11`, ≤1 200 000 `J#Klsy12`, au-delà `J#Klsy13`. `C:CreateCreature("J#Klsy09")` possible sur slot D uniquement si aucun Kelsey existant. Vérifier portrait, voix/équipement propre, Sorcier et liste de sorts, B03 via Kelsey, sauvegarder, changer de carte et recharger. [BAF de création](https://github.com/Pocket-Plane-Group/Kelsey/blob/master/kelsey/baf/j%23ar1000.baf).

### D03 · Tales of the Deep Gardens

Q-PROM / groupe ≥niveau 13, `C:MoveToArea("AR1000")` ; parler au mage mystérieux près de la fontaine du parc, répondre « sirène » et accepter le défi. Parcours normal : `AR0400` (mendiant au sud-ouest), tombes profondes depuis `AR0800` (squelette), `AR0900` (prêtre encapuchonné et attente réelle), `AR0509` (Barney, Cinq Flacons). Pour accélérer uniquement la collecte après avoir engagé le dialogue initial :

```lua
for _,r in ipairs({"DGxQ1","DGxQ2","DGxQ3","DGxQ4"}) do C:CreateItem(r,1) end
C:MoveToArea("AR1000")
```

Parler de nouveau au mage : emprisonnement/transport natif vers les jardins. Entrer dans une grotte de couleur, prendre une récompense/objet, ouvrir magasin, combat magique, retour de grotte et de carte ; `C:MoveToArea("ARLDV1")` = visite D si contenu effectivement installé. `C:GetGlobal("DeepGardenTasks","GLOBAL")` ; le dialogue et les acquisitions sans injection restent à vérifier si collecte accélérée. [Guide avec resrefs d'objets](https://baldur.cob-bg.pl/totdg/solucja-totdg) · [confirmation ARLDV1 et global par auteur](https://forums.beamdog.com/discussion/64868/mod-tales-of-the-deep-gardens/p2).

### D04 · Trials of the Luremaster

Q-ARENA avant visite de l'auberge, groupe niveau ≥11 (ou mode Histoire si parcours quête), `C:MoveToArea("AR1105")` ; parler à Hobart Stubbletoes, accepter le défi. Autres départs `AR5003`/`AR5501` depuis profils ToB distincts. Vérifier `C:GetGlobal("ID#Master_Quest","GLOBAL")` (1 au transport), `ID#Master_Quest_Location=1` pour SoA ou 3 pour ToB, `cyHobTl1` → `ID9700`, `cyHobTl2`, arrivée du groupe autour de `(1446,1088)` puis retour du contrôle. `ID9700_visited=1`, dialogue Hobart puis départ `cyHobLve`, `HOBART_TALK@ID9700=1`, `ID#Master_Quest=2`, porte `ID9700_DOOR3` animée. `C:MoveToArea("ID9700")` = D ; `ID9701` à `ID9718` existent dans les sources.

- Cour `ID9700` : duel harpies/wyvernes si déclenché, lire `C:GetGlobal("HARPY_WYVERN_DUEL","ID9700")` ; 2 ou 3 après défaite du groupe adverse concerné. Observer vol/combat multi-parties.
- Intérieur par porte réelle, fog/tuiles, piège, sauvegarde/rechargement. D `C:MoveToArea("ID9717")` sur checkpoint de quête compatible : `ID9717_visited=1`, `ID9717_SPAWNED=1`, combat troll/beholder. Tuer le troll via dégâts puis feu/acide, laisser animation et disparition réelles. En combinaison SR, son correctif Dispel Magic avant TotLM ; arcane IWD importé une seule fois.
- Q-SCENE avant finale : dialogue du Luremaster, transitions de `ID#Master_Quest` jusqu'à 6 et `duLurBye` ; utiliser l'anneau du dénouement réellement obtenu (`RINGLUR` source) pour retour natif à l'auberge de départ, même groupe ; sauvegarde/rechargement. La création D `C:CreateItem("RINGLUR",1)` ne prouve pas l'achèvement de la quête.

[Readme](https://argent77.github.io/A7-TotLM-BG2EE/index.html) · [dialogue Hobart](https://github.com/Argent77/A7-TotLM-BG2EE/blob/master/A7-TotLM-BG2EE/dlg/dhobart.d) · [transport](https://github.com/Argent77/A7-TotLM-BG2EE/blob/master/A7-TotLM-BG2EE/bcs/cyhobtl1.baf) · [cour](https://github.com/Argent77/A7-TotLM-BG2EE/blob/master/A7-TotLM-BG2EE/bcs/id9700.baf) · [dialogue final](https://github.com/Argent77/A7-TotLM-BG2EE/blob/master/A7-TotLM-BG2EE/dlg/dlure.d).

### D05 · Dark Tidings

Q-PROM, `C:MoveToArea("AR0314")` (Sea's Bounty étage), `C:Eval('JumpToPoint([405.526])',0)`. Thalass `AC#DTVY1` doit apparaître par script avec `AC#DT_Plot=1`. Accepter : `C:GetGlobal("AC#DT_Accept","GLOBAL")` = 1, île révélée. Aller aux quais `C:MoveToArea("AR0300")` ; `C:Eval('DayNight(NOON)',0)` ; rapprocher ensemble vers `[4328.3039]`, parler aux marins présents, accepter départ. `AC#DTCT1` est le cutscene natif, fondu et groupe à `ACDT01`, `AC#DT_Accept=3`, `AC#DT_Ambush=1`. Laisser dialogues/cutscene suivants. D visite directe `C:MoveToArea("ACDT01")` ; autres ARE sources `ACDT10`–`ACDT15`, `18`–`22`, `ACDT30`, `ACDT41` (prendre les destinations depuis le cheminement natif ou le WMP, aucune transition de quête supposée au seul téléport). Tester la mer, phare/intérieur, combat, créature modée, équipement/projectile du mod et retour par sa sortie réelle. [Source spawn](https://github.com/AciferBG/Dark-Tidings/blob/main/Tidings/scripts/_ar0314.baf) · [dialogues](https://github.com/AciferBG/Dark-Tidings/blob/main/Tidings/dlg/dialogues/Quest_start.d) · [cutscene du départ](https://github.com/AciferBG/Dark-Tidings/blob/main/Tidings/scripts/scripts_compile/AC%23DTCT1.baf).

### D06 · Rogue Rebalancing

Composants 7 (objets) + 11 (Chosen of Cyric) et tables thief/bard selon sélection. Q-PRE-C6-BODHI, difficulté ≥ normale, vaincre Bodhi réelle (D accélération dans la scène : `C:Eval('ActionOverride("c6bodhi",Kill(Myself))',0)` seulement si acteur confirmé et quête prête). Aller `C:MoveToArea("AR0800")`, attendre `RR#CGRAV=1` (script `RR#CTRIG@AR0800=0`, Bodhi morte). Cliquer/faire marcher au secteur de sortie graveyard `[1827.2144]` ou `[1023.31]`, caméra et déplacement près du premier : `C:Eval('MoveViewPoint([1827.2144],INSTANT)',0)`, `C:Eval('MoveToPoint([1827.2144])',0)` (si région exige clic, cliquer). Le trigger natif lance fondu → `RR#001` et `RR#CAMB0`, `RR#CTRIG=1`, `RR#CAMB=1`. Dialogue des adversaires (choisir combat dans slot), combattre puis sauvegarder et reprendre/sortir. `C:MoveToArea("RR#001")` = D terrain seulement. Tester `RR#...` objets/aptitudes réellement distribués via inventaire et B02. [TP2, coordonnées des triggers](https://github.com/FredrikLindgren/rr/blob/master/rr/setup-rr.tp2) · [BAF de la tombe](https://github.com/FredrikLindgren/rr/blob/master/rr/rr_cyric/compile/ar0800.baf).

Point d'installation r3 à contrôler : WeiDU 251 est concerné par un problème avec l'ancien Detectable Spells de RR 4.92, susceptible de produire des entrées invalides dans `STATS.IDS` et de faire échouer la compilation des mods suivants. Lire ce fichier avant/après et les erreurs WeiDU ; établir le statut avec la version réellement épinglée. [WeiDU #361](https://github.com/WeiDUorg/weidu/issues/361).

### D07 · Quest Pack

Q-PROM → `C:MoveToArea("AR0406")`, `C:Eval('JumpToPoint([1336.1934])',0)` : le script du pack peut faire apparaître `D0Lender`, `D0Boy`, `D0Drunk` à leurs points et règle `D0Spawn@AR0406=1`. Dialogue du prêteur et de l'enfant, combat/choix, journal, sortie. Composant améliorations créatures/zones : A01, `AR1008`, `AR1800` si ces fichiers sont effectivement patchés, `AR1402` combat ; nouveau donjon liche `C:MoveToArea("D0AR01")` en D si le composant correspondant est installé ; ouverture des portes/créatures natives et sortie N. [Quest Pack](https://www.pocketplane.net/quest-pack/) · [source AR0406](https://github.com/Pocket-Plane-Group/QuestPack/blob/master/d0questpack/coronet/scripts/ar0406.baf).

### D08 · Check the Bodies

Nouvelle partie (core #0 et variante avec Chores #1 / Fast Forward #2 selon TP2 consulté). Vérifier le script d'introduction `AR0602` et le départ vers les zones `AR3500`/`AR3501` etc. si Chores installé. État de départ et de sortie via `C:GetGlobal("KD_ChoresDone","GLOBAL")` (présent dans les scripts historiques du mod). Chores réelles / choix Fast Forward si installé, arriver naturellement au donjon d'Irenicus et rejouer A02/A03. D géographie `C:MoveToArea("AR3500")` puis `AR3501` si présentes. Tester une nouvelle quête d'Athkatla puis Hlondeth via WMP : `C:MoveToArea("AR3610")` (central), `C:MoveToArea("AR3611")` (est) et `C:MoveToArea("AR3613")` (ouest) pour le diagnostic ou l'approche ; observer les rues, l'accès à un intérieur, combat de défense de Hlondeth via dialogue/quête réel, retour stock, sorts/objets modés. Campagne et acteurs spécifiques à identifier dans le TP2/ARE avant accélération. [Dépôt CtB](https://github.com/SpellholdStudios/Check_the_Bodies) · [liste de quêtes](https://github.com/SpellholdStudios/Check_the_Bodies/blob/master/CtB/Readme/CtB_Quest_List.md) · [table WMP et resrefs](https://github.com/SpellholdStudios/Check_the_Bodies/blob/master/CtB/Worldmap/areas.tbl). Éviter d'utiliser la sauvegarde historique du donjon comme preuve du début CtB.

### D09 · Dungeon Be Gone / UB supplémentaires

DBG : nouvelle partie FR, vérifier apparition de Jasper (`FWJASSY.CRE/.DLG`, `FWThanksJassy`, `FWWaitJassy` globaux). Suivre tous les choix jusqu'à la sortie raccourcie `AR0602→AR0603`, puis sortie native A02. Les `.tra` FR fournies par v1.7 nécessitent la procédure UTF-8 historique ; lors de l'installation neuve vérifier conversion amont et dialogues avant BG2 HD. `C:CreateCreature("FWJASSY")` uniquement pour un diagnostic d'acteur sur une copie sans Jasper ; ne pas créer un doublon.

UB : #2 cirque (A03), #3 chasse (A04), #25 Portée Acton Balthis/Promenade (A02), #1 Suna Seni (`AR1516`), #6 Crooked Crane (`AR0022`), #7 Greyhand (`AR1600`), #8 Artemis (`AR0809`) comme branches supplémentaires sur install UB complète. `C:MoveToArea("AR1516")`, `"AR0022"`, `"AR1600"`, `"AR0809"` sur checkpoints modés appropriés, puis dialogues natifs, scripts/rencontres, retour HUD et sauvegarde. [Analyse des composants UB et cas FR DBG](../../../docs/COMPATIBILITE_MODS.md#composants-à-risque) ; pour ces branches additionnelles, relever les triggers/acteurs effectifs avant d'accélérer.

### D10 · Tactics Remix / SCS rencontres étendues

En configuration tactique dédiée, A01/A02 (Ilyich, patrouilles), puis `C:MoveToArea("AR0406")` (Couronne de Cuivre), `C:MoveToArea("AR1202")` (dungeon Windspear), `C:MoveToArea("AR1203")` (Firkraag), `C:MoveToArea("AR1402")` (dragon d'ombre), `C:MoveToArea("AR3000")` + A06 (Tour de Garde), `C:MoveToArea("AR6000")` (Abazigal, ToB), A07/A08 si composant le permet. Entrer avec les checkpoints de quête natifs, déclencher un combat réel, observer au moins un lancer de protection, une attaque/effet, un renfort ou rayon si concerné. Dans un échantillon de dragon, rester à portée et provoquer un souffle avant de tuer/charger. Diagnostic D supplémentaire `C:CreateCreature("DRAGRED")`, `C:CreateCreature("BEHOLD01")` séparément dans Q-ARENA. Le spawn D ne qualifie pas le script de rencontre si l'acteur réel a un autre resref. [Liste composants Tactics Remix](https://www.morpheus-mart.com/tactics-remix) · [SCS](https://www.gibberlings3.net/mods/tweaks/scs/).

### Matrice d'exécution (une ligne par candidat)

B00, B01, B06 implicites sur chaque installation ; ajouter seulement les autres IDs ci-dessous. État r3 suivi dans le [plan](PLAN_COMPATIBILITE_MODS.md#liste-de-suivi-r3).

| Mod | Composants/risque à couvrir | Modules complémentaires |
|---|---|---|
| Sword Coast Stratagems | Historique #2010/5900/6000/6010/6030/6040/8000 ; puis combats majeurs choisis | A01 A02 A03 D10 B03 |
| Enhanced Edition Fixpack | Core #0, scripts + nouvelles ARE | A01 A02 A03 A04 A05 ciblées B02 B03 |
| The Tweaks Anthology | Historique #10/20/60/170/1210/2020 ; graphisme incantations si choisi | U02 B02 B04 B03 |
| Unfinished Business | #2/3/25, autres composants cités D09 | A02 A03 à 2/6 et on/off A04 D09 |
| LeUI | Skin BG2EE/atlas, UI.MENU | U01 A03 |
| Infinity UI++ | Core/atlas, actionbar et dialogue | U01 A03 |
| Ascension | #0/1300/1400 puis durcissements choisis ; variante SCS à part | A07a/b/c B03 B04 |
| Dungeon Be Gone | #0, FR UTF-8 | D09 A02 |
| Spell Revisions | Core, interactions/effets de protection, projectiles | B03 U04 U05 si contenu applicable |
| Item Revisions | Core, animations armes/armures/effets | B02 U02 U04 (items) |
| Bubb's Spell Menu Extended | EEex et gestion actionbar ; test avec versions UI testées en combinaison séparée | U03 B03 A03 |
| Southern Edge | Nouvelle WMP/ARE | D01 G01 (transition) |
| Kelsey | Recrutement, portraits, magie, dialogue | D02 U03 B03 |
| BGGO | #0, WED/TIS/PVRZ/night/LM, animations décor | G01 A05b A02 A03 si zones modifiées |
| Better Spell Visual | Composants compatibles SR/IR, BAM/VVC/protections | U04 B03 |
| EE Cosmetic Enhancements | Objets, couleurs, on-hit, projectiles, visuels IWD selon choix | U02 U04 B02 B03 U05 (si composant) |
| BP-BGT Worldmap | WMP/BAM, nouveaux marqueurs, destinations et ToB | G01 D01 (si Southern Edge dans clone) A07b ; retour sauvegarde WMP |
| Reveal Hidden Gameplay Options | UI/menu, météo/console/feedback | U01 G01 ; activer/désactiver options réellement ajoutées (console, indicateur AoE si disponible), vérifier persistance |
| BG2EE AI Denoised Areas | TIS/PVRZ et bordures, variantes effectivement fournies | G01 A02 A05b si zones chevauchées |
| IWDification | #10/30/40/70/90/130 selon sélection | U05 U03 B03 B04 |
| Talents of Faerûn | #1500/1510 si packs IWD ; #20000 sous-races, feat/HLA/kits sélectionnés selon TP2 | U03 U05 B02 B03 |
| aTweaks | Fiends, undead, élémentaires, coloration/animations | U05 B03 B04 |
| Rogue Rebalancing | #7 objets, #11 Chosen of Cyric, kits/HLA | D06 B02 U03 |
| Tactics Remix | Donjon/Ilyich, Couronne de Cuivre, dragons et zones ToB | D10 A01 A02 A06 B03 |
| Quest Pack | Creatures & areas, Couronne de Cuivre/liches | D07 A01 B04 |
| Wheels of Prophecy | Amkethran/monastère/retour poche planaire | A08 A07c selon branche |
| Tales of the Deep Gardens | Transport, nouveaux districts/objets | D03 G01 (transition) |
| Trials of the Luremaster | #0, éventuellement #40 commerce Hobart | D04 U05 B04 |
| Dark Tidings | Départ natif vers île, transitions, eau et nouveaux sprites | D05 G01 (transition) B02 B04 |
| Check the Bodies | Quêtes, Chores, Fast Forward si proposé ; AR0602 et zones nouvelles | D08 A02 A03 B02 B03 |
| Enhanced Edition Trilogy | Conversion BG1/SoD/SoA/ToB, WMP, UI, continuité | E01 E02 E03 A01 A02 A03 A07a B03 |

## 6. EET · installation et parcours distincts

EET 14.1 signalé incompatible 2.7 ; source master consultée affiche v15.0. Épingler une version/commit supportant exactement nos BG1EE+SoD/BG2EE 2.7.3.0 et vérifier le lancement EET seul avant r3. [Signalement 2.7](https://www.gibberlings3.net/forums/topic/41470-eet-installs-with-warnings-but-only-bg2-main-menu-avalable/) · [TP2 EET](https://github.com/Gibberlings3/EET/blob/master/EET/EET.tp2).

`BG1EE+SoD Steam` → DLC Merger ; BG2EE clone → EET core → composants/mods → EET_end #0 → UI autorisée après EET_end. R3 à essayer sur EET dans l'ordre compatible avec EET_end (r3 avant finalisation, puis essai séparé avec finalisation refaite si nécessaire). Reprendre `eeex-retained` pour retrait expérimental ; la restauration vanilla complète effacerait l'état de cette installation, donc hors scénario EET. [Readme EET](https://gibberlings3.github.io/Documentation/readmes/readme-EET.html).

| ID | Commandes/scénario | Contrôle |
|---|---|---|
| E01 | Nouveau BG1 via menu. `C:MoveToArea("BG2600")` (Château-Suif), `C:MoveToArea("BG2300")` (Friendly Arm). Carte du monde, combat B03, sauvegarder/recharger | Campagne BG1, carte et sprites natifs/HD si ressources réellement couvertes ; aucun asset de carte BG2 posé sur BG1. `print(Infinity_GetINIValue('Program Options','EET Installation State'))` = 2 |
| E02 | Checkpoint EET SoD, `C:MoveToArea("BD3000")` (camp de la Coalition) ; combat et carte locale/monde. Puis checkpoint avant transition SoD→SoA, terminer scène native | `C:GetGlobal("EndOfBG1","GLOBAL")` passe de 1 à 2 à la transition ; chargement donjon BG2 `AR0602`, reprise des portraits/Imoen, scripts, appel A02. Ne pas téléporter à travers campagnes comme preuve de migration |
| E03 | Nouvelle ToB via sélecteur ou checkpoint EET avant passage SoA→ToB ; A07a. Depuis SoA après sortie donjon, visiter BG1 via WMP, revenir Athkatla. Vérifier continuité des compagnons recrutés au BG1 jusqu'à ToB si scénario disponible | `C:GetGlobal("InToB","GLOBAL")` = 1 en ToB, `Chapter` selon numérotation EET ; portraits/équipement/variables continus, carte monde unifiée, retour vers zone BG2 HD et scènes stables |

Préparer les checkpoints auprès d'une vraie sauvegarde EET, à partir de la campagne lancée par le sélecteur. Les checkpoints de transition de campagne demandent de jouer cette fin de chapitre une première fois ; ils peuvent ensuite reproduire l'événement. [Notes EET, noms des cartes et variables](https://github.com/Gibberlings3/EET/blob/master/EET/docs/Modder%27s%20Notes.html).

## 7. Résolution des commandes dépendantes de la version effective

Pour les ressources modées non publiées/renommées (ex. derniers sous-composants UB, zones internes Southern Edge, fin CtB), relever l'ID avant écriture de toute sonde finale. Procédure technique au moment de T1 :

1. Relever les fichiers TP2/BAF/D/TPA et ressources copiées par les composants du mod installé ; comparer le `override` et les entrées KEY à `mod+EEex` puis à +r3. En cas de chevauchement, demander `setup-<mod>.exe --change-log ARxxxx.BCS` / `UI.MENU` / `SPWIxxx.SPL` depuis le clone, et lire le journal/les copies historiques. Identifier l'ARE réelle dans WMP, ses régions et ses entrées, les scripts ARE/acteurs, les `Global`/`Dead`/`Item`/`NumTimesTalkedTo` qui déclenchent la scène. Un nom affiché de créature ne garantit pas son resref ni son script name.
2. Dans Near Infinity (ou parseur du dépôt), chercher le resref effectif et la scène (BCS décompilé + DLG). Les portes utilisent le nom logique ARE/action BCS, les kills utilisent le script name CRE (pas le nom d'affichage). Identifier la position dans les acteurs de l'ARE, l'entrée et le point de passage `region`.
3. Sorts ajoutés : inspecter `SPELL.IDS` effectif. Pour les IDs ordinaires `1xyz` divin → `SPPRxyz`, `2xyz` arcanes → `SPWIxyz`, `3xyz` innés → `SPCLxyz` ; contrôler le fichier SPL correspondant puis les PRO/VVC/BAM effectivement référencés. Exemple lecture PowerShell sur le clone, si `SPELL.IDS` est en override : `Select-String -Path .\override\SPELL.IDS -Pattern 'WIZARD_ICELANCE|CLERIC_ENTROPY_SHIELD'`. Sinon extraction lecture seule depuis KEY. Employer `ForceSpell` symbolique ou `ForceSpellRES` avec resref effectivement résolu ; pour une aptitude distribuée par CLAB, mémoriser le vrai bouton/objet du mod.
4. Compléter les commandes de sous-branches restantes par `C:MoveToArea("<ARE>")`, `C:Eval('JumpToPoint([x.y])',0)`, `C:Eval('ActionOverride("<scriptname>",StartDialogNoSet(Player1))',0)` uniquement après contrôle de l'acteur et de la condition de dialogue. Le test N utilise la sortie/dialogue normal, D isole la scène. La première exécution enregistre les IDs/coordonnées/variables réellement observés et la langue des choix UI pour rendre les reprises automatisables ; ne pas fabriquer de globals pour simuler un résultat.

Résultat à reporter dans [COMPATIBILITE_MODS.md](../../../docs/COMPATIBILITE_MODS.md), en indiquant le mod/version/composant/ordre, IDs exécutés et statut visuel/fonctionnel. La matrice T1 initiale n'est pas une qualification exhaustive de tous les composants optionnels : outre les modules ci-dessus, couvrir les recouvrements supplémentaires constatés dans les ressources effectives et annoncer le périmètre effectivement parcouru.
