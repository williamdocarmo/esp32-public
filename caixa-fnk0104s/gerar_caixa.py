#!/usr/bin/env python3
"""Caixa Freenove FNK0104S (4,0" ESP32-S3) + bateria EEMB LP103454 + altifalante 40x28.

Gera os STL para imprimir em stl/. Unidades: mm.

Cotas escritas "vistas de frente" (olhando para o ecrã): X para a direita
(USB-C à direita), Y para cima, Z = profundidade (z=0 é a face exterior da
frente; z cresce para a traseira). Este referencial é esquerdo, por isso as
peças são espelhadas em X no fim (real()) para saírem fisicamente corretas.

Requisitos:  python3 -m venv .venv-cad && .venv-cad/bin/pip install manifold3d trimesh numpy
Executar:    .venv-cad/bin/python gerar_caixa.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, JoinType, Manifold

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / "stl"
SEG = 64  # segmentos por círculo

# ---------------------------------------------------------------------------
# MEDIDAS — origem e confiança anotadas (ver MEDIDAS-DA-UNIDADE.md)
# ---------------------------------------------------------------------------
PCB_X, PCB_Y, PCB_T = 108.0, 60.0, 1.6  # fotos com fita: ~108 x 59-61 mm
FUROS_X, FUROS_Y = 100.0, 52.0          # proporção da foto oficial Top (±1 mm)
# Espessura do módulo LCD (frente do vidro -> frente da PCB): NÃO medida.
# O desenho aceita 4,0 a 6,0 mm; a folga é absorvida por espuma nos pilares.
MODULO_T_MIN, MODULO_T_MAX = 4.0, 6.0
VIDRO_X = 91.8                          # foto oficial Top: 7,8 mm de margem à esquerda e 8,4 à direita

FOLGA_PCB = 0.8                         # por lado, no encaixe lateral da placa
FACE = 2.0                              # espessura da frente (aro do ecrã)
PAREDE = 2.2
INT_HX, INT_HY = 57.0, 39.0             # meia-largura/altura interior
OUT_HX, OUT_HY = INT_HX + PAREDE, INT_HY + PAREDE   # 118,4 x 82,4 exterior
R_EXT = 6.0
PROF = 30.0                             # profundidade do corpo (sem tampa)
TAMPA_T = 2.4

JANELA = (86.0, 57.0)                   # área ativa 83,5 x 55,7 + margem
CHANFRO = 1.0
MIC = (-48.1, 15.4)                     # serigrafia MIC na foto oficial Top
MIC_D = 2.5

USB_Y, USB_Z = 0.0, 10.25               # centro da abertura (cobre o intervalo de espessuras)
USB_W, USB_H = 13.5, 8.5                # deixa entrar a capa da ficha na parede

BOSS = [(sx * 53.5, sy * 35.5) for sx in (-1, 1) for sy in (-1, 1)]
BOSS_D, PILOTO_D, PILOTO_FUNDO = 6.5, 2.5, 16.0   # M3 auto-roscante, 10 mm
PASSAGEM_D, ESCAREADO_D = 3.4, 6.6

L_T, L_Z = 1.6, 9.0                     # cantoneiras que centram a PCB

POSTE_D = 7.0
POSTE_PONTA_Z = FACE + MODULO_T_MAX + PCB_T + 1.0  # 10,6 mm: 1 a 3 mm para espuma
BOTOES = {"RESET": (50.1, 15.0), "BOOT": (50.1, -13.5)}  # ±1,5 mm entre fotos
TUBO_OD, TUBO_ID, TUBO_PONTA_Z = 7.0, 4.6, 15.5

# YELUFT 3000 mAh, Micro JST 1.25 (Amazon.es B0F18QM8SJ): 65 x 35 x 10 mm ±2.
# Berço para o pior caso (67 x 37); a EEMB 55 x 34,5 também cabe, presa com fita.
BAT = dict(x=21.0, y=0.0, w=36.0, h=67.0, t=10.0, folga=1.0)
SPK = dict(x=-24.0, y=0.0, w=28.0, h=40.0, t=12.0, folga=0.8)  # fotos: 39,6 x 27,6; 12 dado pelo dono
GUIA_T, GUIA_H = 1.6, 4.0

LABIO_FOLGA, LABIO_T, LABIO_H = 0.3, 1.2, 2.0


# ---------------------------------------------------------------------------
def rrect(w: float, h: float, r: float) -> CrossSection:
    r = max(0.01, min(r, w / 2 - 0.01, h / 2 - 0.01))
    return CrossSection.square([w - 2 * r, h - 2 * r], center=True).offset(
        r, JoinType.Round, circular_segments=SEG)


def prisma(cs: CrossSection, z0: float, z1: float) -> Manifold:
    return Manifold.extrude(cs, z1 - z0).translate([0, 0, z0])


def caixa(x0, x1, y0, y1, z0, z1) -> Manifold:
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cil(x, y, z0, z1, d) -> Manifold:
    return Manifold.cylinder(z1 - z0, d / 2, d / 2, SEG).translate([x, y, z0])


def cone(x, y, z0, z1, d0, d1) -> Manifold:
    return Manifold.cylinder(z1 - z0, d0 / 2, d1 / 2, SEG).translate([x, y, z0])


def uniao(partes):
    return Manifold.batch_boolean(list(partes), _op("Add"))


def _op(nome):
    from manifold3d import OpType
    return getattr(OpType, nome)


# ---------------------------------------------------------------------------
def frente() -> Manifold:
    corpo = prisma(rrect(2 * OUT_HX, 2 * OUT_HY, R_EXT), 0, PROF)
    vazio = prisma(rrect(2 * INT_HX, 2 * INT_HY, R_EXT - PAREDE), FACE, PROF + 1)
    corpo = corpo - vazio

    adicoes = []
    # Pilares das tampas (cantos), fundidos com as paredes.
    for x, y in BOSS:
        adicoes.append(cil(x, y, FACE - 0.1, PROF, BOSS_D))
        # nervura para o canto, robustez
        adicoes.append(caixa(min(x, x + math.copysign(4, x)), max(x, x + math.copysign(4, x)),
                             y - 1.2, y + 1.2, FACE - 0.1, PROF))
    # Cantoneiras em L que centram a PCB (não tocam no vidro nem no USB).
    px, py = PCB_X / 2 + FOLGA_PCB, PCB_Y / 2 + FOLGA_PCB
    for sx in (-1, 1):
        for sy in (-1, 1):
            # braço vertical (ao longo de Y), no topo X da placa
            xa, xb = sorted([sx * px, sx * (px + L_T)])
            ya, yb = sorted([sy * 22.0, sy * (py + L_T)])
            adicoes.append(caixa(xa, xb, ya, yb, FACE - 0.1, L_Z))
            # braço horizontal (ao longo de X), fora da largura do vidro
            xa, xb = sorted([sx * 48.0, sx * (px + L_T)])
            ya, yb = sorted([sy * py, sy * (py + L_T)])
            adicoes.append(caixa(xa, xb, ya, yb, FACE - 0.1, L_Z))
    corpo = uniao([corpo] + adicoes)

    furos = []
    # Janela do ecrã com chanfro exterior.
    jw, jh = JANELA
    furos.append(Manifold.extrude(rrect(jw + 2 * CHANFRO, jh + 2 * CHANFRO, 2 + CHANFRO), CHANFRO,
                                  scale_top=[jw / (jw + 2 * CHANFRO), jh / (jh + 2 * CHANFRO)])
                 .translate([0, 0, -0.01]))
    furos.append(prisma(rrect(jw, jh, 2), CHANFRO - 0.02, FACE + 0.1))
    furos.append(cil(*MIC, -0.1, FACE + 0.1, MIC_D))
    # USB-C (parede direita), retângulo de cantos arredondados no plano YZ.
    usb = Manifold.extrude(rrect(USB_H, USB_W, 2.0), PAREDE + 3).rotate([0, 90, 0])
    # depois de rodar: X <- -Z ; corrigir para atravessar a parede direita
    bb = usb.bounding_box()
    usb = usb.translate([INT_HX - 1.0 - bb[0], USB_Y, USB_Z])
    furos.append(usb)
    for x, y in BOSS:
        furos.append(cil(x, y, PILOTO_FUNDO, PROF + 0.1, PILOTO_D))
    return corpo - uniao(furos)


def tampa() -> Manifold:
    z_int = PROF            # face interior da tampa (encosta ao corpo)
    z_ext = PROF + TAMPA_T
    placa = prisma(rrect(2 * OUT_HX, 2 * OUT_HY, R_EXT), z_int, z_ext)

    ad = []
    # Lábio de alinhamento que entra no corpo.
    lo = rrect(2 * (INT_HX - LABIO_FOLGA), 2 * (INT_HY - LABIO_FOLGA), R_EXT - PAREDE - LABIO_FOLGA)
    li = rrect(2 * (INT_HX - LABIO_FOLGA - LABIO_T), 2 * (INT_HY - LABIO_FOLGA - LABIO_T),
               max(0.5, R_EXT - PAREDE - LABIO_FOLGA - LABIO_T))
    labio = prisma(lo - li, z_int - LABIO_H, z_int + 0.1)
    labio = labio - uniao([cil(x, y, z_int - LABIO_H - 1, z_int + 1, BOSS_D + 2.0) for x, y in BOSS])
    ad.append(labio)
    # Pilares que seguram a PCB pelos cantos (com espuma na ponta).
    for sx in (-1, 1):
        for sy in (-1, 1):
            ad.append(cil(sx * FUROS_X / 2, sy * FUROS_Y / 2, POSTE_PONTA_Z, z_int + 0.1, POSTE_D))
    # Tubos-guia para RESET / BOOT.
    for x, y in BOTOES.values():
        ad.append(cil(x, y, TUBO_PONTA_Z, z_int + 0.1, TUBO_OD))
    # Guias da bateria (aberta em baixo para os fios).
    bi = rrect(BAT["w"] + 2 * BAT["folga"], BAT["h"] + 2 * BAT["folga"], 1.5)
    bo = rrect(BAT["w"] + 2 * BAT["folga"] + 2 * GUIA_T, BAT["h"] + 2 * BAT["folga"] + 2 * GUIA_T, 2.5)
    gb = prisma(bo - bi, z_int - GUIA_H, z_int + 0.1).translate([BAT["x"], BAT["y"], 0])
    gb = gb - caixa(BAT["x"] - 7, BAT["x"] + 7, BAT["y"] - 40, BAT["y"] - 20, z_int - 10, z_int + 1)
    ad.append(gb)
    # Guias do altifalante (abertas em cima para o fio).
    si = rrect(SPK["w"] + 2 * SPK["folga"], SPK["h"] + 2 * SPK["folga"], 3)
    so = rrect(SPK["w"] + 2 * SPK["folga"] + 2 * GUIA_T, SPK["h"] + 2 * SPK["folga"] + 2 * GUIA_T, 4)
    gs = prisma(so - si, z_int - GUIA_H, z_int + 0.1).translate([SPK["x"], SPK["y"], 0])
    gs = gs - caixa(SPK["x"] - 4, SPK["x"] + 4, SPK["y"] + 15, SPK["y"] + 30, z_int - 10, z_int + 1)
    ad.append(gs)
    corpo = uniao([placa] + ad)

    f = []
    for x, y in BOSS:
        f.append(cil(x, y, z_int - 5, z_ext + 1, PASSAGEM_D))
        f.append(cone(x, y, z_ext - 1.6, z_ext + 0.01, PASSAGEM_D, ESCAREADO_D))
    for x, y in BOTOES.values():
        f.append(cil(x, y, TUBO_PONTA_Z - 1, z_ext + 1, TUBO_ID))
    # Grelha do altifalante.
    for gx in np.arange(-10.5, 10.6, 3.5):
        for gy in np.arange(-15.75, 15.8, 3.5):
            f.append(cil(SPK["x"] + gx, SPK["y"] + gy, z_int - 1, z_ext + 1, 2.0))
    # Ranhuras para fita/velcro da bateria (opcional).
    for x in (BAT["x"] - BAT["w"] / 2 - BAT["folga"] - GUIA_T - 1.8,
              BAT["x"] + BAT["w"] / 2 + BAT["folga"] + GUIA_T + 1.8):
        f.append(caixa(x - 1.25, x + 1.25, -7, 7, z_int - 1, z_ext + 1))
    return corpo - uniao(f)


# ---------------------------------------------------------------------------
def para_trimesh(m: Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    t = trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                        faces=np.asarray(mesh.tri_verts), process=True)
    return t


def real(m: Manifold) -> Manifold:
    return m.mirror([1, 0, 0])


def orientar_impressao(nome: str, m: Manifold) -> Manifold:
    if nome.startswith("tampa"):
        # exterior da tampa na mesa: rotação de 180° em X (sem espelhar)
        m = m.rotate([180, 0, 0])
    bb = m.bounding_box()
    return m.translate([-(bb[0] + bb[3]) / 2, -(bb[1] + bb[4]) / 2, -bb[2]])


def main():
    SAIDA.mkdir(exist_ok=True)
    # As cotas estão escritas "vistas de frente" (X para a direita, Z para dentro),
    # o que é um referencial esquerdo. Espelhar tudo em X dá a peça física correta:
    # olhando para o ecrã, o USB-C fica à direita, como na placa real.
    pecas = {
        "frente_corpo": real(frente()),
        "tampa_traseira": real(tampa()),
    }
    pecas["teste_encaixe_frente"] = pecas["frente_corpo"] ^ caixa(-80, 80, -60, 60, -1, 10.0)

    resumo = {}
    for nome, m in pecas.items():
        assert m.status().name == "NoError", (nome, m.status())
        assert m.genus() >= 0
        impr = orientar_impressao(nome, m)
        t = para_trimesh(impr)
        assert t.is_watertight, f"{nome} não é estanque"
        t.export(SAIDA / f"{nome}.stl")
        bb = impr.bounding_box()
        resumo[nome] = {
            "dimensoes_mm": [round(bb[3] - bb[0], 1), round(bb[4] - bb[1], 1), round(bb[5] - bb[2], 1)],
            "volume_cm3": round(m.volume() / 1000, 1),
            "triangulos": int(m.num_tri()),
            "estanque": bool(t.is_watertight),
        }

    (SAIDA / "montagem").mkdir(exist_ok=True)
    for nome in ("frente_corpo", "tampa_traseira"):
        para_trimesh(pecas[nome]).export(SAIDA / "montagem" / f"{nome}.stl")
    # volumes ilustrativos dos componentes (só para visualizar)
    zpcb = FACE + 5.0
    comp = {
        "pcb": caixa(-PCB_X / 2, PCB_X / 2, -PCB_Y / 2, PCB_Y / 2, zpcb, zpcb + PCB_T),
        "vidro": caixa(-VIDRO_X / 2, VIDRO_X / 2, -PCB_Y / 2, PCB_Y / 2, FACE, zpcb),
        "bateria": caixa(BAT["x"] - BAT["w"] / 2, BAT["x"] + BAT["w"] / 2, BAT["y"] - BAT["h"] / 2,
                         BAT["y"] + BAT["h"] / 2, PROF - BAT["t"], PROF),
        "altifalante": prisma(rrect(SPK["w"], SPK["h"], 3), PROF - SPK["t"], PROF)
        .translate([SPK["x"], SPK["y"], 0]),
    }
    for nome, m in comp.items():
        para_trimesh(real(m)).export(SAIDA / "montagem" / f"{nome}.stl")

    (SAIDA / "resumo.json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False))
    print(json.dumps(resumo, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
