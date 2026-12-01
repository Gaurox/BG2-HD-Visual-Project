import html
import json
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://bg2hd.gaurox.dev/"


def src(path):
    return html.escape(Path(path).as_posix(), quote=True)


def compare(id_, title, note, before, after, video=False, pose=False):
    before, after = src(before), src(after)
    if video:
        kind = ('<video src="{}" preload="metadata" muted playsinline'
                ' aria-label="{}"></video>')
        behind, front = kind.format(after, "HD"), kind.format(before, "Vanilla")
        controls = ('<div class="controls"><button type="button" data-play>Lire</button> '
                    '<input type="range" min="0" max="1000" value="0" data-seek '
                    'aria-label="Position de lecture"> <output data-time>0,0 s</output></div>')
    else:
        kind = '<img src="{}" loading="lazy" alt="{}">'
        behind, front = kind.format(after, "Capture HD"), kind.format(before, "Capture vanilla")
        controls = ""
    return f"""
<article id="{id_}"{' class="pose"' if pose else ''}>
  <h3>{html.escape(title)}</h3>
  <p>{html.escape(note)}</p>
  <div class="viewer {'motion' if video else ''}">
    {behind}<div class="before">{front}</div><div class="line"><span>↔</span></div>
    <span class="label left">Vanilla</span><span class="label right">HD</span>
    <input class="split" type="range" min="0" max="100" step=".1" value="50"
      aria-label="Séparation vanilla et HD">
  </div>
  {controls}
  <p class="files"><a href="{before}">Vanilla</a> · <a href="{after}">HD</a>
  · <button type="button" data-full>Agrandir</button></p>
</article>"""


def clip(id_, title, note, path):
    return f"""
<article id="{id_}"><h3>{html.escape(title)}</h3><p>{html.escape(note)}</p>
<video class="single" src="{src(path)}" controls playsinline preload="metadata"></video>
<p class="files"><a href="{src(path)}">MP4</a></p></article>"""


STYLE = """
:root { color-scheme:dark; font:16px/1.48 system-ui,sans-serif }
body { max-width:1160px; margin:0 auto; padding:24px; background:#161616; color:#eee }
a { color:#a8d4ff } h2 { margin-top:3rem } h3 { margin-bottom:.3rem }
article { padding:1rem 0; border-bottom:1px solid #444; scroll-margin:1rem }
article p { margin:.4rem 0 .8rem; color:#ccc }
nav { display:flex; flex-wrap:wrap; gap:.8rem }
.viewer { --split:50%; position:relative; overflow:hidden; background:#000; user-select:none }
.viewer>img,.viewer>video,.single { display:block; width:100%; height:auto; background:#000 }
.viewer.motion { aspect-ratio:2560/1368 }
.viewer.motion video { height:100%; object-fit:contain }
.before { position:absolute; inset:0; clip-path:inset(0 calc(100% - var(--split)) 0 0) }
.before>* { display:block; width:100%; height:100%; object-fit:contain }
.line { position:absolute; top:0; bottom:0; left:var(--split); width:2px; background:white; pointer-events:none }
.line span { position:absolute; top:50%; left:1px; transform:translate(-50%,-50%);
  border-radius:100%; background:#111; border:1px solid white; padding:.35em .5em }
.label { position:absolute; top:.6rem; background:#000c; padding:.25rem .45rem; pointer-events:none }
.label.left { left:.6rem } .label.right { right:.6rem }
.split { position:absolute; inset:0; margin:0; width:100%; height:100%; opacity:0; cursor:ew-resize; touch-action:none }
.viewer:focus-within { outline:2px solid #f2ce84; outline-offset:2px }
.viewer:fullscreen { display:grid; place-items:center; width:100%; height:100% }
.viewer:fullscreen>img,.viewer:fullscreen>video { width:100%; height:100%; object-fit:contain }
.controls { display:flex; align-items:center; gap:.7rem; margin:.5rem 0 0 }
.controls input { flex:1 } .files { font-size:.875rem }
td,th { border-bottom:1px solid #444; text-align:left; vertical-align:top; padding:.5rem }
table { width:100%; border-collapse:collapse } summary { cursor:pointer }
.pose .viewer { max-width:28rem; image-rendering:pixelated }
.pose .viewer:fullscreen { max-width:none }
#poses-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr)); gap:1rem }
"""

