# BG2 HD Visual Project — Beta 2 r15 map reinstall hotfix v1

## Installation / English

1. Close Baldur's Gate II and InfinityLoader.
2. Extract this ZIP into the BG2EE game directory containing `setup-bg2hd.exe` and `bg2hd/`. Allow replacement of the four existing TPH files.
3. Run the existing BG2 HD installer again with your original selection. A missing map component can now be installed even if its script already contains the HD changes.

Affected maps: AR2100 (2650), AR1504 (3290), AR1512 (3370), AR3021 (3960).

The fix preserves the original and HD script results and rejects unexpected or ambiguous script changes. Successfully installed maps need no forced reinstall. If a previous incomplete installation left files behind, WeiDU preserves that preexisting state on uninstall; the hotfix cannot reconstruct an unknown earlier backup.

## Installation / Français

1. Fermez Baldur's Gate II et InfinityLoader.
2. Extrayez ce ZIP dans le dossier du jeu BG2EE contenant `setup-bg2hd.exe` et `bg2hd/`. Acceptez le remplacement des quatre fichiers TPH.
3. Relancez l'installeur BG2 HD existant avec votre sélection initiale. Un composant de carte manquant peut maintenant être installé même si son script contient déjà les modifications HD.

Cartes concernées : AR2100 (2650), AR1504 (3290), AR1512 (3370), AR3021 (3960).

Les cartes déjà installées ne nécessitent aucune réinstallation forcée. Le correctif conserve les résultats des scripts et refuse les changements inattendus ou ambigus. Si une ancienne installation incomplète a laissé des fichiers résiduels, WeiDU restaure cet état préexistant lors du retrait ; le correctif ne peut pas reconstituer une ancienne sauvegarde inconnue.

Test : WeiDU v249, cycles isolés installation, réinstallation, retrait, reprise de script HD préexistant et conflit ambigu, 4/4.
