# Character RIFE 30 FPS · guerrière humaine équipée `0x6110`

- Sources xBR ×2 + Q3M K6 Character du [lot mondial](../../../output/characters-xbr-gpu-q3m-cpu-20261207-v1/README.md).
  Catalogue parent Steam dev `484FF03A…`, reçu `.work/chfb1g11-rife-6110-steam-dev-20261214-v1/installation.json`.
  La marche `CHFB1G11` validée est reprise à l'identique.
- Périmètre monde. Quatre corps/armures, armes principales et secondaires, boucliers et casques compatibles.
  Inventaire des [familles et objets](../../../sprite/families/playable-characters/6110-human-female-fighter/research/palette-q3m-p3-20261001-v3-full-6110/scope.json).
  Le stock `WQNH6*` est réservé aux attaques internes, `WQNZW*` aux ailes incompatibles et les mannequins à l'inventaire.
- Pipeline : deux poses alignées sur les ancres → RIFE v4.26 à mi-course en REF → mêmes champs de mouvement
  appliqués aux six palettes : REF, DEFAULT et LATIN1–4 → choix Q3M K6 dans la classe de matière du guide
  transporté → SDF du corps, ombre source, recadrage au rectangle natif gauche.
- Natifs V6 conservés bit à bit dans une feuille V7 profil Character 9/règle 3 sous enveloppe V10.
  Le partenaire 0 égale le successeur V6, les autres partenaires sont neutralisés.
  Le catalogue crée des routes privées pour `0x6110`. L'ordre, les centres, les cycles et les alias natifs sont préservés.
- Les jonctions entre cycles sont ignorées. Fermeture des banques de marche et des banques de repos/combat
  identifiées dans `inventory.closure`. Les transitions avec un emplacement vide, des poses identiques ou
  une couche sans silhouette après reconstructions gardent le rendu natif.
- Déduplication exacte des paires ordonnées de `I/F/géométrie` dans une ressource et réemploi inter-ressources
  borné en mémoire. Les sorties de chaque BAM et le chronomètre d'essai sont conservés dans le dossier du run.

Depuis la racine, avec Python 3.11, PyTorch CUDA, ONNX, TensorRT CUDA 12, NumPy et SciPy :

```powershell
$env:PYTHONPATH=".work/rife-trt-20261214-deps;pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
$env:OPENBLAS_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
$recipe="pipeline/recipes/character-rife-6110-20261214-v1"
python -B "$recipe/inventory.py"
python -B "$recipe/build_engines.py" 128 192 256 384
python -B "$recipe/produce.py"
python -B "$recipe/assemble.py"
python -B "$recipe/check_equipped.py"
```

Le moteur `256×256` du pilote de marche peut servir si le moteur correspondant est absent du nouveau run.
Le test d'alignement couvre trois combinaisons d'équipement, avec composition hors jeu à ordre indicatif.
`assemble.py` vérifie les plans/lookup natifs et les routes hors `0x6110`, puis prépare
`assembled/probe-assets` et `assembled/probe-oracle.txt` pour `iee_creature_interpolation_probe.exe`.
Utiliser une sonde construite avec le plafond logique x2 Character de 192 Mio pour `WQNFSG1` et `WQNFSOG1`.
Ces commandes ciblent le catalogue et les chemins de ce run. En cas de reprise, `produce.py` saute les BAM
dont le reçu individuel existe. Pour reproduire un run déjà assemblé, utiliser un nouveau dossier.

Installation Steam dev, jeu et InfinityLoader fermés : `py -3.11 -B "$recipe/install.py" install` ou `restore`.
Exige le catalogue `484FF03A…` et la DLL `B5C2C936…` actifs. Installe le catalogue, les 627 feuilles et la DLL
`710490EB…` en une transaction. Pointeur : `.work/character-rife-6110-complet-20261214-v1/steam-dev-installation.json`.
Le module partagé `install_renderer_candidate.py` n'accepte pas `iee-assets/creature-sprites/*` : `install.py`
étend localement `managed_path` au catalogue et aux feuilles `CreatureSprites-XN-<SHA>.registry`.