SCRIPT = """
for (const article of document.querySelectorAll('article')) {
  const viewer = article.querySelector('.viewer');
  if (!viewer) continue;
  const slider = viewer.querySelector('.split');
  const render = () => viewer.style.setProperty('--split', slider.value + '%');
  slider.addEventListener('input', render);
  const drag = (event) => {
    const bounds = viewer.getBoundingClientRect();
    slider.value = Math.min(100, Math.max(0, (event.clientX - bounds.left) * 100 / bounds.width));
    render();
  };
  slider.addEventListener('pointerdown', event => {
    event.preventDefault(); slider.focus(); slider.setPointerCapture(event.pointerId); drag(event);
  });
  slider.addEventListener('pointermove', event => {
    if (slider.hasPointerCapture(event.pointerId)) drag(event);
  });
  article.querySelector('[data-full]').addEventListener('click', () => viewer.requestFullscreen());
  if (!viewer.classList.contains('motion')) continue;
  const [master, slave] = viewer.querySelectorAll('video');
  const play = article.querySelector('[data-play]');
  const seek = article.querySelector('[data-seek]');
  const time = article.querySelector('[data-time]');
  const duration = () => Math.min(master.duration, slave.duration);
  const sync = () => {
    if (Number.isFinite(duration()) && Math.abs(master.currentTime - slave.currentTime) > .09)
      slave.currentTime = Math.min(master.currentTime, duration());
  };
  const start = async () => {
    sync();
    try {
      await Promise.all([master.play(), slave.play()]);
      play.textContent = 'Pause';
    } catch {
      pause();
    }
  };
  const pause = () => {
    master.pause(); slave.pause(); sync(); play.textContent = 'Lire';
  };
  play.onclick = () => master.paused ? start() : pause();
  const update = () => {
    if (!Number.isFinite(duration())) return;
    if (master.currentTime >= duration() - .035 && !master.paused) {
      master.currentTime = slave.currentTime = 0;
      if (slave.paused) slave.play().catch(pause);
    }
    sync();
    seek.value = Math.round(master.currentTime / duration() * 1000);
    time.value = master.currentTime.toFixed(1).replace('.', ',') + ' s';
  };
  master.addEventListener('timeupdate', update);
  master.addEventListener('ended', () => {
    master.currentTime = slave.currentTime = 0; start();
  });
  seek.addEventListener('input', () => {
    if (Number.isFinite(duration())) master.currentTime = slave.currentTime = seek.value * duration() / 1000;
  });
}
"""


def read(path):
    return json.loads((ROOT/"_production"/path).read_text(encoding="utf-8-sig"))


