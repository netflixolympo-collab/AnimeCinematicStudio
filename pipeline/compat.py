"""Verificador de compatibilidade de modelos VRM (Fase 3.1).

Roda ANTES da animação. Duas camadas:
  1) arquivo (sem Blender): formato glTF/GLB, versão VRM, metadados e licença (validação do próprio add-on);
  2) esqueleto (depois de importar): ossos obrigatórios/opcionais, T-pose, frente para -Y, escala,
     proporções, expressões faciais, cadeias de física, juntas degeneradas e colisores.

Política (Fase 3.1): só VRM 1.0. VRM 0.x é RECUSADO com instrução de reexportação (sem suporte parcial:
no 0.x o rosto e a física se perderiam em silêncio).
"""
from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path

ERRO, AVISO, INFO = "ERRO", "AVISO", "INFO"

REQUIRED_BONES = ["hips", "spine", "head", "left_upper_leg", "right_upper_leg", "left_lower_leg", "right_lower_leg",
                  "left_foot", "right_foot", "left_upper_arm", "right_upper_arm", "left_lower_arm", "right_lower_arm",
                  "left_hand", "right_hand"]
OPTIONAL_BONES = {"chest": "torção do tronco distribuída só em spine", "upper_chest": "sem efeito (não usado)",
                  "neck": "olhar usa só cabeça e tronco", "left_shoulder": "sem encolher de ombros",
                  "right_shoulder": "sem encolher de ombros", "left_toes": "pivô do calcanhar aproximado pela ponta do pé",
                  "right_toes": "pivô do calcanhar aproximado pela ponta do pé"}
FACE_REQUIRED = ["blink"]
FACE_RECOMMENDED = ["happy", "angry", "sad", "relaxed", "surprised", "aa", "ih", "ou", "ee", "oh"]
REFERENCE_LEG = 0.731  # perna da dublê Seed-san (m): só referência para escalas proporcionais


@dataclass
class Finding:
    level: str
    code: str
    message: str

    def __str__(self):
        return f"[{self.level}] {self.code}: {self.message}"


@dataclass
class CompatReport:
    model: str
    findings: list[Finding] = field(default_factory=list)
    facts: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not any(f.level == ERRO for f in self.findings)

    def add(self, level, code, message):
        self.findings.append(Finding(level, code, message))

    def codes(self, level: str | None = None) -> set[str]:
        return {f.code for f in self.findings if level is None or f.level == level}

    def text(self) -> str:
        head = f"Modelo: {self.model}\nResultado: {'COMPATÍVEL' if self.ok else 'INCOMPATÍVEL'}"
        body = "\n".join(f"  {f}" for f in sorted(self.findings, key=lambda x: [ERRO, AVISO, INFO].index(x.level)))
        facts = "\n".join(f"  - {k}: {v}" for k, v in self.facts.items())
        return f"{head}\n{body}\nFatos medidos:\n{facts}" if facts else f"{head}\n{body}"


class IncompatibleModel(RuntimeError):
    def __init__(self, report: CompatReport):
        super().__init__("Modelo VRM incompatível:\n" + report.text())
        self.report = report


