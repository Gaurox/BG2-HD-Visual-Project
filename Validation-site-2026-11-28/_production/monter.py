import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLIPS = [
    ("01-missiles", 2.084, 3.5, "Projectile magique à cinq traits", "Brynnlaw · Le vol des projectiles suit la diagonale entre les deux personnages."),
    ("03-fleche-enflammee", 2.068, 3.7, "Flèche enflammée", "Brynnlaw · Trajectoire, impact et premières flammes."),
    ("04-fleche-acide", 2.42, 3.4, "Flèche acide de Melf", "Brynnlaw · Très bref projectile et impact à droite du cadre."),
    ("06-boule-de-feu", 1.86, 5.6, "Boule de feu", "Brynnlaw · Une nouvelle déflagration intervient au milieu du clip. Le décor contient déjà des flammes de la prise précédente."),
    ("09-souffle-dragon", 2.49, 5.9, "Souffle du dragon à Brynnlaw", "Effets de feu sur la rue et les personnages. Observer la descente et l’impact."),
    ("10-rayon-solaire", 2.18, 4.6, "Rayon solaire", "Tour de Garde · Éclat et impact à côté de la machine."),
    ("11-projectile-glace", 2.16, 4.5, "Lame fantôme", "Promenade de Waukyne · VFX sur le personnage, avec la fontaine au premier plan."),
    ("12-comete", 2.30, 5.5, "Comète", "Tour de Garde · Descente du projectile et onde de feu sur la dalle à droite de la machine."),
    ("15-eclair-port", 2.19, 4.4, "Éclair au-dessus du port", "Brynnlaw · Le trait parcourt l’espace entre deux quais."),
    ("16-fleche-enflammee-port", 2.30, 4.0, "Flèche enflammée au port", "Autre cadrage de la Flèche enflammée, sur l’eau puis à l’impact sur le quai."),
    ("17-sphere-chromatique", 2.26, 4.3, "Orbe chromatique", "Brynnlaw · Arc du projectile et impact au bord de l’eau."),
]


def transcode(item):
    id_, start, length, _, _ = item
    source = ROOT/f"_production/bruts/{id_}-hd.mp4"
    out = ROOT/f"videos/{id_}-hd.mp4"
    if not source.exists():
        return None
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(source),
                    "-t", str(length), "-an", "-c:v", "h264_nvenc", "-preset", "p5",
                    "-rc", "constqp", "-qp", "15", "-vf", "fps=60",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], check=True)
    return id_, item[3], item[4], None, f"videos/{id_}-hd.mp4"


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        rows = [row for row in pool.map(transcode, CLIPS) if row is not None]
    (ROOT/"_production"/"clips.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