def main():
    cfg = read("selection.json")
    scene_ids = set()
    screens = []
    ui = []
    poses = []
    videos = []
    for id_, name, note, category in cfg["images"]:
        folder = "alignes" if (ROOT/f"alignes/{id_}-vanilla.png").exists() else "images"
        before, after = (f"{folder}/{id_}-{side}.png" for side in ("vanilla", "hd"))
        with Image.open(ROOT/before) as a, Image.open(ROOT/after) as b:
            if a.size != b.size:
                raise ValueError(f"Dimensions différentes pour {id_}: {a.size} / {b.size}")
            a.verify()
            b.verify()
        scene_ids.add(id_)
        (ui if category == "ui" else screens).append(compare(id_, name, note, before, after))
    for id_, name, note, before, after in cfg["videos"]:
        for path in (before, after):
            if path:
                subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                "-show_entries", "stream=codec_name", "-of", "csv=p=0",
                                str(ROOT/path)], check=True, capture_output=True)
        scene_ids.add(id_)
        videos.append(compare(id_, name, note, before, after, True) if before else clip(id_, name, note, after))
    for old_id, id_, name, note, state, _ in read("poses.json")["poses"]:
        if state != "ok":
            continue
        scene_ids.add(id_)
        poses.append(compare(id_, name, note, f"poses/{id_}-vanilla.png", f"poses/{id_}-hd.png", pose=True))
        cfg["site"][str(old_id)] = [[id_, "Ouvrir la même pose en Q3m actuel"]]
        cfg["notes_site"][str(old_id)] = "Le visuel publié montre xBR2x. Le candidat reprend le même BAM, son centre et la même image."
    inventory = []
    replacements = []
    for item in read("inventaire-site.json"):
        id_ = str(item["id"])
        page = item["pages"][0][0]
        asset = item["assets"][0]
        destinations = cfg["site"].get(id_, [])
        links = " · ".join(f'<a href="#{target}">{html.escape(label)}</a>'
                           for target,label in destinations if target in scene_ids)
        decision = cfg.get("notes_site", {}).get(id_, "Planche technique ou essai publié à conserver comme référence.")
        proposals = []
        for target,label in destinations:
            if target not in scene_ids:
                continue
            variant = next((row for row in cfg["videos"] if row[0] == target), None)
            if variant:
                files = {"vanilla": variant[3], "hd": variant[4]}
            else:
                folder = ("poses" if target.startswith("pose-") else
                          "alignes" if (ROOT/f"alignes/{target}-vanilla.png").exists() else "images")
                files = {side:f"{folder}/{target}-{side}.png" for side in ("vanilla","hd")}
            proposals.append({"ancre": target, "libelle": label, "medias": files})
        replacements.append({"id": item["id"], "pages": item["pages"], "medias_publics": item["assets"],
                             "candidats": proposals, "decision_proposee": decision})
        inventory.append(f'<tr><td>{id_}</td><td><a href="{BASE}{page}">{page}</a><br>'
                         f'<a href="{BASE}{asset}">{html.escape(Path(asset).stem)}</a></td>'
                         f'<td>{links + ("<br>" if links else "")}{html.escape(decision)}</td></tr>')

    page = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BG2 HD · Visuels à valider</title><style>{STYLE}</style></head>
<body><h1>BG2 HD · Visuels à valider</h1>
<p>{len(screens)} comparatifs de jeu · {len(ui)} comparatifs d’interface · {len(videos)} séquences vidéo · {len(poses)} poses de sprites.</p>
<nav><a href="#jeu">Jeu</a><a href="#videos">Vidéos</a>
<a href="#ui">Interface</a><a href="#poses">Sprites</a><a href="#site">Inventaire du site</a></nav>
<p>Faites glisser la séparation. Les liens sous chaque prise ouvrent les fichiers séparément.</p>
<p>Vanilla Steam 2.7.3.0, build 23534562. HD sur la base alpha.19 avec le moteur de développement du 28 novembre. Les scènes de sorts ont été mises en place en jeu via la console. Les clips sont muets.</p>
<p>Le cadrage des images est vérifié sur les éléments fixes du décor. Les phases des animations, la position des passants et l’éclairage local peuvent varier d’une prise à l’autre.</p>
<h2 id="jeu">Captures de jeu</h2>{''.join(screens)}
<h2 id="videos">Sorts et animations</h2>{''.join(videos)}
<h2 id="ui">Interface</h2>{''.join(ui)}
<h2 id="poses">Sprites de la galerie</h2>
<p>Les poses sont reconstruites à partir du BAM vanilla et du catalogue Q3m x2 installé, avec la palette de base. Les poses gardent le même cadrage que les ressources natives. Pour voir les sprites avec le décor et les palettes du jeu, ouvrir les captures de gameplay.</p>
<div id="poses-grid">{''.join(poses)}</div>
<h2 id="site">Visuels publiés et destinations proposées</h2>
<p>Inventaire à valider avant intégration. Les planches de méthode illustrent un état daté de la production. <a href="remplacements-site.json">Correspondances des pages et des fichiers</a>.</p>
<table><thead><tr><th>N°</th><th>Visuel publié</th><th>Proposition</th></tr></thead>
<tbody>{''.join(inventory)}</tbody></table>
<script>{SCRIPT}</script></body></html>"""
    (ROOT/"index.html").write_text(page, encoding="utf-8")
    (ROOT/"remplacements-site.json").write_text(
        json.dumps(replacements,ensure_ascii=False,indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
