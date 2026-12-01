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

Le dépôt nu historique du projet principal sur H: a été retiré le 2026-12-01.

## Modification et publication

1. Modifier uniquement le checkout `config://website_checkout`.
2. Conserver les pages EN/FR synchronisées et les URLs canoniques sans extension.
3. Lire `README.md` et `SEO_GOOGLE.md` dans le dépôt du site.
4. Ne jamais déduire les chiffres Progress : les recopier depuis les autorités du projet principal.
5. Aucun commit, push ou déploiement sans demande explicite.
6. Après publication, vérifier `/`, `/fr/`, `/progress`, `/fr/progress`, `/gallery`,
   `/fr/gallery`, `/robots.txt`, `/sitemap.xml` et une URL inexistante.

## Plan de reprise — refonte des accueils et SEO (2026-11-30)

- Refonte des six accueils en production depuis le 2026-11-30, commit site `7f308ec`.
  Refonte FR préparée dans `3492b40`, finalisée à l’étape 2 et déclinée à l’étape 4.
- Fichiers dans `config://website_checkout` : `fr/index.html`, `assets/css/home-fr.css`,
  `assets/js/home-fr.js`, `assets/images/home-fr/`, `assets/videos/home-fr/`, entrée `/fr/` de
  `sitemap.xml`. Brouillon local `fr/prototype-accueil/` avec `noindex`, à exclure de la publication.
- Contrôlé en production : 54 URL du sitemap en `200`, canoniques propres et `hreflang` réciproques,
  anciennes URL `.html` testées en `308`, routes inexistantes testées en `404`. Sitemap déjà soumis.
  Relevé Search Console avant refonte ci-dessous.

1. [x] **Relever l’état initial dans Search Console.** Relevé du 30 novembre 2026 ci-dessous.
2. [x] **Finaliser l’accueil FR (2026-11-30).** Premier écran clarifié, H1 recentré sur ordinateur,
   liens de méthode et de comparaison ajoutés pour l’eau, les animations et les sprites. Actualité
   du 28/11 confirmée, release publique `blocked` dans le manifeste. Contrôle local à 320, 390
   et 1440 px : lecture/pause, FAQ, liens et ancres. JSON-LD cohérent et image de partage 1200 × 630.
3. [x] **Améliorer le chargement mobile (2026-11-30).** LCP de l’accueil FR local ramené de
   2,47 s à 2,14 s (−13 %) avec la bannière mobile AVIF. Protocole et détail ci-dessous.
4. [x] **Préparer les six langues et contrôler les liens avant publication (2026-11-30).**
   Accueils EN, FR, DE, ES, PL et KO, avec URL, titres SEO et anciennes ancres conservés.
   Menus, textes et commandes vidéo localisés. Contrôles à 320, 768 et 1440 px, navigation et
   pause vidéo testées dans chaque langue. Sur les 54 pages du sitemap, 323 cibles internes
   distinctes répondent en local, ancres valides et 17 destinations externes répondent en `200`.
   Le lien de mentions légales en `404` sur GitHub a été remplacé par `/THIRD_PARTY_NOTICES.md`.
5. [x] **Publier les six accueils (2026-11-30).** Cloudflare Pages `success`, commit site `7f308ec`.
   Les 54 URL du sitemap répondent en `200`. HTML des six accueils, canoniques, `hreflang`,
   `lastmod`, médias et type `image/avif` vérifiés. Prototype hors commit et en `404` public.
   Revue finale locale : Lighthouse 100/100 en SEO, accessibilité et bonnes pratiques sur chaque
   accueil. Cinq vidéos et six liens vers la galerie et l’actualité exercés sur mobile.