# ------------------------------------------------------------------ camada 1: arquivo
def read_glb_json(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("não é um arquivo GLB/VRM (cabeçalho 'glTF' ausente)")
    length = struct.unpack("<I", data[12:16])[0]
    if data[16:20] != b"JSON":
        raise ValueError("primeiro bloco do GLB não é JSON")
    return json.loads(data[20:20 + length])


def check_file(path: Path, report: CompatReport) -> dict | None:
    if not path.exists():
        report.add(ERRO, "ARQUIVO_AUSENTE", f"arquivo não encontrado: {path}")
        return None
    try:
        j = read_glb_json(path)
    except Exception as e:
        report.add(ERRO, "ARQUIVO_INVALIDO", f"{e}. Exporte novamente como .vrm (VRM 1.0).")
        return None
    ext = j.get("extensions", {}) or {}
    if "VRMC_vrm" in ext:
        report.facts["versao_vrm"] = ext["VRMC_vrm"].get("specVersion", "1.0")
    elif "VRM" in ext:
        report.facts["versao_vrm"] = "0.x"
        report.add(ERRO, "VRM0_NAO_SUPORTADO",
                   "o modelo é VRM 0.x. Neste formato a pipeline perderia expressões e física sem aviso. "
                   "Reexporte como VRM 1.0 (VRoid Studio: Exportar → VRM → versão 1.0).")
        return j
    else:
        report.add(ERRO, "NAO_E_VRM", "o arquivo é glTF mas não tem extensão VRM (VRMC_vrm).")
        return j
    meta = ext["VRMC_vrm"].get("meta", {})
    report.facts["nome"] = meta.get("name", "?")
    report.facts["autores"] = ", ".join(meta.get("authors", []) or [])
    # licença: mesma validação que o add-on usa ao importar (bloqueia modelos "não editáveis")
    try:
        import sys

        import bpy  # noqa: F401  (o add-on depende de bpy)

        from . import THIRD_PARTY

        if str(THIRD_PARTY) not in sys.path:
            sys.path.insert(0, str(THIRD_PARTY))
        from io_scene_vrm.importer.license_validation import LicenseConfirmationRequiredError, validate_license

        try:
            validate_license(j, (1, 0))
        except LicenseConfirmationRequiredError as le:
            for c in le.license_confirmations():
                report.add(ERRO, "LICENCA_EXIGE_CONFIRMACAO",
                           f"{c.get('message', '')} (campo {c.get('json_key', '?')}: {c.get('url', '')}). "
                           "A pipeline não importa modelos cuja licença proíbe edição.")
    except ImportError:
        report.add(AVISO, "LICENCA_NAO_VERIFICADA", "add-on VRM indisponível para validar a licença")
    # No VRM 1.0 o add-on NÃO confere licença (só no 0.x): aplicamos os campos de permissão do próprio padrão
    # e pedimos revisão humana quando há licença personalizada (URL não pode ser interpretada automaticamente).
    if meta.get("otherLicenseUrl"):
        report.add(AVISO, "LICENCA_PERSONALIZADA",
                   f"licença adicional em {meta['otherLicenseUrl']}: leia e confirme manualmente antes de usar.")
    if meta.get("modification") == "prohibited":
        report.add(ERRO, "LICENCA_PROIBE_MODIFICACAO", "meta.modification = prohibited: animar exige modificar a pose.")
    if meta.get("allowExcessivelyViolentUsage") is False:
        report.add(AVISO, "LICENCA_SEM_VIOLENCIA",
                   "a licença não permite uso violento: não use este modelo em cenas de combate.")
    if meta.get("commercialUsage") == "personalNonProfit":
        report.add(AVISO, "LICENCA_NAO_COMERCIAL", "uso comercial não permitido por este modelo.")
    return j


# ------------------------------------------------------------------ camada 2: esqueleto
def _angle(a, b) -> float:
    return math.degrees(a.angle(b)) if a.length > 1e-9 and b.length > 1e-9 else 0.0


def check_rig(c, report: CompatReport) -> CompatReport:
    """c: VrmCharacter já importado."""
    from mathutils import Vector

    arm = c.armature
    ext = arm.data.vrm_addon_extension
    if not ext.is_vrm1():
        report.add(ERRO, "VRM0_NAO_SUPORTADO", "esqueleto importado como VRM 0.x; reexporte como VRM 1.0.")
    missing_req = [b for b in REQUIRED_BONES if b not in c.bones]
    for b in missing_req:
        report.add(ERRO, "OSSO_OBRIGATORIO_AUSENTE", f"osso humanoide '{b}' não mapeado no VRM.")
    for b, effect in OPTIONAL_BONES.items():
        if b not in c.bones:
            report.add(INFO, "OSSO_OPCIONAL_AUSENTE", f"'{b}' ausente: {effect}.")
    # escala/transformação do objeto (as medidas do motor usam coordenadas do esqueleto)
    if any(abs(s - 1.0) > 1e-3 for s in arm.scale):
        report.add(ERRO, "ESCALA_DO_OBJETO", f"objeto do esqueleto com escala {tuple(round(s, 3) for s in arm.scale)}; "
                   "aplique a escala (deve ser 1,1,1) ou ajuste a altura no VRoid.")
    if any(abs(r) > 1e-3 for r in arm.rotation_euler):
        report.add(ERRO, "ROTACAO_DO_OBJETO", "objeto do esqueleto rotacionado; o modelo deve vir em pé, sem rotação.")
    if missing_req:
        return report
    b = arm.data.bones
    def head(n): return b[c.bones[n]].head_local
    def tail(n): return b[c.bones[n]].tail_local
    # orientação: lado esquerdo do personagem em +X e frente para -Y (convenção VRM 1.0 no Blender)
    if head("left_upper_leg").x <= head("right_upper_leg").x:
        report.add(ERRO, "LADOS_INVERTIDOS", "perna esquerda não está em +X: o modelo está espelhado ou de costas.")
    toe_l = tail("left_toes") if "left_toes" in c.bones else tail("left_foot")
    if toe_l.y >= head("left_foot").y:
        report.add(ERRO, "FRENTE_ERRADA", "os pés não apontam para -Y: o modelo não está de frente para -Y.")
    # T-pose: braços horizontais para fora, pernas verticais
    for side, sx in (("left", 1), ("right", -1)):
        d = tail(f"{side}_upper_arm") - head(f"{side}_upper_arm")
        ang = _angle(d, Vector((sx, 0, 0)))
        report.facts[f"braco_{side}_desvio_tpose_graus"] = round(ang, 1)
        if ang > 15:
            report.add(ERRO, "NAO_ESTA_EM_TPOSE", f"braço {side} a {ang:.0f}° da horizontal (T-pose exigida, ≤ 15°).")
        elif ang > 5:
            report.add(AVISO, "TPOSE_IMPERFEITA", f"braço {side} a {ang:.0f}° da horizontal.")
        leg = tail(f"{side}_lower_leg") - head(f"{side}_upper_leg")
        lang = _angle(leg, Vector((0, 0, -1)))
        if lang > 10:
            report.add(ERRO, "PERNAS_NAO_VERTICAIS", f"perna {side} a {lang:.0f}° da vertical no repouso.")
    # proporções
    height = max((arm.matrix_world @ bb.tail_local).z for bb in b)
    leg_len = (head("left_upper_leg") - head("left_lower_leg")).length + (head("left_lower_leg") - tail("left_lower_leg")).length
    leg_r = (head("right_upper_leg") - head("right_lower_leg")).length + (head("right_lower_leg") - tail("right_lower_leg")).length
    report.facts.update({"altura_m": round(height, 3), "perna_m": round(leg_len, 3),
                         "perna_relativa_altura": round(leg_len / max(height, 1e-6), 3),
                         "escala_vs_dubla": round(leg_len / REFERENCE_LEG, 3)})
    if abs(leg_len - leg_r) > 0.01:
        report.add(AVISO, "PERNAS_ASSIMETRICAS", f"pernas diferentes: {leg_len:.3f} m × {leg_r:.3f} m.")
    if not 0.5 <= height <= 3.0:
        report.add(ERRO, "ALTURA_FORA_DA_FAIXA", f"altura {height:.2f} m fora de 0,5–3,0 m (unidades erradas?).")
    elif not 1.0 <= height <= 2.3:
        report.add(AVISO, "ALTURA_INCOMUM", f"altura {height:.2f} m: proporções fora da faixa testada.")
    if head("left_foot").z < 0.01 or min(bb.head_local.z for bb in b) < -0.05:
        report.add(AVISO, "ABAIXO_DO_CHAO", "parte do esqueleto está abaixo de z=0 no repouso.")
    # expressões faciais
    present = [n for n in FACE_REQUIRED + FACE_RECOMMENDED if c.expression_targets(n)]
    report.facts["expressoes"] = ", ".join(present) or "nenhuma"
    for n in FACE_REQUIRED:
        if n not in present:
            report.add(AVISO, "SEM_PISCADA", f"expressão '{n}' sem ligações: o personagem não vai piscar.")
    miss = [n for n in FACE_RECOMMENDED if n not in present]
    if miss:
        report.add(AVISO, "EXPRESSOES_FALTANDO", "sem ligações para: " + ", ".join(miss))
    # física
    from . import secondary

    aud = secondary.audit_springs(c)
    report.facts["cadeias_fisica"] = aud["springs"]
    report.facts["colisores"] = len(ext.spring_bone1.colliders)
    report.facts["categorias_fisica"] = aud.get("categories", {})
    for name in aud["degenerate"]:
        report.add(AVISO, "JUNTA_DEGENERADA", f"cadeia '{name}' tem osso de comprimento ~0: fica fora da simulação.")
    for name in sorted(set(aud["no_colliders"])):
        report.add(AVISO, "CADEIA_SEM_COLISOR",
                   f"cadeia '{name}' sem grupo de colisores: pode atravessar o corpo (adicione colisores no VRoid).")
    if aud["springs"] == 0:
        report.add(INFO, "SEM_FISICA", "o modelo não tem spring bones (cabelo/roupa ficarão rígidos).")
    return report


def check_model(path: str | Path) -> CompatReport:
    """Verificação completa: arquivo + importação + esqueleto (abre uma cena nova)."""
    path = Path(path)
    report = CompatReport(model=path.name)
    check_file(path, report)
    if not report.ok:
        return report
    from .blender_env import fresh_scene
    from .rig import VrmCharacter

    fresh_scene()
    try:
        c = VrmCharacter("verificacao", str(path), check=False)
    except Exception as e:
        report.add(ERRO, "IMPORTACAO_FALHOU", str(e))
        return report
    return check_rig(c, report)
