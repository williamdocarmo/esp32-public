#!/usr/bin/env python3
"""Desenho cotado (SVG, escala 1 mm = 3 px) gerado a partir de gerar_caixa.py.

Executar: .venv-cad/bin/python desenho_cotado.py  ->  desenho-cotado.svg
"""
import importlib.util
from pathlib import Path

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g", AQUI / "gerar_caixa.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

K = 3.0  # px por mm
out = []


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def rr(cx, cy, w, h, r, cls):
    out.append(f'<rect class="{cls}" x="{f(cx - w / 2)}" y="{f(cy - h / 2)}" width="{f(w)}" '
               f'height="{f(h)}" rx="{f(r)}"/>')


def circ(cx, cy, d, cls):
    out.append(f'<circle class="{cls}" cx="{f(cx)}" cy="{f(cy)}" r="{f(d / 2)}"/>')


def txt(x, y, s, cls="t", anchor="middle", rot=None):
    tr = f' transform="rotate({rot} {f(x)} {f(y)})"' if rot else ""
    s = s.replace(".", ",")  # decimais pt-PT
    out.append(f'<text class="{cls}" x="{f(x)}" y="{f(y)}" text-anchor="{anchor}"{tr}>{s}</text>')


def cota_h(x0, x1, y, rotulo, ext_from=None):
    out.append(f'<line class="cota" x1="{f(x0)}" y1="{f(y)}" x2="{f(x1)}" y2="{f(y)}" '
               'marker-start="url(#seta)" marker-end="url(#seta)"/>')
    if ext_from is not None:
        for x in (x0, x1):
            out.append(f'<line class="ext" x1="{f(x)}" y1="{f(ext_from)}" x2="{f(x)}" y2="{f(y + (4 if y > ext_from else -4))}"/>')
    txt((x0 + x1) / 2, y - 5, rotulo, "tc")


def cota_v(y0, y1, x, rotulo, ext_from=None):
    out.append(f'<line class="cota" x1="{f(x)}" y1="{f(y0)}" x2="{f(x)}" y2="{f(y1)}" '
               'marker-start="url(#seta)" marker-end="url(#seta)"/>')
    if ext_from is not None:
        for y in (y0, y1):
            out.append(f'<line class="ext" x1="{f(ext_from)}" y1="{f(y)}" x2="{f(x + (4 if x > ext_from else -4))}" y2="{f(y)}"/>')
    txt(x - 6, (y0 + y1) / 2, rotulo, "tc", rot=-90)


W, H = g.OUT_HX * 2, g.OUT_HY * 2


# ---------------- Vista 1: frente (como se vê o ecrã) ----------------
def vista_frente(ox, oy):
    X = lambda x: ox + x * K
    Y = lambda y: oy - y * K
    txt(X(0), Y(g.OUT_HY) - 44, "FRENTE — vista do lado do ecrã", "titulo")
    rr(X(0), Y(0), W * K, H * K, g.R_EXT * K, "peca")
    jw, jh = g.JANELA
    rr(X(0), Y(0), (jw + 2) * K, (jh + 2) * K, 3 * K, "fina")
    rr(X(0), Y(0), jw * K, jh * K, 2 * K, "janela")
    txt(X(0), Y(0) - 6, "janela do ecrã", "tm")
    txt(X(0), Y(0) + 12, f"{f(jw)} × {f(jh)} mm (chanfro 1 mm)", "ts")
    rr(X(0), Y(0), g.PCB_X * K, g.PCB_Y * K, 3 * K, "oculta")
    for x, y in g.BOSS:
        circ(X(x), Y(y), g.BOSS_D * K, "oculta")
    circ(X(g.MIC[0]), Y(g.MIC[1]), g.MIC_D * K * 1.6, "furo")
    txt(X(g.MIC[0]) - 2, Y(g.MIC[1]) + 22, "MIC", "ts")
    # USB visto de lado (tracejado na parede direita)
    out.append(f'<rect class="oculta" x="{f(X(g.OUT_HX) - g.PAREDE * K)}" '
               f'y="{f(Y(g.USB_W / 2))}" width="{f(g.PAREDE * K)}" height="{f(g.USB_W * K)}"/>')
    txt(X(g.OUT_HX) + 8, Y(0) + 4, "USB-C", "ts", anchor="start")
    cota_h(X(-g.OUT_HX), X(g.OUT_HX), Y(g.OUT_HY) - 20, f"{f(W)} mm", ext_from=Y(g.OUT_HY))
    cota_v(Y(-g.OUT_HY), Y(g.OUT_HY), X(-g.OUT_HX) - 20, f"{f(H)} mm", ext_from=X(-g.OUT_HX))
    cota_h(X(-jw / 2), X(jw / 2), Y(-g.OUT_HY) + 22, f"janela {f(jw)}", ext_from=Y(-jh / 2))
    txt(X(0), Y(-g.OUT_HY) + 48, "tracejado: PCB 108 × 60 e pilares dos parafusos (por dentro)", "ts")


