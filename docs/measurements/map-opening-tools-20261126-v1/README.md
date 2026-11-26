# Banc de retour de carte · scripts conservés

Exécution depuis la racine du dépôt. Les analyseurs reprennent des captures existantes, sans lancer le jeu. Les lanceurs réutilisent la copie privée `.tmp/map-opening-vanilla-20261126-v1/`, ses scripts `closing_trial.py` et `bif_trial.py`, ses banques TIS/WED et son profil Documents isolé. Captures brutes, DLL et copie du jeu restent sur le poste de mesure.

| Lot | Lanceur | Analyseur |
|---|---|---|
| [AR0700, deux clics](../map-opening-pilot-20261126-v2/README.md) | `recenter_ar0700.py` | `verify_recenter.py` |
| [AR1000 à 30 images/s](../map-opening-pilot-30fps-20261126-v1/README.md) | `return_30fps.py` | `verify_30fps.py` |
| [AR1000, copies préparées](../map-opening-worker-20261126-v1/README.md) | `return_worker.py` | `verify_worker.py` |
| [AR1000, sélection au clic](../map-opening-dynamic-20261126-v1/README.md) | `probe_return_camera.py`, `return_dynamic.py` | `verify_dynamic.py` |
| [Comparaison finale à deux clics](../map-opening-double-click-20261126-v1/README.md) | `return_dynamic.py --double-click --phases` | `verify_double_abba.py` |

Le [patch du prototype](../map-opening-dynamic-20261126-v1/prototype.patch) et la [sonde](../map-opening-double-click-20261126-v1/sonde.patch) s’appliquent à la copie moteur sous `.tmp/map-opening-dynamic-20261126-v1/source/`. `return_dynamic.py --data` y génère `return_trial_data.h` avant compilation. Chaque analyseur accepte `--help`.
