# Startup shell dans la DLL (2026-12-15)

Remplace `BG2HD-Splash.exe` (shim `Baldur.exe`, détecté `Trojan:Win32/Bearfoos.B!ml` par Defender le 2026-12-14).
`Baldur.exe` = copie octet pour octet d'`InfinityLoader.exe` ; aucun exécutable BG2 HD dans la chaîne de lancement.

| Fonction du shim | Reprise | Écart restant |
|---|---|---|
| Bannière `BG2HD-Startup.png` + badge beta cliquable | `src/iee/startup_shell.cpp`, fenêtre GDI+ jusqu'à la fenêtre `SDL_app` | apparaît ~1–3 s après le clic (init DLL), pas immédiatement |
| Console InfinityLoader masquée | conhost `SW_HIDE` ; Windows Terminal : fenêtre hôte masquée si son titre = chemin du loader ; re-vérifiée toute la session (500 ms) | console visible ~1–3 s au lancement |
| Rapporteur beta `--watch` | `BG2HD-BetaReport.exe --watch <pid du jeu>` | — |
| `InfinityLoader-startup.log` | `InfinityLoader.ini` → `LogFile=InfinityLoader-startup.log` | 2e lancement hors Steam : dialogue loader « unable to open log file » (fichier tenu par la 1re instance) |
| Icônes + identité barre des tâches | `WM_SETICON` depuis `BaldurReal.exe`, AppUserModel `BG2HD.BaldursGateIIEnhancedEdition`, relance `steam://rungameid/257350` | icône de relance = `BaldurReal.exe,0` (plus l'icône BG2 HD rognée) |
| Une seule instance | mutex `Local\BG2HD.Game.Instance` ; 2e instance : focus de la 1re, fin du loader et du jeu | Steam bloque déjà « Jouer » ; voir ligne log |
| Message si le loader échoue | — | la console reste visible et montre l'erreur du loader |

Ancien montage (splash → InfinityLoader → jeu) détecté par le processus grand-parent : la DLL n'intervient pas.

DLL `3E13264B3AEC5D0EC87E64C0908B3C3E70C1B3CC43B7BD8363A384AB85325022` (build `.work/startup-shell-20261215-v1`,
analyse Defender locale propre, `iee_tests` verts). Installée sur Steam dev le 2026-12-15 :
`py -3.11 -B pipeline/recipes/startup-shell-20261215-v1/install.py install|restore` (restore → DLL `42A1C683…` + INI).
Vérifié par lancement direct : terminal masqué à t≈3 s, bannière puis fenêtre du jeu à t≈8 s, rapporteur actif,
fenêtre décorée. QA en jeu par l'utilisateur à faire.

## Retester le splash (prochaine release)

Décision utilisateur 2026-12-15 : startup shell validé pour l'instant ; retester `BG2HD-Splash.exe` à la prochaine
release pour voir s'il peut être gardé. Jeu, InfinityLoader et Steam fermés.

1. **Binaire.** Ne pas lire/hasher l'ancien binaire hors test (Defender le met en quarantaine à la lecture,
   hash `0794CA92…`). Sources : `engine/InfinityLoader/startup-splash/` (CMake, VS2019 x64) → nouveau hash à tester ;
   ou restauration depuis Sécurité Windows → Historique de protection (action utilisateur).
   Copie archivée : `releases/BG2-HD-Upscale/release-inputs/startup/alpha.17/BG2HD-Splash.exe`.
2. **Avant de lancer** : `MpCmdRun.exe -Scan -ScanType 3 -File <exe> -DisableRemediation`. Une détection statique = arrêt.
3. **Mise en place** : copier l'exe en `Baldur.exe` (garder `BaldurReal.exe`, `BG2HD-Startup.png` présent).
   Mettre `LogFile=` (vide) dans `InfinityLoader.ini` : le splash redirige déjà la sortie vers
   `InfinityLoader-startup.log` en écriture exclusive, sinon le loader échoue (« unable to open log file »).
   La DLL `startup_shell` détecte le montage splash (grand-parent `Baldur.exe`, parent `InfinityLoader.exe`) et
   s'efface : pas de bannière en double, aucune recompilation nécessaire.
4. **Test** : plusieurs lancements Steam avec le pack de sprites installé (la détection du 2026-12-14 est tombée au
   1er lancement après le pack, en exécution, verdict « Concret »). Contrôler `Get-MpThreatDetection` après chaque lancement.
5. **Si détecté** : ne PAS relancer via Steam (`Baldur.exe` absent → Steam retélécharge `Baldur.exe`, `chitin.key` et
   37 films). Remettre `Baldur.exe` = copie d'`InfinityLoader.exe` et `LogFile=InfinityLoader-startup.log`.
   Si Steam a déjà réparé : `chitin.key` ← `bg2hd/state/map-opening/chitin.key`, films ← sources du manifeste
   `bg2hd/manifests/movie-release-candidate.json` (SHA-256 vérifiés), comme le 2026-12-15.
6. **Release** : un splash gardé exige au minimum un build sans icône/titre officiels, avec infos de version ;
   la vraie garantie reste la signature de code (décision utilisateur).
