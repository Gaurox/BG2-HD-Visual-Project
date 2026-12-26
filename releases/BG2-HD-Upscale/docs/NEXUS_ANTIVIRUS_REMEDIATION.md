# BG2 HD · Réduction et résolution des détections antivirus

## État courant

- **1.0.0 r10 (2026-12-26) : 0 détection connue.** Programmes de la r9, sauf la DLL du moteur : r9 1/70 (Microsoft `Wacatac.B!ml`), r10 `2A3AA91C…` : [0/68](https://www.virustotal.com/gui/file/2a3aa91ca7cfd34a730cf434ff7cac7d309441436dad813c0d40638a39b55b87), [détail](../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/dll-sans-beta.md#v2--2026-12-26--livrée-dans-la-100-r10). [Résultats r9](NEXUS_VIRUS_SCAN.md#r9--une-détection-microsoft-sur-la-dll-2026-12-25).
- **1.0.0 r5 (2026-12-23) : 0 détection connue**, GUI 0/70 et `Install-BG2HD.ps1` 0/61. [Résultats r5](NEXUS_VIRUS_SCAN.md).
- **1.0.0 r3 (2026-12-23) : 0 détection connue.** Script `BG2HD-ContentWorker.ps1` 1/62 (Microsoft `Wacatac.C!ml`, r1 et r2) → 0/61 après en-tête descriptif et retrait d’une comparaison Base64. [Résultats r3](NEXUS_VIRUS_SCAN.md#r3--fichiers-modifiés-sans-détection-2026-12-23).
- **Compteur au 2026-12-22 UTC : 21 verdicts R1, 18 actifs (8 moteurs, 5 PE), 3 reportés WeiDU, 0 résolution confirmée.** Deux variantes bêta isolées testées : splash 3 → 4, options 1 → 1 ; écart global théorique +1, R1 inchangée. Aucun envoi direct aux éditeurs (report utilisateur réaffirmé).
- **Meilleurs candidats isolés (2026-12-23) : 0 verdict sur 3 PE distincts contre 18 sur 5, hors WeiDU** ([copie versionnée](../release-inputs/antivirus-candidates-20261223/README.md) ; GUI v5 0, [splash v3 0](#essai-isolé--splash-simplifié-2026-12-23), options v2 0) ; [GUI sans scripts temporaires, binaire unique, lanceurs `.cmd`](#essai-isolé--gui-et-lanceurs-2026-12-23). **Intégrés dans [1.0.0 r2](../manifests/local-archive-1.0.0-r2-area-animations-x2-splash.json)**, cycle install/retrait réel à qualifier.
- **Décision utilisateur 2026-12-23 : ne pas chercher à annuler les verdicts résiduels par de nouvelles retouches de binaires (muter à l'aveugle est contre-productif et apparenté à de l'évasion antivirus). Les verdicts restants sur les candidats retenus seront proposés en faux positif aux éditeurs, puis on attendra que les fichiers deviennent répandus (réputation) pour que les détections ML tombent d'elles-mêmes.** Ne plus recompiler un candidat une fois retenu : chaque nouveau SHA repart sans réputation et sans le bénéfice d'une correction déjà obtenue. Signature de code écartée par l'utilisateur pour l'instant.
- Reprise agent : [campagne active et matrice des 18 cas](#campagne-méthodique--18-verdicts-personnalisés-2026-12-22), [résultats des variantes isolées](#essai-isolé--retrait-des-résidus-bêta-2026-12-22), [journal des décisions](#journal-des-nouveaux-essais--décisions). Preuves locales sous `.work/nexus-r1-virustotal-20261222/resource-audit/` et `.work/antivirus-r1-beta-cleanup-20261222-v1/`.
- Base témoin : **1.0.0 r1 x2 splash**, [reçu ZIP](../manifests/local-archive-1.0.0-r1-area-animations-x2-splash.json), 2026-12-22 ; révision locale de compatibilité conservée. SHA ZIP relu après les essais : `B1E760923A8AD291FE06280BC21BA0AC26C246AECFC8B845633E824092250D84` (identique au reçu).
- Règles Nexus, historique des quarantaines, packaging : [NEXUS_VIRUS_SCAN.md](NEXUS_VIRUS_SCAN.md). Les deux archives imbriquées de r15 ont déjà été supprimées en r1 ; Phase 6B passée, 264 sources WeiDU extraites, 233 groupes de décor, aucun membre chiffré.
- Objectif : réduire les alertes évitables par des comportements transparents et des builds vérifiables, faire examiner les détections présumées injustifiées par les éditeurs, conserver les fonctions validées et préparer une décision de publication Nexus.
- Les résultats d'analyse s'appliquent au SHA-256 exact observé et à la date du scan. Toute variante expérimentale reçoit son propre SHA et son résultat ; l'état de la r1 reste historique. Les corrections doivent être demandées/acceptées avant leur intégration à la prochaine release.
- Defender local utilisé avec `-DisableRemediation` ; configuration des protections non modifiée. Les résultats des fournisseurs et leurs confirmations restent les preuves de résolution ; la qualification fonctionnelle reste distincte du nombre de détections.

## Suivi des chantiers

| Priorité | Sujet | Baseline VT | Action en cours / prévue | État au 2026-12-22 |
|---|---|---|---|---|
| 1 | Installateur et désinstalleur graphiques | 6/69 et 7/70 | Audit d’intégrité et de provenance des ressources, qualification des risques réels du backend, revue éditeurs différée | 8/8 comparaisons ressources conformes ; 3 scripts PS sans erreur syntaxique ; 13 verdicts actifs |
| 2 | Splash | 3/70 | Retrait des résidus bêta testé ; revue éditeurs reportée | Candidat isolé : 4/69 (+1), fixture OK |
| — | WeiDU officiel 249 | 3/70 | **Candidat de remplacement (2026-12-23) : WeiDU 251 recompilé sans UPX + patch registre `204EA856…`, 0/70** (binaire commun Autoroll/Classic Style Portraits). Stagé `release-inputs/weidu-251/` ; delta et cycle en jeu dans [PROCHAINE_RELEASE](PROCHAINE_RELEASE.md#delta-à-intégrer) | Candidat 0/70, qualification en jeu + réintégration GPL à faire |
| 3 | DLL options | 1/67 | Retrait de la collecte bêta testé ; revue Cynet reportée | Candidat isolé : 1/69, exports OK |
| 3 | Lanceurs console identiques | 1/69 | Revue SecureAge du binaire et du code C# | SHA commun vérifié, demande reportée |
| Témoin | Renderer et expandeur | 0/70 chacun | Préserver SHA r1 ; réanalyser en cas de nouveau binaire | Test terminé |

## Première passe · corrections les plus simples à évaluer

Baseline r1 : **21 verdicts positifs**, 10 moteurs concernés, six binaires distincts signalés. Priorité par simplicité d'investigation, distincte de la gravité/du nombre d'alertes.

### Revue éditeurs des SHA existants

| Éditeur | Cibles distinctes | Verdicts concernés | Canal et état |
|---|---|---:|---|
| SecureAge | GUI install/retrait, lanceur console commun, splash, WeiDU officiel | 5 | [Formulaire dédié](https://uav.secureage.com/falsepositive/index.php) : e-mail, description, fichier ≤ 30 Mo ; tous les PE concernés respectent la limite, 10 092 032 o cumulés. Formulaire vérifié, aucune demande envoyée ; décision utilisateur 2026-12-22 : différer toutes les démarches éditeurs jusqu’à la fin des essais locaux et des contrôles VT. |
| Microsoft | GUI retrait, splash | 2 | [Soumission développeur](https://www.microsoft.com/en-us/wdsi/filesubmission) ; même étiquette `Trojan:Win32/Wacatac.B!ml`, scans Defender locaux code 0. [Procédure Microsoft](https://learn.microsoft.com/defender-xdr/submission-guide) : compte nécessaire, suivre la détermination finale. |
| Cynet | `BG2HDOptions.dll` | 1 | [Contact support officiel](https://www.cynet.com/contact-us/) `support@cynet.com` ; demander le canal de revue du verdict, aucun formulaire public dédié confirmé. |

Ces trois éditeurs couvrent **8 des 21 verdicts** sur les SHA r1. Aucun résultat de correction acquis à ce stade. [VirusTotal](https://docs.virustotal.com/docs/false-positive) précise que les éditeurs établissent les verdicts et recommande leur revue ciblée, suivie d'une nouvelle analyse. Le binaire console (1/69) est le cas le plus simple : `bootstrap/Install-BG2HD.cs` lance PowerShell Windows avec un script externe présent dans le paquet, une console visible et des arguments explicites. Garder son SHA pour la revue ; ne pas compromettre le parcours texte utile à la réparation/désinstallation.

### Nettoyages fonctionnels limités

- **DLL options (Cynet 1/67)** : résidu bêta actif confirmé dans le **ZIP r1** malgré le retrait du rapporteur. `M_BG2HDO.lua` appelle `BG2HDOptions_PublishBetaLocation`, enregistre des listeners de changement d'état et utilise le menu invisible `BG2HD_BETA_CONTEXT` de `BG2HDOPT.menu`. `interface/menus-options-bg2ee/bg2hd-options/BG2HDOptions.cpp` (`publishBetaLocation`, export Lua associé) écrit l'écran et la zone dans `%LOCALAPPDATA%/BG2HD/Beta/Context/<PID>.txt`, sur changement. Fréquence d'échantillonnage limitée à 250 ms ; aucune transmission réseau par cette fonction. Suppression cohérente avec la fin de la bêta : retirer les trois éléments liés, conserver configuration, lecture WeiDU et worker cinématiques. Repartir des Lua/menu exacts du ZIP r1 (version projetée), pas des seules copies source. Aligner `BUILD-MANIFEST.game_options`, `runtime-compatibility.core_integrity.core_files` et checksums ; vérifier absence d'écritures de contexte et les fonctions du menu, puis soumettre le nouveau SHA. Voir l’essai isolé ci-dessous : Cynet persiste.
- **Splash (3/70)** : `engine/InfinityLoader/startup-splash/startup_splash.cpp` conserve le code de badge bêta/rapporteur, invoqué seulement si `BG2HD-BetaReport.exe` est présent. La r1 ne l'installe plus. Retirer cette fonctionnalité devenue inutile dans une future variante définitive du splash tout en conservant le contrat du lanceur (console EEex, log, attente du jeu, erreurs, identité Steam). La fonction `OpenProcess` est limitée à `PROCESS_QUERY_LIMITED_INFORMATION` pour identifier la fenêtre ; aucun besoin de supprimer cette vérification de sécurité. Retest Steam, pins splash et `Baldur.exe` avant intégration. Voir l’essai isolé ci-dessous : les trois verdicts persistent et Trapmine apparaît.
- **Lanceurs console** : déjà deux fichiers strictement identiques et 6 KiB. Vérifier la provenance du bootstrap et expliquer le `-ExecutionPolicy Bypass` actuellement présent ; un passage aux scripts signés/éligibles aux politiques Windows implique des essais de lancement du paquet, dont `Restricted`, `RemoteSigned` et `AllSigned`. [Documentation Microsoft sur la signature](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_signing). Aucun changement de code nécessaire pour commencer la revue SecureAge.
- **WeiDU** : conserver le binaire officiel 249 pour le test de compatibilité actuel. UPX est un choix de packaging amont confirmé, mais le lien causal avec les verdicts individuels n'est pas établi. Revue du SHA et discussion avec l'amont d'une distribution officielle non compressée, avec vérification GPL et cycle WeiDU complet si échange du binaire envisagé.

Diagnostic initial avant les essais ci-dessous : analyse documentaire et du ZIP r1. Les deux GUI (13 verdicts cumulés) restent le chantier fonctionnel majeur. Les revues éditeurs sont désormais reportées.

## Inventaire de référence des fichiers testés

Tous les chemins sont relatifs au ZIP r1. Les SHA complets et les rapports sont dans la section d'audit ci-dessous.

| Membre | Octets | Particularité |
|---|---:|---|
| `Install-BG2HD-GUI.exe` | 4 111 360 | .NET x64, sections `.text`, `.rsrc`, non signé |
| `Uninstall-BG2HD-GUI.exe` | 4 111 360 | .NET x64, sections `.text`, `.rsrc`, non signé |
| `Install-BG2HD.exe` et `Uninstall-BG2HD.exe` | 6 144 chacun | Même SHA, .NET x64, non signé |
| `bg2hd/options/BG2HDOptions.dll` | 240 128 | DLL native x64, non signée |
| `bg2hd/renderer/InfinityEngine-Enhancer.dll` | 3 173 376 | DLL native x64, non signée |
| `bg2hd/startup/BG2HD-Splash.exe` | 498 176 | Lanceur natif x64 durci r12, non signé |
| `bg2hd/tools/Expand-BG2HDPayload.exe` | 410 624 | EXE natif x64, non signé |
| `setup-bg2hd.exe` | 1 364 992 | WeiDU 249 amd64 officiel, sections `UPX0`, `UPX1`, `.rsrc` |

## r1 · audit antivirus multi-moteurs (2026-12-22)

Archive `B1E760923A8AD291FE06280BC21BA0AC26C246AECFC8B845633E824092250D84` inchangée. Autorisation utilisateur : soumettre les **7 PE personnalisés distincts** à VirusTotal, partage avec ses partenaires accepté ; aucune soumission ZIP/assets/Nexus. WeiDU déjà référencé par SHA. Les 9 membres PE sont x64 ; deux lanceurs texte binaires identiques. Résultats VirusTotal relevés après achèvement des sept nouvelles analyses.

Reproduction locale : extraire les PE du ZIP, vérifier leur SHA-256 contre `checksums.sha256` et dédupliquer les deux lanceurs texte identiques. Les copies de cet audit sont sous `.work/nexus-r1-virustotal-20261222/`. Commande utilisée : `MpCmdRun.exe -Scan -ScanType 3 -File <fichier-ou-dossier> -DisableRemediation`. Vérification de signature : `Get-AuthenticodeSignature -LiteralPath <PE>`. La version des signatures Defender n'a pas pu être lue (accès CIM indisponible) ; version de plateforme connue ci-dessous.

| Membre r1 | SHA-256 / rapport | Détections VirusTotal |
|---|---|---|
| `Install-BG2HD-GUI.exe` | [16D58027…7F173](https://www.virustotal.com/gui/file/16d5802705cbe671b6df6e2dd10134da7255ef9e4beafbb8f557516c40e7f173) | **6/69** : Arctic Wolf `Unsafe`, Bkav `W32.Malware.9A1E7874`, CrowdStrike `Win/malicious_confidence_70% (D)`, SecureAge `Malicious`, Symantec `ML.Attribute.HighConfidence`, Trapmine `Malicious.moderate.ml.score` |
| `Uninstall-BG2HD-GUI.exe` | [19AB6765…41543](https://www.virustotal.com/gui/file/19ab6765f643ff398d2125c5438027336afd619b139dc4fc22fac48336e41543) | **7/70** : mêmes six moteurs (Bkav `W32.Malware.5256DE04`) + Microsoft `Trojan:Win32/Wacatac.B!ml` |
| `Install-BG2HD.exe` / `Uninstall-BG2HD.exe` | [0C4C8323…86136D](https://www.virustotal.com/gui/file/0c4c83231d904fc078d3bec231f1590aedb239e29846bd190460a8d89e86136d) | 1/69 : SecureAge `Malicious` |
| `BG2HDOptions.dll` | [2640B954…890E2C](https://www.virustotal.com/gui/file/2640b95405820c38d0f8585869cf877c4f6f5a0411e16a2efd3caf942a890e2c) | 1/67 : Cynet `Malicious (score: 100)` |
| `InfinityEngine-Enhancer.dll` | [CF386A23…8A00D](https://www.virustotal.com/gui/file/cf386a231d4eea236b087ce28eb72b9c646c1ba94060397f67e9bc9f6b38a00d) | **0/70** |
| `BG2HD-Splash.exe` | [1A602A3E…6BF2E7](https://www.virustotal.com/gui/file/1a602a3e6260cf439d42704ce264fb35e3766c3735298eca0cef2e1aa56bf2e7) | **3/70** : Bkav `W32.Malware.D4726DD5`, Microsoft `Trojan:Win32/Wacatac.B!ml`, SecureAge `Malicious` |
| `Expand-BG2HDPayload.exe` | [DF6B8CC0…C8DD6](https://www.virustotal.com/gui/file/df6b8cc0ba354a35c6577db32a10c48ce5ecef56dfa0c86e91e47af616ec8dd6) | **0/70** |
| `setup-bg2hd.exe` (WeiDU officiel) | [AD70F589…4932C1A](https://www.virustotal.com/gui/file/ad70f5897a6d0ba4b0d226f845a9b14cf345f56cc9697ca8d05cac9fe4932c1a) | 3/70 : Google `Detected`, Ikarus `Trojan.Win64.Krypt`, SecureAge `Malicious` ; rapport existant relu |

- Defender local : sept PE personnalisés + WeiDU analysés individuellement (8/8 code 0, aucune menace), PE personnalisés `NotSigned`. ZIP complet analysé directement, code 0, aucune menace, 233,4 s ; le scan ZIP ne démontre pas à lui seul combien de membres le moteur a inspectés. Même plateforme Defender `4.18.26110.10-0`. Discordance Microsoft VirusTotal/local pour splash et désinstalleur ; rapport de faux positif à demander au fournisseur, sans modifier les protections.
- Priorité GUI : `bootstrap/BG2HDGuiBackend.cs` extrait les trois scripts embarqués dans `%TEMP%/BG2HD-GUI-*` au démarrage puis exécute PowerShell sans fenêtre avec `-EncodedCommand` et `-ExecutionPolicy Bypass`. [Behavior désinstalleur](https://www.virustotal.com/gui/file/19ab6765f643ff398d2125c5438027336afd619b139dc4fc22fac48336e41543/behavior) : scripts déposés, pas de détection sandbox/IDS/Sigma ni de communication réseau indiquée lors de la consultation (sandboxes encore en cours). Les verdicts ML des deux GUI sont cohérents avec des heuristiques sur ce type de comportement, cause exacte non démontrée. Évoluer vers les scripts lisibles du paquet, vérifier leurs hashes et employer des arguments explicites ; qualifier la fonctionnalité, la sécurité et le cycle install/retrait avant un nouveau build et demander la revue éditeurs.
- `BG2HDOptions.cpp` : liaison dynamique à LuaProvider/InfinityLoader (exports documentés), fichier de configuration remplacé transactionnellement, lancement PowerShell du worker après demande de modification. `startup_splash.cpp` : lance InfinityLoader avec fenêtre masquée, interrogation de PID limitée ; vérifier ces contrats dans les sources, fournir aux éditeurs avec le rapport du SHA exact. Le renderer et l'expandeur ont 0/70 ; conserver les binaires retenus.
- WeiDU 249 : les sections PE `UPX0`, `UPX1`, `.rsrc` et le tag `upx` VirusTotal confirment la compression amont. Sources GPL épinglées : `sources/weidu-v249.00/Makefile` lignes 181–185 (UPX), `README.md` (outil optionnel). La [release officielle 249](https://github.com/WeiDUorg/weidu/releases/tag/v249.00) décrit amd64/x86 OCaml 4.07 et x86 legacy OCaml 4.05. [Documentation WeiDU](https://weidu.org/WeiDU/README-WeiDU.html) : `--noautoupdate` arrête les mises à jour **locales** des setup, déjà utilisé dans les chemins BG2 HD automatisés r1 ; l'accès réseau distinct est le téléchargement EEex consenti et épinglé. Évaluer une compilation officielle non compressée avec l'amont et la qualifier avant tout changement de version/hash. Le 249 officiel reste dans la r1.
- Historique externe : [G3, WeiDU 251 sévèrement signalé (2026)](https://www.gibberlings3.net/forums/topic/41450-windows-security-flags-weidu-251-as-a-severe-threat-will-not-allow-it-to-download/) ; argent77 relève UPX et les faux positifs intermittents. [Beamdog, WeiDU 243 (2018)](https://forums.beamdog.com/discussion/62352/how-to-do-stuff-in-weidu/p5), [G3 (2009)](https://www.gibberlings3.net/forums/topic/18076-virus-in-some-mods/), [Beamdog, Lava (2024)](https://forums.beamdog.com/discussion/comment/1197544/), [EEex / InfinityLoader](https://forums.beamdog.com/discussion/71798/mod-eeex-v1-1-6) : signalements récurrents pour les patchers et loaders. Témoignages, pas une preuve d'innocuité d'un autre binaire.
- Revue fournisseurs : [VirusTotal → faux positifs](https://docs.virustotal.com/docs/false-positive), [liste des contributeurs](https://docs.virustotal.com/docs/contributors), [Microsoft Software Developer](https://www.microsoft.com/en-us/wdsi/filesubmission), [SecureAge](https://www.secureage.com/contact-us), [Ikarus support](https://www.ikarussecurity.com/en/support/). Soumettre le SHA, source officielle ou code/build et justification fonctionnelle à chaque moteur concerné ; relecture après réponse et nouveau scan. Demandes directes aux éditeurs/Nexus non envoyées.
- Le ZIP de 19,3 Go excède la limite [VirusTotal 650 MB](https://docs.virustotal.com/reference/files-upload-url) ; seuls ses PE ont été analysés par les moteurs externes. Le badge Nexus réel dépendra de ses contrôles internes et scans disponibles. Voir [Moderation Policy](https://help.nexusmods.com/article/27-moderation-policy) ; l'état vert antérieur d'un autre mod n'implique pas l'acceptation d'un nouveau fichier.

## Registre des démarches auprès des éditeurs

Décision 2026-12-22 : démarches de revue auprès des éditeurs (SecureAge inclus) reportées à la fin de la campagne, une fois les autres solutions étudiées. Formulaire SecureAge ouvert, aucune donnée ni fichier soumis. Les soumissions VirusTotal sont distinctes et autorisées par l’utilisateur. Préparer une demande par éditeur, avec SHA(s), étiquette(s) exacte(s), rapport(s), provenance, rôle du code et preuve du scan local. Consigner la référence de dossier, la date, la réponse officielle et le nouveau rapport après résolution.

| Éditeur | Cibles r1 | Référence / statut |
|---|---|---|
| Microsoft | Désinstalleur GUI, splash | [Portail développeur](https://www.microsoft.com/en-us/wdsi/filesubmission) · reporté |
| Arctic Wolf | 2 GUI | [Contributeurs VT](https://docs.virustotal.com/docs/contributors) · reporté |
| Bkav | 2 GUI, splash | [Contributeurs VT](https://docs.virustotal.com/docs/contributors) · reporté |
| CrowdStrike | 2 GUI | [Contributeurs VT](https://docs.virustotal.com/docs/contributors) · reporté |
| SecureAge | 2 GUI, lanceurs console, splash, WeiDU | [Formulaire faux positif](https://uav.secureage.com/falsepositive/index.php) · reporté |
| Symantec | 2 GUI | [Contributeurs VT](https://docs.virustotal.com/docs/contributors) · reporté |
| Trapmine | 2 GUI | [Contributeurs VT](https://docs.virustotal.com/docs/contributors) · reporté |
| Cynet | Options DLL | [Contributeurs VT](https://docs.virustotal.com/docs/contributors) · reporté |
| Google | WeiDU | [Contributeurs VT](https://docs.virustotal.com/docs/contributors) · reporté, canal exact à confirmer |
| Ikarus | WeiDU | [Support](https://www.ikarussecurity.com/en/support/) · reporté |

## Essai isolé · retrait des résidus bêta (2026-12-22)

- Répertoire : `.work/antivirus-r1-beta-cleanup-20261222-v1/`. `r1-reference/` contient les fichiers d’origine extraits du ZIP r1 ; `splash-cleanup.diff`, `options-cleanup.diff`, `build-release.cmd` et `verify-fixture.cmd` conservent les deltas et les commandes. Aucun changement appliqué aux sources canoniques, au package ou à l’installation Steam.
- Splash : retrait du badge, des interactions souris associées et des appels au rapporteur (`--watch`, `--startup`, `--launch-error`). Conservation du démarrage InfinityLoader, du journal, de l’attente et des erreurs ; métadonnées `1.0.0` définitives (ancien `0.1.0-beta.2`). `splash-build-release/BG2HD-Splash.exe`, CMake/Ninja Release, MSVC 14.29.30133 x64 ; première configuration Debug `C1902` (gestionnaire PDB), corrigée par `-DCMAKE_TRY_COMPILE_CONFIGURATION=Release`.
- Options : retrait de `publishBetaLocation` et de la liaison Lua correspondante. `options/BG2HDOptions.dll` compilée selon [la recette MSVC documentée](INTERFACE_INSTALLATION_RELEASE.md#menu-bg2-hd-options), x64 `/O2 /MT /LD /Brepro` ; projection de `options/M_BG2HDO.lua` et `options/BG2HDOPT.menu` à partir des membres exacts r1. Suppression du sampler et des listeners de contexte bêta. Les cinq autres bindings et le worker cinématiques sont conservés.

| Variante | SHA-256 | Octets | Defender local | VirusTotal |
|---|---|---:|---|---|
| `BG2HD-Splash.exe` | [EAA9CA77978951368563C910A7C1323DE2B8E46D8C85D7963A725C4017897D51](https://www.virustotal.com/gui/file/eaa9ca77978951368563c910a7c1323de2b8e46d8c85d7963a725c4017897d51) | 492032 | 0, aucune menace | **4/69** (r1 : 3/70) : Bkav Pro `W32.Malware.59E58862`, Microsoft `Trojan:Win32/Wacatac.B!ml`, SecureAge `Malicious`, Trapmine `Malicious.moderate.ml.score` |
| `BG2HDOptions.dll` | [C93257B372757C2612E7278B5B2F55BB3552B46756960F175F394486332C43B4](https://www.virustotal.com/gui/file/c93257b372757c2612e7278b5b2f55bb3552b46756960f175f394486332c43b4) | 233984 | 0, aucune menace | **1/69** (r1 : 1/67) : Cynet `Malicious (score: 100)` |
| `M_BG2HDO.lua` | `8369A36C9589E91AB7C8E91A3EE9C64633EE7A287CA1B1E955F7EDC83B61C85D` | 143478 | 0, aucune menace | — |
| `BG2HDOPT.menu` | `D53D376FA8590E8F52F145D8B38D6CC45C89AE6E66E967D2E3F456DFCDFC780B` | 7506 | 0, aucune menace | — |

- Les deux PE originaux extraits correspondent aux SHA r1. Les chaînes `BG2HD-BetaReport.exe` et `BG2HDOptions_PublishBetaLocation` présentes dans les PE r1 sont absentes des PE expérimentaux. `dumpbin /exports` confirme les deux exports DLL `InitBindings`, `OpenBindings` avant/après ; comparaison Lua/menu : aucune liaison `BG2HDOptions_*` ou nom de menu ajouté, seules suppressions `BG2HDOptions_PublishBetaLocation` et `BG2HD_BETA_CONTEXT`.
- Test local splash : `splash-fixture/Baldur.exe` (nouveau SHA splash), faux `InfinityLoader.exe` et faux `BG2HD-BetaReport.exe` écrivant chacun un témoin dans le dossier isolé. Code de sortie 0, témoin du loader présent, témoin du rapporteur absent. Aucun lancement du jeu réel ; rendu splash et menu/options ingame restent à qualifier. Syntaxe Lua non validée : aucun interpréteur autonome disponible ; essai de parser via copie isolée `lua-check/LuaProvider.dll` (SHA EEex officiel) impossible, `luaL_newstate` retourne une exception d’accès mémoire hors initialisation InfinityLoader. Aucune modification du jeu ; résultat structural vérifié.
- Defender `MpCmdRun.exe` plateforme `4.18.26110.10-0`, `-Scan -ScanType 3 -File <PE> -DisableRemediation`. Version des signatures non accessible via `Get-MpComputerStatus` (accès CIM refusé). Quatre fichiers candidats scannés, codes 0. Deux soumissions VT explicitement autorisées, conditions acceptées ; rapports terminés le 2026-12-22 UTC, SHA affichés par VT identiques aux fichiers locaux.
- Résultat antivirus : 4 → 5 verdicts pour les deux PE. Splash : Bkav change d’étiquette, Microsoft/SecureAge persistent, Trapmine apparaît ; options : Cynet persiste. Aucun verdict supprimé parmi ceux observés en r1. Les changements retirent une fonctionnalité obsolète, aucun effet favorable sur les verdicts démontré. Les dénominateurs VT varient selon les moteurs ayant répondu.
- Décision : conserver les candidats pour qualification fonctionnelle et revue éditeurs lors de la campagne finale. Les 21 verdicts r1 restent l’état historique. Une substitution théorique des deux PE donnerait 22 verdicts (17 autres inchangés + 5), sans nouveau scan du ZIP et sans modification de r1. Ne modifier les pins qu’après validation des deux lots et intégration explicitement demandée.

## Essai isolé · GUI et lanceurs (2026-12-23)

- Sources, `build.ps1`, tests : `.work/antivirus-r1-gui-20261223-v1/` et `-v2/`, `-v3/`. Compilateur r1 pour v1/v2 (`csc` Framework64 4.0.30319). Aucun fichier canonique, release ou installation modifié. Envois VT demandés par l'utilisateur ; aucun contact éditeur.
- Backend GUI : plus d'extraction de scripts dans `%TEMP%`, plus de `-EncodedCommand`. Exécution par `-File` du script lisible `bg2hd/tools/Invoke-BG2HDGui.ps1` (nouveau membre du paquet) → `Install-BG2HD.ps1`. Tous les `.ps1` de `bg2hd/tools` + locales vérifiés contre la liste SHA-256 embarquée `scripts.sha256`, puis verrouillés en écriture pendant l'exécution. Seule la demande JSON reste dans `%TEMP%`. `-ExecutionPolicy Bypass` et `CreateNoWindow` conservés (scripts non signés, sortie dans la fenêtre).
- v2 : un seul PE GUI livré sous deux noms (mode choisi par le nom du fichier) ; `Install-BG2HD.exe`/`Uninstall-BG2HD.exe` remplacés par deux `.cmd`.

| Variante | SHA-256 / rapport | VT | r1 |
|---|---|---|---|
| v1 GUI install | [0E764B0F…E5724C](https://www.virustotal.com/gui/file/0e764b0f4570ba7e6d82a798a98e07a5df613bca903d45aa7be3853f20e5724c) | 4/69 : Bkav, CrowdStrike 60 %, SecureAge, Trapmine | 6/69 |
| v1 GUI retrait | [0C999B07…A5918D](https://www.virustotal.com/gui/file/0c999b07f641fc5ca35d94d9ad23ac36124ce6e558d312b43c4e96c4f0a5918d) | 5/70 : idem + Microsoft `Wacatac.B!ml` | 7/70 |
| v1 console + icône/métadonnées | [260B82BE…50F6F0](https://www.virustotal.com/gui/file/260b82beab49c18afb159cfc461cb505542cc025b6a6e884eb41b39d5d50f6f0) | **4/70** : Bkav, DeepInstinct, SecureAge, Tamiza → rejetée | 1/69 |
| Options nettoyées + VERSIONINFO | [202BD780…6243AF](https://www.virustotal.com/gui/file/202bd78021155ba70fc2070c07ea390f6041a7ba54249818f9516046226243af) | 1/70 : Cynet persiste | 1/67 |
| **v2 GUI unique** | [B7F4EA60…D1793C](https://www.virustotal.com/gui/file/b7f4ea60c6edb9f6cb8c9910531110ff69b4dd90505afc68eb3fdb6dbad1793c) | 5/70 : Bkav, CrowdStrike 60 %, Microsoft `Wacatac.C!ml`, SecureAge, Trapmine | 6 + 7 |
| v3 GUI unique | [DA5E015F…9158FC](https://www.virustotal.com/gui/file/da5e015fd063ecf150065381b05c9f587f54efbe7d2c8bc40b143eb2349158fc) | **1/70** : CrowdStrike 60 % | 6 + 7 |
| v4 GUI unique | [67126575…3AFCA0](https://www.virustotal.com/gui/file/671265755406fdd621d6c7a958b97155ac402246639a3dbf532e0a9fec3afca0) | 2/70 : CrowdStrike 70 %, SecureAge | 6 + 7 |
| **v5 GUI unique, retenue et figée** | [93029AFB…F4D1FB](https://www.virustotal.com/gui/file/93029afb56cd2b4ac24622fbb10c6a8bafdcd292d3bb14cbf6abc6fc21f4d1fb) | **0/70** | 6 + 7 |
| **v2 `Install-BG2HD.cmd`** | [5EA42D34…0309FD](https://www.virustotal.com/gui/file/5ea42d34b5fa365675c493637b77947cad2fc0e05eadacccff4cd935200309fd) | **0/62** | 1/69 |
| **v2 `Uninstall-BG2HD.cmd`** | [BAAE2ED5…9BABEC](https://www.virustotal.com/gui/file/baae2ed55b9f3d235ef36b22a9cb1dba8203e35966640d0c133d186c4b9babec) | **0/62** | même SHA |

- Bilan avant l'essai splash ci-dessous, par SHA distinct, WeiDU exclu : GUI 5 + `.cmd` 0 + splash r1 3 + options 1 = **9** (r1 : 18). Arctic Wolf et Symantec disparaissent des deux GUI. Part du gain due au regroupement de deux PE en un ; compté par fichier livré, la GUI vaut 5 × 2. Cause par moteur non démontrée : Microsoft varie entre builds quasi identiques.
- Defender local : `out/` v1 et v2, code 0, aucune menace.
- Tests : sorties r1/v1 identiques pour Inspect, InspectUninstall, Install et Uninstall en fr/ru/ko sur une fausse racine (apostrophe, accent, crochets) ; ces parcours s'arrêtent tous au refus « jeu incompatible ». Script altéré → refus SHA-256. v2 : fenêtres installation/retrait ouvertes selon le nom ; arguments `.cmd` transmis. **Non testé : installation et retrait réels, pause `.cmd` au double-clic.**
- **v3** (419 840 o, r1 4 111 360) = v2 avec : bannière PNG (~3,6 Mo) sortie du PE vers `bg2hd/startup/BG2HD-Installer.png` (fond uni si absente ou illisible) ; compilateur Roslyn 3.11 (VS 2019 BuildTools) au lieu de `csc` 4.0 ; `/deterministic+`, `/highentropyva+` ; manifeste `asInvoker`. Aucune fonction retirée. Parité harnais v2 = v3 ; deux fenêtres ouvertes et capturées sur faux jeu ; Defender 0. Changements groupés : contribution de chacun non mesurée. Intégration : ajouter aussi le PNG au paquet.
- **v4, non retenue** (`.work/antivirus-r1-gui-20261223-v4/`) = v3 avec DPI déclaré au manifeste (plus de P/Invoke `SetProcessDPIAware`), date PE réelle (sans `/deterministic+`), description/copyright/site. Parité, deux fenêtres, Defender 0. Mêmes fonctions, un verdict de plus : score ML non lié à la propreté. Relecture backend/scripts : pas d’élévation demandée, archive EEex contrôlée par SHA-256, seul JSON temporaire = choix du joueur, effacé.
- **v5, retenue et figée** (`.work/antivirus-r1-gui-20261223-v5/`, 280 576 o) = v4 avec : icône de fenêtre lue dans `bg2hd/startup/BG2HD.ico` (plus de seconde copie embarquée ; repli sur l’icône du PE) ; choix du joueur transmis par entrée standard (`-GuiRequestPath stdin`), aucun fichier temporaire écrit par la GUI ; `/deterministic+` conservé (build reproductible, date PE = empreinte). `Install-BG2HD.ps1` : une seule instruction modifiée (lecture `stdin`, marque d’encodage éventuelle retirée ; l’ancien chemin de fichier reste accepté).
  - Tests : parité refus v2 = v5 ; vrai résolveur de sélection sur manifestes r1, mode complet et personnalisé, console OEM et UTF-8 ; deux fenêtres ; Defender 0. Une fermeture inexpliquée du désinstalleur sur le premier build v5 (`31A3D889…`), non reproduite en 6 ouvertures puis 1 sur le build final, aucun plantage journalisé : à surveiller au test réel. **Cycle install/retrait sur vrai jeu non fait.**
  - Intégration : ajouter au paquet `bg2hd/startup/BG2HD-Installer.png` et `BG2HD.ico`, `Install-BG2HD.ps1` v5 ; ne plus recompiler sauf bug (tout changement de `.ps1` change le SHA de la GUI).
- Intégration (sur demande) : ajouter `Invoke-BG2HDGui.ps1` au paquet, adapter `Build-BG2HDGuiInstaller.ps1`, `bind_gui` (exige les scripts embarqués), Phase 6B, notices et checksums ; toute modification d'un `.ps1` de `bg2hd/tools` impose de recompiler la GUI.
- Reste : verdicts ML/réputation sur PE non signés. Ne pas multiplier les builds pour le score ; leviers restants : signature Authenticode, revue éditeurs sur SHA définitifs, éventuelle variante sans splash (−3).

## Essai isolé · splash simplifié (2026-12-23)

- Sources, `build.cmd`, tests : `.work/antivirus-r1-splash-20261223-v1/` et `-v2/` (base : splash sans résidus bêta). Splash r1 `1A602A3E…6BF2E7`, SHA inchangé, réanalysé par VT : 3 → **2/70** (Bkav, SecureAge ; Microsoft levé). « Code insights » VT : lanceur légitime, aucun comportement malveillant relevé.
- v1 : icône du projet `bootstrap/BG2HD.ico` au lieu de l'icône officielle Steam, `<regex>` remplacé par `sscanf_s`, CRT dynamique `/MD` (Visual C++ x64 déjà exigé par l'installateur), `/guard:cf`, `/Brepro`, manifeste 1.0.0.0. 498 176 → 189 440 o.
- v2 : v1 sans modes hors release (arguments de test, `--primary`, remplacement d'`InfinityLoader.exe`).

| Variante | SHA-256 / rapport | VT |
|---|---|---|
| v1 | [7A2D8C63…AA9841](https://www.virustotal.com/gui/file/7a2d8c63f613f9189e6b877262197e75a92064536082572ed9e26ec5c8aa9841) | **1/70** : Trapmine `Suspicious.low.ml.score` |
| v2 | [A152A58C…6B9B92](https://www.virustotal.com/gui/file/a152a58ca6a9b729f400cba8ad5a2ab9ed0cd10eec9c8c84e5195887e86b9b92) | 2/70 : Microsoft `Wacatac.B!ml`, SecureAge |
| v4 = v3 + `BG2EE-icone-HD-remaster.ico` (10 tailles PNG) | [45AE2ADD…3B04D](https://www.virustotal.com/gui/file/45ae2add1f58d8eac429b1b07f27ae416512d51e21220a490651192773f3b04d) | 1/70 : Kaspersky `VHO:Trojan-PSW.Win32.Disco.gen` |
| v5 = v4, 6 tailles standard PNG | [3DE14019…96069A](https://www.virustotal.com/gui/file/3de14019a11b4a4c6330b1a7ee147ac55521eb59a2b245a70cbe569bac96069a) | 1/69 : Kaspersky |
| v6 = v5, petites tailles DIB | [BCA53E06…E7E522](https://www.virustotal.com/gui/file/bca53e06bf1c02699e06b4a3193d3909c9d8a7c24374569a794ec28048e7e522) | ≥ 2/65 (analyse en cours) : Kaspersky, Microsoft `Wacatac.C!ml` |
| **v3, retenue et figée** | [64213A26…398DC5](https://www.virustotal.com/gui/file/64213a26633023a661f73c147fb353a5a2376a4230c2735f4061e0bffe398dc5) | **0/70** |

- **v3** (`.work/antivirus-r1-splash-20261223-v3/`, 178 688 o) = v1, tous modes conservés, avec : lecture `Baldur.lua` par `_wfopen_s`/`fread` au lieu d’`ifstream` (iostream/locale retirés, imports `MSVCP140` réduits à 2) ; `SHGetKnownFolderPath` au lieu de `SHGetFolderPathW` obsolète ; message d’échec en anglais hors Windows français ; VERSIONINFO déclaré `0409` + copyright ; `/CETCOMPAT`. Tests faux jeu : parité 7/7 dont profil réel, `Baldur.exe`, arguments, `--primary`, remplacement du chargeur, sans bannière, chargeur absent ou en échec ; console masquée ; Defender 0. **Steam et jeu réels non testés.**
- v4–v6 : code identique à v3, icône seule changée ; v3 à 0/70 le même jour. Écartées, décision utilisateur : icône du projet. Ne pas retenter cette icône dans le PE.
- v2 fait moins que v1 et obtient plus de verdicts : écart ML non lié au comportement. Contribution de chaque changement v1 non isolée.
- Tests v1 et v2 sur faux jeu : bannière visible, console du loader masquée, code 0 propagé, dialogue si le loader échoue ; lecture `Baldur.lua` identique à l'ancienne sur 7 cas dont le profil réel ; Defender 0. **Non testé : Steam et jeu réels.**
- Avant intégration : essai Steam dev ([procédure](../../../pipeline/recipes/startup-shell-20261215-v1/README.md#retester-le-splash-prochaine-release)). Icône et pins `startup_splash` : faits en r2.

## Campagne méthodique · 18 verdicts personnalisés (2026-12-22)

**Périmètre actif : 18/21 verdicts**, 5 PE personnalisés distincts signalés, 8 moteurs. Les 3 verdicts WeiDU sont reportés à la demande de l’utilisateur. Base SHA r1 ; l’essai de retrait des résidus bêta ne constitue pas un progrès antivirus et reste hors release. Objectif de campagne : faire examiner et résoudre les 18 signalements, puis reprendre séparément les 3 reportés. Aucun verdict retiré à ce jour.

### Méthode et sources officielles

- [VirusTotal — résolution des faux positifs](https://docs.virustotal.com/docs/false-positive) et [annuaire des contacts](https://docs.virustotal.com/docs/false-positive-contacts) : nouvelle analyse du même SHA pour constater une évolution réelle des signatures ; en cas de persistance, demander au moteur concerné une revue documentée. VT agrège les résultats de ses partenaires. Les réponses et le nouveau rapport du même SHA établissent l’état de résolution.
- [Nexus — quarantaine](https://help.nexusmods.com/article/117-file-scan-statuses), [scans](https://help.nexusmods.com/article/128-anti-virus-false-positives), [règles de publication](https://help.nexusmods.com/article/28-file-submission-guidelines) : ZIP lisible, absence d’archives imbriquées/chiffrées, justification des connexions réseau indispensables et revue de modération. Réexamen des détections par les fournisseurs recommandé. La compatibilité de packaging r1 est déjà documentée. Préparer également la justification de téléchargement EEex optionnel, épinglé, déclenché par consentement.
- [Microsoft — FAQ développeurs](https://learn.microsoft.com/en-us/defender-xdr/developer-faq), [soumission](https://www.microsoft.com/en-us/wdsi/filesubmission) : revue du fichier détecté par l’équipe d’analyse ; signature cohérente par identité vérifiée utile pour attribuer la provenance. [Authenticode](https://learn.microsoft.com/en-us/windows/win32/seccrypto/time-stamping-authenticode-signatures) et [options de signature](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options) : identité vérifiée, intégrité, horodatage. Le score antivirus n’est pas garanti par une signature. Sur cette machine : cinq PE cibles `NotSigned`, aucun certificat de signature dans `Cert:\CurrentUser\My`. Aucun achat ni changement de confiance. Pour un futur éditeur individuel en UE, vérifier l’éligibilité auprès d’une AC publique (Azure Artifact Signing réserve actuellement ses profils individuels USA/Canada).
- Séquence : établir la provenance et le comportement de chaque SHA → corriger les défauts de sécurité effectivement établis et qualifier les fonctions affectées → fixer les candidats de publication → relire les verdicts des mêmes SHA → demandes éditeurs autorisées → nouvelle analyse après réponse. Conserver les protections Windows actives et les comportements légitimes documentés. Les scans terminés du 2026-12-22 sont récents ; aucune raison de répéter immédiatement les mêmes soumissions. Les variations de verdicts entre builds ne démontrent pas une cause. Tenir le compteur des verdicts résolus sur une base auditée, sans sélectionner un binaire au seul score.

### Répartition des 18 verdicts à traiter

| Moteur | GUI install | GUI retrait | Console commune | Splash | Options | Total actif | Canal de revue |
|---|---|---|---|---|---|---:|---|
| SecureAge | Malicious | Malicious | Malicious | Malicious | — | 4 | [Formulaire](https://uav.secureage.com/falsepositive/index.php) |
| Bkav Pro | W32.Malware.9A1E7874 | W32.Malware.5256DE04 | — | W32.Malware.D4726DD5 | — | 3 | [Annuaire VT](https://docs.virustotal.com/docs/false-positive-contacts), entrée Bkav ; [support officiel](https://www.bkav.com/support/-/view-content/) |
| Microsoft | — | Trojan:Win32/Wacatac.B!ml | — | Trojan:Win32/Wacatac.B!ml | — | 2 | [Soumission développeur](https://www.microsoft.com/en-us/wdsi/filesubmission) |
| Symantec | ML.Attribute.HighConfidence | ML.Attribute.HighConfidence | — | — | — | 2 | [Symantec Security Response](https://symsubmit.symantec.com/), soumission fichier clean incorrectement détecté |
| Arctic Wolf | Unsafe | Unsafe | — | — | — | 2 | [Annuaire VT](https://docs.virustotal.com/docs/false-positive-contacts), Arctic Wolf (Aurora) |
| CrowdStrike | Win/malicious_confidence_70% (D) | Win/malicious_confidence_70% (D) | — | — | — | 2 | [Annuaire VT](https://docs.virustotal.com/docs/false-positive-contacts), [support officiel](https://www.crowdstrike.com/en-gb/contact-us/) |
| Trapmine | Malicious.moderate.ml.score | Malicious.moderate.ml.score | — | — | — | 2 | [Annuaire VT](https://docs.virustotal.com/docs/false-positive-contacts), [contact société](https://trapmine.com/) ; confirmer le canal après cession EDR |
| Cynet | — | — | — | — | Malicious (score: 100) | 1 | [Annuaire VT](https://docs.virustotal.com/docs/false-positive-contacts), [support officiel](https://www.cynet.com/contact-us/) |
| **Total** | **6** | **7** | **1** | **3** | **1** | **18** | Tous les envois directs restent reportés (décision utilisateur réaffirmée). |

Priorité du dossier : GUI install/retrait (13/18). SecureAge concerne à lui seul 4/18 ; il existe une procédure de correction dédiée. Microsoft et Symantec disposent également de procédures publiques. Tous les dossiers doivent porter sur les SHA retenus après qualification, à confirmer avant l’envoi. Les cinq SHA complets et liens VT figurent dans l’audit r1 ci-dessus.

### Preuve de provenance GUI (exécutée)

- Copies locales : `.work/nexus-r1-virustotal-20261222/`. Comparaison SHA-256 des six membres PE cibles (dont deux lanceurs texte identiques) au ZIP : six correspondances. Lecture des ressources .NET en réflexion seule (`Assembly.ReflectionOnlyLoadFrom`) des deux GUI, aucun code des GUI exécuté. Reçus et commande : `resource-audit/verified-resources.json`, `resource-audit/read-resources.ps1`.
- Six ressources par GUI, identiques entre install/retrait. Les quatre ressources ci-dessous sont **strictement identiques aux membres externes du ZIP r1** (8/8 comparaisons), permettant la revue du contenu réellement exécuté.

| Ressource commune | Octets | SHA-256 |
|---|---:|---|
| `Install-BG2HD.ps1` | 43369 | `912239E28AB14EB678E7BB11C1EA70A0893843A1F830BBECB03378594578DE09` |
| `bg2hd-install-selection.ps1` | 9172 | `895D4F3D32B1F36853EDFAF55D1CFA3A7C1A9A6F6C3226FF6E4C4D406D20E131` |
| `install-options.json` | 3355 | `2804871F20F50DBFEE799A1E826459E5A19BF75E1A1426EA88ACFAE011E21D15` |
| `bg2hd-locales.txt` | 69866 | `3E930489744525D03EDA050083E41E7870CE5383846FB3B1D6E0C424BE6DE0CD` |
| `startup.png` | 3636863 | `EF1F26766BAC501FF83304BB0D6B01139A5EBC4E251DAD1ECE82FD197B3F41C6` |
| `BG2HD.ico` | 139964 | `4C747CD869703407F58FDE6AA3EB931BC41268F2E20583BA1C0CFBD8589BB6BC` |

- Analyse syntaxique Windows PowerShell 5.1.26100.10248 des scripts exacts du ZIP (`Parser.ParseFile`, sans exécution ; commande `resource-audit/parse-scripts.ps1`) : `Install-BG2HD.ps1`, `bg2hd-install-selection.ps1`, `BG2HD-ContentWorker.ps1`, tous 0 erreur. `Install-BG2HD.ps1` vérifie nom, taille et SHA du téléchargement EEex avant exécution ; URL `https://github.com/Bubb13/EEex/releases/download/v1.2.0/EEex-v1.2.0.exe`, SHA `52909E42A86ED0AB04A1F59956E8EADC1F4E0CFEE2C80CB29C7773FFF99B3DEA`. Le téléchargement est soumis à un choix utilisateur ou à un argument CLI exprès. La documentation Nexus requiert d’exposer cette dépendance et sa raison avant publication.
- Audit de sécurité du backend GUI : `bootstrap/BG2HDGuiBackend.cs` (construction, `Run`, `Dispose`), `bootstrap/Install-BG2HD.cs` (console), recette `tools/Build-BG2HDGuiInstaller.ps1`. Les copies temporaires exécutées par la GUI sont issues des ressources de l’assembly, puis effacées ; aucune revalidation d’intégrité juste avant exécution visible dans ce chemin, et l’emplacement temporaire reste modifiable par l’utilisateur courant. Point à examiner comme durcissement réel de l’intégrité du code exécuté ; aucune attribution d’un verdict à ce comportement. Les arguments de configuration proviennent de chemins et de choix utilisateur, et le fichier de demande JSON est local. Le source et le contenu du PE doivent rester disponibles pour revue.

### Dossier de demande de revue (brouillon, sans transmission)

Joindre les SHA/étiquettes/rapports du tableau actif et preuves ci-dessus, adaptés à la cible exacte. Sources : `bootstrap/Install-BG2HD-GUI.cs`, `BG2HDGuiBackend.cs`, `BG2HDLocalization.cs`, `Install-BG2HD.cs`, `engine/InfinityLoader/startup-splash/`, `interface/menus-options-bg2ee/bg2hd-options/`. Pour les GUI, joindre uniquement les scripts et ressources nécessaires à la revue. Pour les deux autres exécutables natifs, préciser le contrat de lancement EEex et la gestion du contexte bêta de la r1 exacte. L’analyse locale ne remplace pas l’examen du fournisseur.

> Subject — Request for review of suspected false positive — BG2 HD Visual Project 1.0.0 r1. We maintain a Windows game modification for Baldur’s Gate II: Enhanced Edition. Your VirusTotal engine reported the detection(s) listed in the attached SHA-256 and report table. The submitted samples are the exact binaries from our local release. We can provide the source files, build instructions and extracted script checksums. Microsoft Defender on the test PC reported no threat for each of these samples. Please independently review the files and confirm the classification, or provide the findings necessary to address any actual security issue. We will verify the updated verdict on the same SHA-256 after your response.

Brouillons anglais par moteur : `resource-audit/review-drafts/` (8 fichiers, SHA et étiquettes exacts de r1, à actualiser si le candidat change). Registre initial `resource-audit/review-cases-r1.json` : 18 enregistrements (un par SHA/moteur), étiquettes, rapports, date, statut, référence de dossier et résultat de réanalyse. Aucun dossier soumis. Mettre à jour après détermination officielle et réanalyse. Compteur actif 18, résolus 0, reportés 3. Aucun envoi effectué au cours de cette passe. Décision utilisateur réaffirmée après présentation de la méthode : maintenir le report des demandes, SecureAge compris.

## Journal des nouveaux essais / décisions

| Date | Cible / SHA-256 | Changement ou démarche | Résultat Defender / VT / QA | Décision |
|---|---|---|---|---|
| 2026-12-22 | r1, ZIP `B1E76092…50D84` | Phase 6B, scan Defender de 28 fichiers de code, 8 PE uniques individuellement et ZIP complet ; 7 soumissions VT | Phase 6B passée ; Defender code 0 ; résultats VT détaillés ci-dessus | Base initiale, aucun delta fonctionnel |
| 2026-12-22 | Splash `EAA9CA77…897D51` | Retrait des résidus bêta, identité définitive | Defender 0 ; fixture réussie ; VT 4/69 (+1, Trapmine) | Isolé, à qualifier |
| 2026-12-22 | Options `C93257B3…32C43B4` | Retrait binding de collecte bêta et Lua/menu associés | Defender 0 ; exports préservés ; VT 1/69 (Cynet persiste) | Isolé, à qualifier |
| 2026-12-22 | SecureAge et autres éditeurs | Formulaire consulté, demandes reportées par l’utilisateur | Aucune demande envoyée | Réexaminer en fin de campagne |
| 2026-12-22 | 5 PE personnalisés r1 | Reprise méthodique : vérification 6 membres PE, 8 ressources GUI, 3 scripts PS ; sources et canaux des 8 moteurs | SHA identiques au ZIP, 8/8 ressources identiques, 0 erreur syntaxique ; 18 verdicts actifs, 0 résolu | WeiDU reporté (3) ; preuves de revue prêtes, R1 intacte |
| 2026-12-23 | GUI v1 `0E764B0F…E5724C`, `0C999B07…A5918D` | Scripts du paquet vérifiés par SHA, sans `%TEMP%` ni `-EncodedCommand` | Defender 0 ; parité sur refus ; VT 4/69 et 5/70 | Remplacée par v2 |
| 2026-12-23 | Console v1 `260B82BE…50F6F0` | Icône et métadonnées | VT 4/70 (+3) | Rejetée |
| 2026-12-23 | GUI v2 `B7F4EA60…D1793C` + 2 `.cmd` | PE unique, lanceurs texte lisibles | Defender 0 ; VT 5/70, 0/62, 0/62 | Candidat isolé, cycle réel à qualifier |
| 2026-12-23 | GUI v3 `DA5E015F…9158FC` | Bannière hors du PE, Roslyn, manifeste `asInvoker` | Defender 0 ; parité v2 ; VT **1/70** (CrowdStrike 60 %) | Remplace v2 ; candidat isolé, cycle réel à qualifier |
| 2026-12-23 | GUI v4 `67126575…3AFCA0` | DPI au manifeste, date réelle, métadonnées | Defender 0 ; parité ; VT 2/70 (CrowdStrike 70 %, SecureAge) | Non retenue ; remplacée par v5 |
| 2026-12-23 | GUI v5 `93029AFB…F4D1FB` | Icône unique, choix par entrée standard sans fichier temporaire | Defender 0 ; parité ; VT **0/70** | **Retenue, figée** ; cycle réel à qualifier |
| 2026-12-23 | Splash v1 `7A2D8C63…AA9841` | Icône projet, sans regex, `/MD`, `/guard:cf` | Defender 0 ; faux jeu OK ; VT 1/70 (Trapmine, faible) | Retenu, essai Steam à faire |
| 2026-12-23 | Splash v2 `A152A58C…6B9B92` | Retrait des modes de test | Defender 0 ; faux jeu OK ; VT 2/70 (Microsoft, SecureAge) | Non retenu |
| 2026-12-23 | WeiDU `204EA856…26BE3F` | Voie 1 : adopter le moteur 251 recompilé sans UPX + patch registre (binaire Autoroll/Portraits) ; staging `release-inputs/weidu-251/`, inventaire source 251, delta documenté. Scripts r1 non modifiés | VT 0/70 (déjà établi) ; sans UPX, WeiDU/BG2Main.Exe/.tp2 présents, aucune marque | Candidat retenu, cycle WeiDU en jeu + réintégration GPL à finaliser |
| 2026-12-23 | Splash v3 `64213A26…398DC5` | iostream retiré, API Documents actuelle, message bilingue, métadonnées, CET | Defender 0 ; parité ; VT **0/70** | **Retenue, figée** ; essai Steam réel à faire |
| 2026-12-23 | Options v2 `55268799B5ACCE21185D36E8A8C0C5D8A3F64296358459A5067E448F046B4B1F` (41 472 o, `.work/antivirus-r1-options-20261223-v2/`) | `/MD` au lieu du CRT statique, stdio au lieu de `fstream`, chemins > `MAX_PATH` lus (bug corrigé), copyright, `/guard:cf`, `/CETCOMPAT` | Defender 0 ; parité 28 cas sur faux moteur Lua, 9/9 lancements du worker ; VT [**0/70**](https://www.virustotal.com/gui/file/55268799b5acce21185d36e8a8c0c5d8a3f64296358459a5067e448f046b4b1f) | **Retenue, figée** ; jeu réel à qualifier |

Nouveaux essais : ajouter une ligne par variante, en indiquant son fichier/source, SHA, horodatage, moteur/version de signature disponible, compteurs et noms d'alertes, liens VT ou reçus éditeur, tests fonctionnels pertinents et décision. Les résultats historiques du tableau r1 restent inchangés.
