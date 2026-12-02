"""CLI: python -m pipeline <comando>

  validate <shots.yaml>                         valida esquema e continuidade
  render <shots.yaml> [--shot ID] [--profile preview|final] [--still N] [--save-blend]
  assemble <shots.yaml> [--profile ...]          concatena os planos renderizados
  story-check                                   valida bíblia, fichas, cenários, temporada e continuidade
  bible                                         gera docs/bible/BIBLIA.md e docs/bible/paletas.svg
  check-model <arquivo.vrm>                     verifica compatibilidade do modelo (Fase 3.1)
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import OUT, schema


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("shots", type=Path)
    r = sub.add_parser("render")
    r.add_argument("shots", type=Path)
    r.add_argument("--shot", action="append")
    r.add_argument("--profile", default="preview")
    r.add_argument("--still", type=int)
    r.add_argument("--save-blend", action="store_true")
    r.add_argument("--model", type=Path, help="TESTE: troca em memória o modelo da dublê técnica (seed_san)")
    r.add_argument("--out-suffix", default="", help="sufixo da pasta de saída (ex.: _twist)")
    a = sub.add_parser("assemble")
    a.add_argument("shots", type=Path)
    a.add_argument("--profile", default="preview")
    a.add_argument("--out-suffix", default="")
    sub.add_parser("story-check")
    sub.add_parser("bible")
    cm = sub.add_parser("check-model")
    cm.add_argument("vrm", type=Path)
    args = ap.parse_args(argv)

    if args.cmd == "check-model":
        from . import compat

        rep = compat.check_model(args.vrm)
        print(rep.text())
        return 0 if rep.ok else 2

    if args.cmd in ("story-check", "bible"):
        from . import bible

        problems = bible.validate_story()
        if problems:
            print("PROBLEMAS:\n  - " + "\n  - ".join(problems))
            return 1
        if args.cmd == "story-check":
            print("OK: bíblia e continuidade consistentes")
            return 0
        print(bible.write_markdown())
        print(bible.write_palette_svg())
        return 0

    problems = schema.validate_all(args.shots)
    if problems:
        print("PROBLEMAS:\n  - " + "\n  - ".join(problems))
        return 1
    if args.cmd == "validate":
        print("OK: história válida")
        return 0

    bible = schema.load_bible()
    shots = schema.load_shots(args.shots)
    base = OUT / shots.sequence / f"{args.profile}{getattr(args, 'out_suffix', '')}"

    if args.cmd == "render":
        from . import assemble, build_shot  # importa bpy só aqui

        prof = bible.render_profiles[args.profile]
        chars, locs = schema.load_characters(), schema.load_locations()
        if args.model:  # só para planos de TESTE com a dublê; nunca altera a ficha
            chars["seed_san"] = chars["seed_san"].model_copy(update={"model": str(args.model.resolve()),
                                                                      "secondary_chains": []})
            base.mkdir(parents=True, exist_ok=True)
        for s in shots.shots:
            if args.shot and s.id not in args.shot:
                continue
            d = base / s.id
            t0 = time.time()
            scene = build_shot.build(s, bible, chars, locs, prof, d)
            if args.save_blend:
                print("blend:", build_shot.save_blend(d, s.id))
            res = build_shot.render(scene, d, args.still)
            if args.still is None:
                mp4 = assemble.frames_to_mp4(d / "frames", base / f"{s.id}.mp4", bible.style.fps, bible.style.grade)
                assemble.contact_sheet(mp4, base / f"{s.id}_sheet.png")
                res = mp4
            print(f"{s.id}: {res} ({time.time() - t0:.0f}s)")
        return 0

    if args.cmd == "assemble":
        from . import assemble

        mp4s = [base / f"{s.id}.mp4" for s in shots.shots]
        missing = [p for p in mp4s if not p.exists()]
        if missing:
            print("faltam renders:", *missing, sep="\n  ")
            return 1
        print(assemble.concat(mp4s, base / f"{shots.sequence}.mp4"))
        return 0


if __name__ == "__main__":
    sys.exit(main())