# ---------------- Vista 2: tampa vista por trás ----------------
def vista_tampa(ox, oy):
    # por trás, X fica espelhado
    X = lambda x: ox - x * K
    Y = lambda y: oy - y * K
    txt(ox, Y(g.OUT_HY) - 44, "TAMPA — vista por trás", "titulo")
    rr(ox, Y(0), W * K, H * K, g.R_EXT * K, "peca")
    b, s = g.BAT, g.SPK
    rr(X(b["x"]), Y(b["y"]), b["w"] * K, b["h"] * K, 2 * K, "oculta")
    txt(X(b["x"]), Y(b["y"]) - 4, "bateria", "tm")
    txt(X(b["x"]), Y(b["y"]) + 12, "65 × 35 × 10", "ts")
    rr(X(s["x"]), Y(s["y"]), s["w"] * K, s["h"] * K, 3 * K, "oculta")
    import numpy as np
    for gx in np.arange(-10.5, 10.6, 3.5):
        for gy in np.arange(-15.75, 15.8, 3.5):
            circ(X(s["x"] + gx), Y(s["y"] + gy), 2.0 * K, "furo")
    txt(X(s["x"]), Y(s["y"] + s["h"] / 2) - 8, "grelha do altifalante", "ts")
    for x in (b["x"] - b["w"] / 2 - b["folga"] - g.GUIA_T - 1.8, b["x"] + b["w"] / 2 + b["folga"] + g.GUIA_T + 1.8):
        out.append(f'<rect class="furo" x="{f(X(x) - 1.25 * K)}" y="{f(Y(7))}" width="{f(2.5 * K)}" height="{f(14 * K)}" rx="2"/>')
    for nome, (x, y) in g.BOTOES.items():
        circ(X(x), Y(y), g.TUBO_ID * K, "furo")
        txt(X(x) + 10, Y(y) + 4, nome, "ts", anchor="start")
    for x, y in g.BOSS:
        circ(X(x), Y(y), g.ESCAREADO_D * K, "fina")
        circ(X(x), Y(y), g.PASSAGEM_D * K, "furo")
    txt(ox, Y(-g.OUT_HY) + 22, "4 × M3 × 10 auto-roscante, cabeça escareada", "ts")
    txt(ox, Y(-g.OUT_HY) + 40, "RESET / BOOT: carregar com um palito pelos furos Ø4,6", "ts")


