"""Baixa modelos VRM de TESTE de fontes oficiais para assets/_external/ (pasta ignorada pelo Git).

Esses modelos NÃO fazem parte do repositório nem da série: servem só para provar compatibilidade.
Uso: python tools/fetch_test_models.py
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets" / "_external"

MODELS = {
    # pixiv Inc. — VRM Public License 1.0 (uso comercial corporativo, violência, modificação e redistribuição
    # permitidas; crédito: pixiv Inc.). Modelo feito no VRoid Studio (ossos J_Bip_*/J_Sec_*), com saia/mangas.
    "VRM1_Constraint_Twist_Sample.vrm": (
        "https://raw.githubusercontent.com/vrm-c/vrm-specification/master/samples/"
        "VRM1_Constraint_Twist_Sample/vrm/VRM1_Constraint_Twist_Sample.vrm",
        10776032,
    ),
}


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    for name, (url, size) in MODELS.items():
        out = DEST / name
        if out.exists() and out.stat().st_size == size:
            print(f"ok (já existe): {out}")
            continue
        print(f"baixando {name} ...")
        urllib.request.urlretrieve(url, out)
        if out.stat().st_size != size:
            print(f"ERRO: tamanho inesperado em {name}: {out.stat().st_size} (esperado {size})")
            return 1
        print(f"ok: {out} sha256={hashlib.sha256(out.read_bytes()).hexdigest()[:16]}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
