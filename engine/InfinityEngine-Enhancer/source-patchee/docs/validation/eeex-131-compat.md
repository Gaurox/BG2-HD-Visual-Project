# EEex 1.2.0 et 1.3.1 · attente 60 FPS (2026-12-25)

- État : compilé, `iee_tests` passé ; parcours automatique complet avec EEex 1.3.1 et 1.2.0 (2026-12-25) ; livrée dans la 1.0.0 r9 ; « Tout est correct » (utilisateur, 2026-12-25) avec la 1.2.0 sur Steam ; 1.3.1 non regardée par l'utilisateur. Remplace la DLL `CF386A23…` de [la cadence 60 FPS](eeex-60fps-beta.md).
- DLL `F069E829D01B135E614011EE57BA842D2EE0F2CB5F32267AC8A3F42D9AFE1AC1` (3 173 888 o) : `releases/BG2-HD-Upscale/release-inputs/installer-eeex-131-20261225-v1/renderer/`. Build `.work/eeex-131-compat-20261225-v1/build.cmd` ; registre eau `build/beta2-r10/water-registry.json`.
- Seul changement : `EeexFramePacingRuntime` (`game/build_manifest.*`) ne contient plus d'adresses d'`EEex.dll`. `frame_hook.cpp` cherche les deux attentes par signature (une seule occurrence exigée), lit le slot appelé (`core::indirect_call_slot`) et exige le même slot pour les deux, en section RW non exécutable, contenant encore le `SDL_Delay` du jeu. Sinon : attente EEex d'origine et journal `scheduler signature mismatch`.

| `EEex.dll` | Attentes (RVA) | Slot |
|---|---|---|
| 1.2.0 `ADC09B72…` | `0x350AF`, `0x35238` | `0x131BE8` |
| 1.3.1 `62E110A2…` | `0x370FF`, `0x37288` | `0x136D08` |

- Tableau obtenu en lisant les deux binaires officiels (dépôt GitHub d'EEex, étiquettes `v1.2.0` et `v1.3.1`) ; avec la 1.3.1, le jeu lancé trouve les deux attentes (`EEex precise frame wait installed`). Idem avec la 1.2.0.
- La source précédente recompilée ici donne la même taille que la DLL r8, pas les mêmes octets : ne pas attendre une empreinte reproductible.

## Parcours automatique · RTX 5090 · 2026-12-25

Copie `backups/compat-tests/2026-12-25-eeex-131/`, X01–X05, six modules, 15 branches, comparés à r3 (`suite-all-02`, `-03`) et r7 (`suite-all-r7-01`).

| EEex | Résultat | Cadence (journal de performance) |
|---|---|---|
| 1.3.1 · `suite-131-01` | 14/15 branches ; `worldmap` arrêtée par l'embuscade aléatoire AR0046, rejouée OK (`worldmap-131-02`). Aucun événement HD perdu ; seul avertissement signalé, créature `0x7F09`, qui avertit aussi dans le passage r7 | `perf-131`, quatre branches : 60,0 i/s stable, 3 055 attentes, 0 repli, P95 du retard ≤ 0,543 ms |
| 1.2.0 · `suite-120-01` | 15/15 ; 0 échec, 0 avertissement nouveau, 0 événement perdu | parcours entier : 60,0 i/s stable, 24 247 attentes, 0 repli, P95 ≤ 0,552 ms |

- Fenêtres de 5 s sous 60 i/s : chargements et téléportations du parcours compris ; pas de comparaison avec la r7, jouée sans journal de performance.
- Non couvert : infobulles, options EEex, défilement et marche jugés à l'œil, autres cartes graphiques.
