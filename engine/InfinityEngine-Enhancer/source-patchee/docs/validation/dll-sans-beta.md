# DLL sans restes de la bêta · 2026-12-25

- Motif : DLL r9 `F069E829…` signalée 1/70 sur VirusTotal (Microsoft `Wacatac.B!ml`). Lien causal avec le code retiré **non démontré** : la DLL r1 à r8 `CF386A23…` le contenait aussi, à 0/70.
- Candidate : `releases/BG2-HD-Upscale/release-inputs/renderer-sans-beta-20261225-v1/InfinityEngine-Enhancer.dll`, `00A9D2573D38FEB004C2C0CE0E012998EB9FFEF3AFAAAEEE31A4600827C5F83F`, 3106816 o. [Manifeste](../../../../../releases/BG2-HD-Upscale/manifests/renderer-sans-beta-20261225-v1.json). Build `.work/installer-hardening-20261225-v1/build.cmd`, mêmes options et registre eau que la r9.

| Retiré ou changé | Effet pour le joueur |
|---|---|
| `beta_overlay.*` : bouton « Report a Bug », interception de la souris, lancement de `BG2HD-BetaReport.exe` | Aucun : actif seulement si ce programme est présent, absent depuis la 1.0.0 r1 |
| `startup_shell.cpp` : surveillant de plantage, bannière GDI+, console du loader masquée toutes les 500 ms | Aucun par Steam : `BG2HD-Splash.exe` s'en charge, ce code s'arrêtait déjà. `InfinityLoader.exe` lancé à la main : console visible, sans bannière |
| Touche F9 (rejouer le pont-levis d'AR1300 / AR1304), lue par `GetAsyncKeyState` | Raccourci de mise au point perdu ; export de diagnostic conservé |
| F10 (réglage de mise au point, coupé par défaut) : `GetKeyState` | Aucun |
| `version.rc` : nom, description, version ; chemin de compilation retiré (`/PDBALTPATH`) | Propriétés du fichier lisibles dans Windows |

- Conservé : une seule partie à la fois, icônes et identité de la fenêtre dans la barre des tâches.
- Fonctions système retirées, dont `CreateProcessW`, `GetAsyncKeyState`, `SetCapture`, `GetConsoleWindow`, `AllowSetForegroundWindow` et tout `gdiplus.dll`. Seul ajout : `GetKeyState`. Exports identiques.
- Vérifié : `iee_tests` réussi ; `verify_dll_contract` réussi ; Defender local, aucune menace.
- **VirusTotal (2026-12-25) : [1/70](https://www.virustotal.com/gui/file/00a9d2573d38feb004c2c0ce0e012998eb9ffef3afaaaeee31a4600827c5f83f), même alerte Microsoft `Trojan:Win32/Wacatac.B!ml` que la r9.** Le nettoyage ne la fait pas tomber : les restes de la bêta n'en sont pas la cause. Cause non identifiée ; la DLL `CF386A23…`, à 0/70, a été analysée le 2026-12-23, pas depuis.
- **Essai en jeu automatique (2026-12-25, RTX 5090, EEex 1.2.0)**, copie `backups/compat-tests/2026-12-25-eeex-131/`, dossier `suite-dll-sans-beta-02` : X01–X05, six modules, 15/15 branches ; 0 échec, 0 avertissement nouveau, 0 événement HD perdu face à r3, r7 et r9. Cadence égale à la r9 : médiane 58,2 i/s (58,3), 22 592 attentes, 0 repli, P95 du retard ≤ 0,560 ms (0,552). `suite-dll-sans-beta-01` : arrêtée à 86 s, fenêtre du jeu passée derrière une autre ; jeu toujours ouvert, à ne pas compter.
- Démarrage par `Baldur.exe` : image d'accueil, aucune console visible, icônes et barre des tâches en place. Second lancement refusé par `Baldur.exe` ; par `InfinityLoader.exe`, refusé aussi, un chargeur et sa console restent ouverts, à l'identique avec la DLL r9.
- Copie d'essai remise avec la DLL r9 après l'essai.
- **Non fait** : regard de l'utilisateur en jeu ; EEex 1.3.1 avec cette DLL ; autre carte graphique ; intégration (empreinte de la DLL épinglée dans les manifestes, voir `PINNED` dans `project_eeex_131.py`).

## v2 · 2026-12-26 · livrée dans la 1.0.0 r10

- `releases/BG2-HD-Upscale/release-inputs/renderer-sans-beta-20261226-v2/InfinityEngine-Enhancer.dll`, `2A3AA91CA7CFD34A730CF434FF7CAC7D309441436DAD813C0D40638A39B55B87`, 3120128 o. [Manifeste](../../../../../releases/BG2-HD-Upscale/manifests/renderer-sans-beta-20261226-v2.json). Contient tout le nettoyage v1.
- DLL r8 `CF386A23…` réanalysée sur VirusTotal le 2026-12-26 : 0/58, Microsoft compris, alors que la r9, presque identique, est signalée. Verdict statistique sans doute proche du seuil ; aucune fonction précise désignée.

| Retiré ou ajouté en v2 | Effet |
|---|---|
| `startup_shell.cpp` : énumération des programmes, `OpenProcess`, arrêt du chargeur au second lancement. L'autre partie est retrouvée par une marque sur sa fenêtre (`BG2HD.GameWindow`) | Second lancement direct et double lancement rapide (2 s) : même résultat qu'avec la r9 |
| `shader_diagnostics.cpp` : `dbghelp` (noms de symboles) ; `hooks.cpp` : pile d'appels du diagnostic MDR1 | Journaux de mise au point moins détaillés |
| Control Flow Guard et somme de contrôle PE | Protection standard ; Windows ne l'applique que si `BaldurReal.exe` la prend en charge, non vérifié |

- Restent, nécessaires : `VirtualProtect`, `SuspendThread`, `SetThreadContext`, `Thread32First` (MinHook, crochets de rendu). `TerminateProcess` vient de la bibliothèque C.
- Double lancement en 2 s : boîte d'erreur `InfinityLoader.exe`, déjà présente avec la r9.
- Vérifié : `iee_tests`, Defender local sans menace. Parcours `suite-dll-v2-01` **incomplet** : étapes principales et six modules joués, arrêt à 90 s car la fenêtre n'a pas repris le premier plan (même arrêt qu'en v1-01, cause non établie) ; **0/15 branches jouées** ; aucun avertissement nouveau.
- **VirusTotal (2026-12-26) : [0/68](https://www.virustotal.com/gui/file/2a3aa91ca7cfd34a730cf434ff7cac7d309441436dad813c0d40638a39b55b87), Microsoft compris.** Toute recompilation change l'empreinte et peut changer ce verdict : intégrer ce fichier tel quel.
- Tests acceptés en l'état par l'utilisateur le 2026-12-26, puis complétés le même jour : parcours 15/15 avec EEex 1.2.0 (r10 installée) et 1.3.1, 0 régression, 0 repli ; [détail](../../../../../releases/BG2-HD-Upscale/docs/historique/RELEASES_1.0.0.md#r10--dll-sans-bêta-et-notices-publiques--2026-12-26). Arrêt du premier passage : cause probable, une fenêtre du navigateur au premier plan. Non fait : autre carte graphique.
