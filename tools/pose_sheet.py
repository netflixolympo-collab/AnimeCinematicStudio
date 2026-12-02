"""Folha de poses rápida (sem renderizar a animação inteira).
Uso: python tools/pose_sheet.py <shots.yaml> <SHOT-ID> <f1,f2,...> <saida.png> [--no-secondary]"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import build_shot, schema  # noqa: E402

shots_path, shot_id, frames, out = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")], sys.argv[4]
shot = next(s for s in schema.load_shots(Path(shots_path)).shots if s.id == shot_id)
if "--no-secondary" in sys.argv:
    for ch in shot.characters:
        ch.secondary_motion = False
bible = schema.load_bible()
prof = bible.render_profiles["preview"].model_copy(update={"eevee_samples": 2})
tmp = Path(tempfile.mkdtemp())
scene = build_shot.build(shot, bible, schema.load_characters(), schema.load_locations(), prof, tmp)
import bpy  # noqa: E402

scene.render.resolution_x, scene.render.resolution_y = 384, 216
paths = []
for f in frames:
    scene.frame_set(f)
    scene.render.filepath = str(tmp / f"p_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    paths.append(scene.render.filepath)
cols = min(len(paths), 3)
while len(paths) % cols:
    paths.append(paths[-1])
    frames.append(frames[-1])
inputs = sum((["-i", p] for p in paths), [])
fc = "".join(f"[{i}:v]drawtext=text='{shot_id} f{f}':x=6:y=6:fontsize=13:fontcolor=white:box=1:boxcolor=black@0.5[v{i}];"
             for i, f in enumerate(frames))
rows = len(paths) // cols
for r in range(rows):
    fc += "".join(f"[v{r * cols + c}]" for c in range(cols)) + f"hstack=inputs={cols}[r{r}];"
fc += "".join(f"[r{r}]" for r in range(rows)) + (f"vstack=inputs={rows}" if rows > 1 else "null")
subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, out], check=True)
print("SHEET", out)
