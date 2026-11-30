# Site public

## Autorité

| Élément | Valeur |
|---|---|
| Production | `https://bg2hd.gaurox.dev/` |
| Dépôt source unique | `https://github.com/Gaurox/bg2-hd-website.git` |
| Checkout local | `config://website_checkout` |
| Racine statique | racine du dépôt source, jamais un sous-dossier `website/` |

`config://website_checkout` est résolu par `config/workspace-paths.local.json` ou
`BG2HD_WEBSITE_ROOT`. Le dépôt BG2 principal reste l'autorité des inventaires, décisions, QA et
manifests ; le site contient seulement une présentation et des relevés copiés manuellement.

## Préflight obligatoire

```powershell
$siteRoot = python -c "from pipeline.scripts.workspace_paths import get_path; print(get_path('website_checkout', required=True))"
git -C $siteRoot rev-parse --show-toplevel
git -C $siteRoot remote get-url origin
git -C $siteRoot status --short
```

Attendus : checkout résolu, remote `Gaurox/bg2-hd-website`, état Git inspecté avant édition.

## Emplacements interdits

- `BG2_Upscale/website/` dans tout checkout du projet principal ;
- toute copie de site sous `H:` ;
- tout clone temporaire comme source de travail.

Le dépôt nu `H:/logiciels/BG2_Upscale/depot-git.git` est un historique du projet principal, pas
une source du site. Ne pas extraire son ancien répertoire `website/`.

## Modification et publication

1. Modifier uniquement le checkout `config://website_checkout`.
2. Conserver les pages EN/FR synchronisées et les URLs canoniques sans extension.
3. Lire `README.md` et `SEO_GOOGLE.md` dans le dépôt du site.
4. Ne jamais déduire les chiffres Progress : les recopier depuis les autorités du projet principal.
5. Aucun commit, push ou déploiement sans demande explicite.
6. Après publication, vérifier `/`, `/fr/`, `/progress`, `/fr/progress`, `/gallery`,
   `/fr/gallery`, `/robots.txt`, `/sitemap.xml` et une URL inexistante.

## Reprise — refonte de l’accueil, en cours (2026-11-30)

- Refonte FR intégrée localement dans `config://website_checkout/fr/index.html`. En attente de
  finalisation et de publication. L’accueil public est encore l’ancienne version.
- Fichiers prêts pour la reprise : `fr/index.html`, `assets/css/home-fr.css`, `assets/js/home-fr.js`,
  `assets/images/home-fr/`, `assets/videos/home-fr/`, entrée `/fr/` de `sitemap.xml`.
  `fr/prototype-accueil/` est le brouillon local conservé avec `noindex`, à exclure de la publication.
- Vérifié en local : titre SEO validé, canonical `/fr/`, `hreflang` réciproques dans les six langues,
  JSON-LD, aperçu de partage Athkatla, liens et médias. Cinq boucles automatiques muettes à l’écran,
  dont les cascades en grand. Image mobile 149 Ko, boucle de Lum 1,9 Mo.

À reprendre :

1. Faire la dernière revue de l’accueil FR sur mobile et ordinateur. Vérifier la fraîcheur de
   l’encart d’actualité et de l’état du patch avant publication.
2. Reprendre le chargement mobile. LCP médian de 3,5 s sur trois essais Chrome locaux à 1,6 Mbit/s
   avec cache froid. Vérifier la contribution de la bannière, puis remesurer sur le site public
   après publication.
3. Adapter ensuite les accueils EN, DE, ES, PL et KO. Conserver les URL, titres SEO, balises de langue
   et styles du reste du site. Vérifier les textes, menus, liens et libellés de lecture dans chaque langue.
4. À la demande de publication, inclure les médias utilisés et vérifier les routes et balises du site
   public. Dans Search Console, inspecter `/fr/` puis demander sa réexploration. Faire de même pour
   chaque autre accueil lors de sa mise à jour. Le sitemap public a déjà été soumis.

## Nettoyage du 5 septembre 2026

Les copies physiques `G:/AI/BG2_Upscale/website/`,
`H:/logiciels/BG2_Upscale/projet/website/` et le clone temporaire de publication ont été retirés
après comparaison avec le dépôt source. Elles ne doivent pas être recréées.
