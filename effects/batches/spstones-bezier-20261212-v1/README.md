# SPSTONES · Bézier 31 · Steam dev validé 2026-12-12

- [QA utilisateur](acceptance.json) · [installation et sauvegardes](installation.json) · [contrat des 70 textures et du BAM](contract.json).
- Potrace `alphamax=1.334`, `opttolerance=0.1`, couverture 8×8. Tracé des 35 clés avant mélange temporel, réduction BOX pondérée par l’alpha vers le ×2 RGBA droit. 70 phases à 30 i/s, cycle unique de 7/3 s.
- BAM `127×149`, centre `64,85`. Palette, indices, positions monde, cycles et lookup natifs vérifiés. Textures `254×298`.
- Décision utilisateur du 2026-12-13 · Peau de pierre seule retenue pour les contours. Les 38 autres sorts sont revenus à leur upscale d’avant les essais sur Steam dev. [Périmètre et restauration](release-scope.json).

## Projection après r5

```powershell
python effects/batches/spstones-bezier-20261212-v1/derive.py --output .work/spstones-bezier-release-inputs
```

- Sorties dans un dossier neuf · `SPSTONES.bam`, `EFX4-SPSTONES-frame000..069.rgba`. Le script vérifie les SHA-256 des 71 sorties contre Steam dev. Sources locales · runs SeedVR ×4 et Apollo30 identifiés dans le script, dépendance Potrace du projet.
- Remplacer ensemble le BAM porteur du composant Effets 4100 et les 70 backings de `SPSTONES`. Registre v4 · échelle 2 pour `SPSTONES`, dimensions logiques `127×149` pour ses 70 entrées, mêmes tables de cycles et de phases.
- Reconstruire les liaisons stockage → crops → tiles → shared tiles et le manifeste depuis **le pack du candidat**. Le stockage lie le registre octet pour octet. Comparer les entrées hors `SPSTONES` au candidat de départ, et les 70 textures décodées ainsi que le BAM au [contrat](contract.json).
- Sur le paquet Steam, tester le lancement de Peau de pierre ou `C:Eval('CreateVisualEffectObject("SPSTONES",Player1)',0)`. Vérifier installation neuve, mise à niveau et retrait du composant Effets.
- Contrôle ciblé du paquet après projection · comparer à la [r5](../../../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r5.json) les textures, le registre et les BAM des 38 sorts, ainsi que l’absence d’ajout ou de remplacement des VVC d’essai. Vérifier les 70 empreintes et le BAM de Peau de pierre.

```powershell
python effects/batches/spstones-bezier-20261212-v1/verify_projection.py <r5.zip> <candidat.zip>
```