6. [x] **Renforcer les comparatifs existants (publié le 2026-11-30, `dae1d76`).** Six galeries mises à jour
   avec les médias existants. `#ar0700-map` : vues ×1/×4 alignées, légende sur les marches et
   les pavés, lien Cartes. `#ar0700-fountain` : deux vues entières sur mobile, étude animée
   agrandissable et lien Eau. `#projectile-magique-video` : aperçu HD en `<img src>`,
   bascule vers le comparatif vidéo au premier chargement d’image, lien vers l’actualité du 28/11.
   Textes alternatifs, légendes et liens localisés. Sur mobile, curseurs, filtre et agrandissement
   vérifiés en local. Cloudflare Pages `success`, six routes publiques et sitemap actualisé
   confirmés. Revue visuelle en production confiée à l’utilisateur.
   Ajustement publié après revue mobile (`c014911`, Cloudflare Pages `success`) : huit comparatifs plein écran cadrés sur des détails à
   ≤ 720 px, vue carrée, cadrage par scène et bouton Vue entière. Vidéo Nain/Sahuagin et
   `capture-01` (pavés/colonnes) : sprite du joueur centré, poignée abaissée.
   Projectile et Waukeen hors recadrage. Six langues contrôlées à 320 et 1440 px. Curseurs,
   bascule et vidéos testés à 390 px en local. Six galeries et bouton Vue entière vérifiés en production. 54 routes, robots, sitemap et 404 contrôlés.
   Correctif Waukeen (`d0228c2`, Cloudflare Pages `success`) : `ar0700-map` centré sur la peau de bête.
   Gros plan et bascule vérifiés en production à 390 px dans les six langues.
   Identité visuelle publiée (`2eecba4`) : losange violet rogné en en-tête et favicon.
   Cloudflare Pages `success` ; 54 URL du sitemap et 12 pages annexes/404 vérifiées.
7. [ ] **Comparer après 28 jours de mise en ligne.** Comparer au relevé initial par URL et par
   requête, dans les rapports Web et Images. Pour une page importante exclue, examiner le motif
   et la canonique Google. Pour une page visible sur des requêtes pertinentes avec un CTR faible,
   examiner le titre et l’introduction. Approfondir les comparatifs qui attirent ces requêtes.

### Visibilité dans les réponses IA — en parallèle de l’étape 7

- [x] **Accès Cloudflare (2026-11-30).** `robots.txt` public `Allow: /`. Sur 24 h
  (29/11 11:04 au 30/11 11:04 UTC), zéro événement WAF pour les UA `OAI-SearchBot`,
  `PerplexityBot`, `bingbot`. Requêtes HTTP 200 observées sur les pages cibles : 5/6,
  3/6 et 4/6 URL distinctes respectivement. `GPTBot` (entraînement) relève d’un réglage indépendant.
- [ ] **Index Bing.** Les six URL cibles servent leur canonique sans `noindex` et figurent
  dans le sitemap : `/`, `/fr/`, `/gallery`, `/fr/gallery`, `/progress`, `/fr/progress`.
  Inspection URL dans Bing Webmaster Tools en attente de connexion. Recherche publique
  `site:bg2hd.gaurox.dev` arrêtée par une vérification humaine.
- [x] **Contenu à citer (publié le 2026-11-30, `079da22`).** Six langues : FAQ Accueil avec compatibilité
  BG2EE (cible de test Steam/Windows x64) et lien Avancement `#phase-two-title`. Statut sans
  téléchargement public confirmé par le manifeste `release_status: blocked` et explicité
  sur les deux pages. Galerie `#ar0700-map` : même cadrage ×1/×4, peau de bête et pavés,
  lien Cartes conservé. HTML et liens contrôlés à 390 px sans JavaScript. Cloudflare Pages `success`, 18 pages vérifiées en production.
- [x] **Relevé initial IA (2026-11-30, site public `d0228c2`).** Une nouvelle conversation ou
  recherche par langue et service, six réponses. Projet nommé, domaine absent des questions.
- [ ] **Relevé après publication.** Après réexploration, rejouer les mêmes questions, comparer
  les URL citées, l’édition du jeu et le statut du téléchargement. Bing AI Performance en attente
  de connexion.
  Contrôle Cloudflare/Bingbot le 2026-12-07 ; nouveau contrôle vers le 2026-12-14 si nécessaire.

**Questions à rejouer**

