# Medidas da unidade — revistas a 03/11/2026

Fontes: as seis fotografias do dono em `referencias/` (fita métrica) e as imagens oficiais da Freenove `FNK0104S_Top.png` (frente) e `FNK0104S_Bottom.png` (traseira). Não existe desenho mecânico oficial cotado; as cotas abaixo resultam destas fontes e o desenho tem folgas para absorver o erro de cada uma.

## Valores usados na v1

| Elemento | Valor no modelo | Origem | Como o desenho absorve o erro |
|---|---|---|---|
| PCB | 108 × 60 × 1,6 mm | fotos com fita: 108 e 59–61 mm | encaixe de 109,6 × 61,6 (0,8 mm por lado) |
| Furos da PCB | 100 × 52 mm entre centros | proporção dos furos na foto oficial Top, escalada a 108 × 60; coincide com a estimativa anterior | os pilares da tampa só encostam (Ø7 mm), não entram nos furos: aceitam ±1,5 mm |
| Vidro | 91,8 mm de largura, altura total da placa | foto oficial Top: margens de 7,8 e 8,4 mm | as cantoneiras ficam fora do vidro |
| Área visível | janela de 86 × 57 mm | painel 4,0" 480×320 com área ativa de 83,5 × 55,7 mm (ficha ES3C40P do mesmo formato) | 1,2 mm de margem por lado; o vidro apoia 1,5 mm no aro |
| Espessura do módulo LCD (vidro → PCB) | 4,0 a 6,0 mm | **não medida** | pilares da tampa ficam a 1–3 mm da PCB; espuma EVA de 3 mm preenche |
| Componentes atrás da PCB | até 4,5 mm | fotos (conectores laterais, SD, USB, botões) | 5 mm ou mais de folga até à bateria/altifalante |
| USB-C | centro Y ≈ 0, sai 1,8 mm da PCB | três fotos | abertura 13,5 × 8,5 mm onde entra a capa da ficha |
| RESET / BOOT | (50,1; +15) e (50,1; −13,5) mm | fotos: diferem até 1,5 mm | furos Ø4,6 com tubo-guia; carregar com um palito |
| MIC | (−48,1; +15,4) mm, vista de frente | serigrafia na foto oficial Top | furo Ø2,5 |
| Altifalante | 40 × 28 × 12 mm | fotos: 39,6 × 27,6; 12 mm dado pelo dono; formato comercial "4028" | berço com 0,8 mm de folga por lado |
| Bateria | YELUFT 3000 mAh, 65 × 35 × 10 mm (±2) | ficha Amazon.es B0F18QM8SJ, já com Micro JST 1.25 | berço de 38 × 69 mm (aceita 67 × 37 × 12); a EEMB 55 × 34,5 também cabe, presa com fita |

Coordenadas: origem no centro da placa, vista de frente (ecrã para ti), X para a direita (USB-C à direita), Y para cima.

## Como as fotos foram lidas

- Placa, lado longo: bordas a 0,4 e 11,2 cm na fita → 108 mm. Lado curto: 0,1 e 6,0 cm → 59 mm; a foto vertical dá cerca de 61. Usa-se 60 com folga.
- Foto oficial Top (955 × 520 px, placa inteira): centros dos furos a 34,5 / 920,5 px em X e 36,5 / 489 px em Y → 92,8 % e 87,0 % da placa → 100,2 × 52,2 mm.
- Altifalante: 495 px a 125 px/cm → 39,6 mm; 370 px a 134 px/cm → 27,6 mm.

## O que continua por confirmar fisicamente

1. Espessura do módulo LCD. O desenho aceita 4–6 mm; fora disso, muda `MODULO_T_MAX` em `gerar_caixa.py`.
2. Face acústica do altifalante: virar para a grelha a face com o orifício de som.
3. Polaridade da bateria: a placa não tem + e − marcados junto ao conector BAT. Medir ou confirmar com a Freenove antes de ligar.

O teste de encaixe (`stl/teste_encaixe_frente.stl`) serve para confirmar placa, janela e MIC antes de imprimir as peças completas.
