# Athkatla · carte HD en quatre tuiles

- [Carte assemblée](athkatla-carte-hd.png) · PNG RGB, 4608 × 3584.
- Source de cadrage · [montage-v2](../montage-v2/athkatla-carte-globale.png), 2304 × 1792.
- ImageGen · quatre régénérations indépendantes, guides de 1312 × 1056 et chevauchements de 320 px. Chaque inférence reçoit son guide, le panorama et les rendus jour natifs des districts correspondants.
- Sorties ImageGen autour de 1398 × 1125, recalées par points SIFT puis rééchantillonnées sur la grille d’export. Jonctions choisies dans les chevauchements et fondues à plusieurs échelles. La traversée au sud contourne la Sphère planaire agrandie. Les canaux du Temple reprennent les contours continus de la régénération nord-ouest.
- Contrôle visuel des jonctions, de la Sphère et des canaux. Recomposition des quatre PNG identique pixel par pixel à la carte assemblée.

| Tuile PNG · 2304 × 1792 | Origine X,Y dans la carte HD | Références natives |
|---|---:|---|
| [Nord-ouest](tuiles/athkatla-nord-ouest.png) | 0, 0 | `AR0900`, `AR0300` |
| [Nord-est](tuiles/athkatla-nord-est.png) | 2304, 0 | `AR1000`, `AR0500`, `AR0020` |
| [Sud-ouest](tuiles/athkatla-sud-ouest.png) | 0, 1792 | `AR0300`, `AR0700`, `AR0400` |
| [Sud-est](tuiles/athkatla-sud-est.png) | 2304, 1792 | `AR0400`, `AR0800`, `AR0500` |
