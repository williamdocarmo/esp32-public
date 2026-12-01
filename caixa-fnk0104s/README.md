# Caixa Freenove FNK0104S — v1 para imprimir

Caixa de duas peças para a placa de 4,0" (ESP32-S3, 480×320, toque capacitivo), com bateria LiPo 1S (YELUFT 3000 mAh, 65 × 35 × 10 mm, ficha Micro JST 1.25) e altifalante 40×28×12 mm no interior.

## Ficheiros para imprimir (`stl/`)

| Ordem | Ficheiro | Medidas na mesa | Orientação |
|---|---|---|---|
| 1 | `teste_encaixe_frente.stl` | 118,4 × 82,4 × 10 mm | já orientado: face do ecrã na mesa |
| 2 | `frente_corpo.stl` | 118,4 × 82,4 × 30 mm | já orientado: face do ecrã na mesa |
| 3 | `tampa_traseira.stl` | 118,4 × 82,4 × 21,8 mm | já orientado: exterior na mesa |

Imprime primeiro o teste (anel de 10 mm): confirma que a placa entra, que a janela fica bem centrada no ecrã e que o furo do MIC coincide. Se estiver bem, imprime a frente e a tampa. Nenhuma peça precisa de suportes.

- [Instruções de impressão e montagem](LE-ME.txt)
- [Medidas: origem e grau de confiança](MEDIDAS-DA-UNIDADE.md)
- [Desenho cotado](desenho-cotado.svg)
- `gerar_caixa.py`: modelo paramétrico (Python + manifold3d). Para alterar uma medida, muda o valor no topo e volta a gerar.
- `desenho_cotado.py`: gera o `desenho-cotado.svg` a partir dos mesmos parâmetros.
- `stl/montagem/`: peças no referencial de montagem e volumes ilustrativos (PCB, vidro, bateria, altifalante), só para visualizar. Não são para imprimir.
- `antigo/`: SCAD e esquema preliminares de 03/11, substituídos por esta versão.

## Regenerar

```bash
python3 -m venv .venv-cad
.venv-cad/bin/pip install manifold3d trimesh numpy
.venv-cad/bin/python gerar_caixa.py      # escreve stl/*.stl e stl/resumo.json
.venv-cad/bin/python desenho_cotado.py   # escreve desenho-cotado.svg
```

O OpenSCAD do Homebrew está desativado desde 01/09/2026 (Gatekeeper); por isso o modelo passou para Python.
