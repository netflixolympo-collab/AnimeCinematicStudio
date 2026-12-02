"""Montagem com ffmpeg: frames -> mp4 por plano, com grade de cor; concatena planos."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

GRADES = {
    # contraste levemente alto, pretos azulados, vinheta: fantasia sombria
    "dark_fantasy": "eq=contrast=1.08:saturation=1.05:gamma=0.97,"
                    "colorbalance=bs=0.04:bm=0.015:rh=-0.01:bh=0.02,vignette=PI/5",
    "none": "null",
}


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg não encontrado no PATH (Windows: winget install Gyan.FFmpeg)")
    return exe


def frames_to_mp4(frames_dir: Path, out_mp4: Path, fps: int, grade: str = "dark_fantasy"):
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg(), "-y", "-v", "error", "-framerate", str(fps), "-i", str(frames_dir / "%04d.png"),
           # H.264/yuv420p exige largura e altura pares: arredonda sempre (evita falha com 400x225 etc.)
           "-vf", GRADES.get(grade, "null") + ",scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-c:v", "libx264", "-crf", "18",
           "-preset", "medium", str(out_mp4)]
    subprocess.run(cmd, check=True)
    return out_mp4


def concat(mp4s: list[Path], out_mp4: Path):
    lst = out_mp4.with_suffix(".txt")
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in mp4s), encoding="utf-8")
    subprocess.run([ffmpeg(), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", str(out_mp4)], check=True)
    return out_mp4


def contact_sheet(mp4: Path, out_png: Path, cols: int = 4, every: int = 12):
    subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", str(mp4), "-vf",
                    f"select='not(mod(n\\,{every}))',scale=320:-1,tile={cols}x2", "-frames:v", "1",
                    str(out_png)], check=True)
    return out_png