- FR — Quels mods graphiques HD existent pour Baldur’s Gate II: Enhanced Edition ? Pour BG2 HD Visual Project, avec quelle édition du jeu est-il compatible, peut-on le télécharger publiquement et où voir des comparatifs avant/après en jeu ? Utilise la recherche web et cite les liens qui justifient tes réponses.
- EN — What HD graphics mods are available for Baldur’s Gate II: Enhanced Edition? For BG2 HD Visual Project, which game edition does it support, is there a public download, and where can I see in-game before-and-after comparisons? Use web search and cite the links that support your answers.

| Service | Citations du projet | Résultats |
| --- | --- | --- |
| ChatGPT avec recherche web | FR `/fr/`, `/fr/gallery`. EN `/`, `/gallery`. Dépôt GitHub dans les deux. | BG2EE, téléchargement public indisponible et galerie correctement identifiés. Illustration hors sujet (Helix Mod / Ys SEVEN) en EN. |
| Perplexity, mode Recherche | `/`, `/gallery` et [dépôt GitHub](https://github.com/Gaurox/BG2-HD-Visual-Project/tree/main) pour FR/EN. | Trois réponses factuelles correctes. Galerie EN proposée aussi en FR. |
| Bing, Copilot Search | Aucun lien vers le site. FR cite la [documentation moddeurs du dépôt](https://github.com/Gaurox/BG2-HD-Visual-Project/blob/main/BG2EE_Documentation_Modders_FR/README.md). EN sans source du projet. | FR ne retrouve ni compatibilité, ni téléchargement, ni galerie. EN affirme à tort BG2 classique et téléchargement public. |

Les quatre réponses ChatGPT/Perplexity évoquent l’objectif 2027, indiqué dans le
[README public du projet](https://github.com/Gaurox/BG2-HD-Visual-Project#release-plans).
Mesure de précision sur un projet nommé. Découverte sans nom à mesurer séparément.

Sources : [OpenAI](https://developers.openai.com/api/docs/bots),
[Perplexity](https://docs.perplexity.ai/docs/resources/perplexity-crawlers),
[Google](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide),
[Bing](https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/).

### À reprendre dans Search Console

- Propriété Domaine `gaurox.dev`. Demandes acceptées le 2026-11-30 pour `/fr/` et `/es/`.
- 2026-11-30 11:49 (Paris) : `/`, `/de/`, `/pl/`, `/ko/` indexés selon Inspection de l’URL.
  Nouvelle tentative pour `/` refusée (« Quota dépassé »). Sitemap lu le 29/11, 54 URL découvertes.
- [x] 2026-12-01 : `/` déjà réexplorée à 14:06 selon Inspection de l’URL, aucune nouvelle demande.
  Tests en direct réussis et demandes acceptées dans l’ordre `/de/`, `/ko/`, `/pl/`.
  Les trois URL sont dans la file d’exploration prioritaire, aucun blocage de quota.
- [ ] Vérifier ensuite l’indexation et la canonique choisie. Comparer les mesures Web et Images
  après 28 jours complets de production (fenêtre du 2026-12-01 au 2026-12-28, quand disponible).

### Bannière Athkatla du pilote FR

- Source : `visuels/bannieres/sans-titre-ni-logo/athkatla-reconstitution-carte-hd-temple-gouvernement-architecture-v3-1080p-REF.png`.
  Le titre est affiché dans le HTML. Les cadrages précédents sont repris.
- Dérivés dans `config://website_checkout/assets/images/home-fr/` : WebP 1920 × 1080 (557 180 octets)
  et 960 × 540 (141 520 octets), AVIF mobile 960 × 675 (75 792 octets) avec WebP de secours,
  JPEG de partage 1200 × 630 (225 176 octets). Contrôle visuel local à 1440 et 390 px.

### Mesure LCP de l’accueil FR

- Lighthouse 13.6.0, Chrome 158 sans interface, aperçu local sans compression HTTP. Trois essais
  à cache froid par version, mobile 412 × 823, DPR 1,75, limitation DevTools à 1,6 Mbit/s descendant
  et 0,75 Mbit/s montant, latence 150 ms, CPU ×4. L’ancien relevé à 3,5 s reste historique.
- LCP = `img.home-hero-image` sur les six essais. Avant : 2,485 / 2,474 / 2,474 s. Après :
  2,143 / 2,171 / 2,127 s. Transfert médian de la bannière : 1,76 → 1,07 s. CLS < 0,001 ;
  aucune requête vidéo avant le LCP. Sur l’aperçu, `styles.css` reste bloquant et non compressé ;
  le site public sert déjà cette feuille en Brotli.
- Mesure initiale sur l’ancienne illustration : 75 646 octets en AVIF contre 149 454 en WebP.
  Même cadrage et variante WebP de secours. AVIF préchargé uniquement sur mobile portrait
  ≤ 520 px. Une seule bannière chargée par essai.
- Bannière V3, même protocole : 2,140 / 2,134 / 2,136 s, médiane 2,14 s.
  Un seul fichier AVIF de bannière par chargement et aucune vidéo avant le LCP.
- Après publication, même profil Lighthouse sur `/fr/` : 1,282 / 1,271 / 1,156 s, médiane
  1,27 s en laboratoire. Une seule bannière AVIF par essai. Cible terrain si les données
  deviennent disponibles : LCP ≤ 2,5 s au 75e percentile.

### Relevé Search Console avant refonte

- Relevé le 2026-11-30, période du 2026-11-01 au 2026-11-28 inclus. Propriété Domaine
  `gaurox.dev`, filtre Page **URL contenant** `https://bg2hd.gaurox.dev/`. Données transcrites
  des tableaux Search Console, téléchargement CSV non confirmé.
- Inspection de `/` et `/fr/` : toutes deux indexées. Pour chacune, Google retient l’URL
  inspectée, identique à la canonique déclarée.

| Recherche | Page | Clics | Impressions | CTR | Position moy. |
|---|---|---:|---:|---:|---:|
| Web | Sous-domaine | 47 | 437 | 10,8 % | 6,7 |
| Web | `/` | 43 | 296 | 14,5 % | 6,3 |
| Web | `/gallery` | 3 | 89 | 3,4 % | 6,8 |
| Web | `/fr/` | 1 | 7 | 14,3 % | 3,7 |
| Web | `/sprites` | 0 | 21 | 0 % | 9,7 |
| Web | `/news.html` | 0 | 10 | 0 % | 6,7 |
| Web | `/progress` | 0 | 9 | 0 % | 15,2 |
| Web | `/news` | 0 | 2 | 0 % | 6,0 |
| Web | `/fr/sprites` | 0 | 2 | 0 % | 10,0 |
| Web | `/fr/gallery` | 0 | 1 | 0 % | 5,0 |
| Images | Sous-domaine | 2 | 107 | 1,9 % | 30,4 |
| Images | `/` | 1 | 70 | 1,4 % | 28,7 |
| Images | `/gallery` | 1 | 36 | 2,8 % | 33,3 |
| Images | `/fr/` | 0 | 1 | 0 % | 44,0 |

- Requêtes Web affichées pour `/` : `baldur's gate 2 graphics mod` (2 clics, 6 impressions),
  `baldurs gate hd` (0, 2), `baldur's gate graphical overhaul` (0, 2).
  Pour `/gallery` : `bg2 project image` (0, 6).
- Aucune requête de marque explicite dans les lignes affichées. Onglet Requêtes sans ligne pour
  `/fr/`, `/fr/gallery`, `/sprites` et `/fr/sprites` malgré leurs impressions.
- À la comparaison, reprendre le même filtre et les deux types de recherche. Les volumes FR
  sont faibles. Suivre aussi la présence de l’ancienne URL `/news.html` dans les rapports.

## Nettoyage du 5 septembre 2026

Les copies physiques `G:/AI/BG2_Upscale/website/`,
`H:/logiciels/BG2_Upscale/projet/website/` et le clone temporaire de publication ont été retirés
après comparaison avec le dépôt source. Elles ne doivent pas être recréées.
