# BG2 HD · Cadence bêta 60 FPS (2026-12-22)

- Décision utilisateur : version moteur validée pour la bêta après test Steam dev.
- BG2EE 2.7.3.0, EEex 1.2.0 officiel `ADC09B72951A28FED7B56CA1EBA530F54C90505A495432F97401EA3C9B19A4C9`, rendu 60 FPS, simulation 30 Hz.
- DLL acceptée `CF386A231D4EEA236B087CE28EB72B9C646C1BA94060397F67E9BC9F6B38A00D` (3 173 376 o). Build `.work/eeex-precise-frame-wait-60fps-20261222-v1/runtime-build/`, `iee_tests` passé ; rollback DLL `9C908B43…` dans `before/`.

## Modifications cumulées

| Périmètre | Contrat |
|---|---|
| `core/creature_interpolation_clock.h`, `hooks.cpp` | Horloge QPC échantillonnée une fois par présentation, phases visuelles 30 Hz et demi-déplacement cohérent des sprites/équipements. Synchronisation indépendante du nombre d'images présentées. |
| `creature_sprite_x2.*`, `core/creature_pose_prefetch.h`, `game/build_manifest.*` | Préchargement métadonnées MDR1 et poses native/HD ; priorité aux personnages visibles et voisins du viewport, équipement et armes ; budget borné et repli natif. Générique par carte. |
| `biglogo_ui_upscale.*` | Préparation anticipée des atlas privés d'interface (HUD, dialogues, petites pages) ; file asynchrone et cache différé 128 Mio, budget petites pages 112 Mio. |
| `frame_hook.*`, `game/build_manifest.*` | Deux appels SDL_Delay d'EEex dans `Override_Update`, signatures et slot `0x131BE8` vérifiés ; timer Windows haute résolution, échéances et attente active EEex conservées. Repli original si système/signatures incompatibles ; journal `EEex precise wait perf`. |
| `InfinityLoader/patches/BG2HD_TooltipHover_Patch.lua` | Hover natif et délai QPC sur les menus ; TAB/infobulles monde conservés, voir [qualification dédiée](eeex-tooltip-uncapped-fps.md). |

Les essais de lecture anticipée sur les pages de carte ont été retirés (régression décor noir) ; aucun cache disque de carte 1,3 Gio distribué. Les assets r15 restent identiques.

## QA Steam dev · 12:50:01–12:51:06

- Timer installé ; 4 469 attentes, 0 échec, retard moyen 0,285 ms, P95 par fenêtre 0,507–0,548 ms, max 0,753 ms.
- 60,0 FPS/16,67 ms en régime stable ; 3 635 intervalles, moyenne globale 55,9 FPS chargements compris. P95 16,76–17,20 ms sur plusieurs fenêtres stables. Pics de ressources et transitions AR0602/AR0603/AR0700 conservés.
- Infobulle 516,2 ms pour 500 ms configurées ; aucune erreur renderer. Sept avertissements composition créature avec repli BAM natif. Simulation 30 Hz vérifiée dans le profil, cadence logique directe non mesurée.
- Compatibilité : moteur officiel EEex conservé ; FPSUnlock tiers analysé statiquement, DLL externe jamais chargée.