# ---------------- Vista 3: corte lateral (lado direito, USB) ----------------
def vista_corte(ox, oy):
    # eixo horizontal = Z (profundidade, frente à esquerda), vertical = Y
    Z = lambda z: ox + z * K
    Y = lambda y: oy - y * K
    total = g.PROF + g.TAMPA_T
    txt(Z(total / 2), Y(g.OUT_HY) - 44, "CORTE LATERAL", "titulo")
    out.append(f'<rect class="peca" x="{f(Z(0))}" y="{f(Y(g.OUT_HY))}" width="{f(g.PROF * K)}" height="{f(H * K)}" rx="6"/>')
    out.append(f'<rect class="tampa" x="{f(Z(g.PROF))}" y="{f(Y(g.OUT_HY))}" width="{f(g.TAMPA_T * K)}" height="{f(H * K)}" rx="3"/>')
    # USB opening
    out.append(f'<rect class="janela" x="{f(Z(g.USB_Z - g.USB_H / 2))}" y="{f(Y(g.USB_W / 2))}" '
               f'width="{f(g.USB_H * K)}" height="{f(g.USB_W * K)}" rx="5"/>')
    txt(Z(g.USB_Z), Y(g.USB_W / 2) - 6, "USB-C", "ts")
    # stack (dashed): glass, PCB at nominal 5 mm module
    t = 5.0
    out.append(f'<rect class="oculta" x="{f(Z(g.FACE))}" y="{f(Y(30))}" width="{f(t * K)}" height="{f(60 * K)}"/>')
    out.append(f'<rect class="oculta" x="{f(Z(g.FACE + t))}" y="{f(Y(30))}" width="{f(g.PCB_T * K)}" height="{f(60 * K)}"/>')
    out.append(f'<rect class="oculta" x="{f(Z(g.PROF - g.SPK["t"]))}" y="{f(Y(20))}" width="{f(g.SPK["t"] * K)}" height="{f(40 * K)}"/>')
    txt(Z(g.FACE + t / 2), Y(30) - 6, "LCD", "ts")
    cota_h(Z(0), Z(total), Y(g.OUT_HY) - 20, f"{f(total)} mm", ext_from=Y(g.OUT_HY))
    cota_h(Z(0), Z(g.PROF), Y(-g.OUT_HY) + 26, f"corpo {f(g.PROF)}", ext_from=Y(-g.OUT_HY))
    txt(Z(total / 2), Y(-g.OUT_HY) + 48, f"+ tampa {f(g.TAMPA_T)}", "tc")


def main():
    pad = 70
    larg_vista = W * K
    alt = H * K + 2 * pad + 40
    x1 = pad + 30 + larg_vista / 2
    x2 = x1 + larg_vista + 90
    x3 = x2 + larg_vista / 2 + 70
    total_w = x3 + (g.PROF + g.TAMPA_T) * K + 50
    cy = pad + 30 + H * K / 2
    vista_frente(x1, cy)
    vista_tampa(x2, cy)
    vista_corte(x3, cy)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(total_w)} {f(alt)}" class="desenho" '
           'role="img" aria-label="Desenho cotado da caixa FNK0104S">',
           '<defs><marker id="seta" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7" '
           'orient="auto-start-reverse"><path d="M0 1 L9 5 L0 9 z" class="ponta"/></marker></defs>',
           '<style>.peca{fill:var(--d-peca,#dfe7ee);stroke:var(--d-linha,#1d2a36);stroke-width:2}'
           '.tampa{fill:var(--d-tampa,#c9d5df);stroke:var(--d-linha,#1d2a36);stroke-width:2}'
           '.janela{fill:var(--d-vazio,#ffffff);stroke:var(--d-linha,#1d2a36);stroke-width:1.6}'
           '.fina{fill:none;stroke:var(--d-linha,#1d2a36);stroke-width:0.8}'
           '.oculta{fill:none;stroke:var(--d-oculta,#6b7c8c);stroke-width:1.2;stroke-dasharray:6 4}'
           '.furo{fill:var(--d-vazio,#ffffff);stroke:var(--d-linha,#1d2a36);stroke-width:1}'
           '.cota{stroke:var(--d-cota,#c2410c);stroke-width:1.1;fill:none}'
           '.ext{stroke:var(--d-cota,#c2410c);stroke-width:0.6}'
           '.ponta{fill:var(--d-cota,#c2410c)}'
           'text{font-family:"IBM Plex Mono",ui-monospace,monospace;fill:var(--d-texto,#1d2a36)}'
           '.titulo{font-size:15px;font-weight:600;letter-spacing:.04em}.tm{font-size:14px}'
           '.ts{font-size:11.5px;fill:var(--d-oculta,#55626e)}.tc{font-size:12.5px;fill:var(--d-cota,#c2410c)}</style>']
    svg += out
    svg.append("</svg>")
    (AQUI / "desenho-cotado.svg").write_text("\n".join(svg), encoding="utf-8")
    print("desenho-cotado.svg", round(total_w), round(alt))


if __name__ == "__main__":
    main()
