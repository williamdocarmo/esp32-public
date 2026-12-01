# Custos e compras

Valores realmente pagos, na moeda da compra. Onde não há registro, está dito.

## Placa — Freenove ESP32-S3 Display 4" (FNK0104S)

| | |
|---|---|
| Loja | store.freenove.com (compra direta, out/2026) |
| Modelo | Freenove ESP32-S3 Display 4" IPS capacitive touch, rev **A1B0**, 480×320 |
| Subtotal | US$ 27,99 |
| Frete | US$ 0,00 (envio padrão da China, 11 a 15 dias úteis) |
| Impostos | US$ 0,00 |
| **Total pago** | **US$ 27,99** (PayPal) |

Especificações: ESP32-S3 WROOM-1, 16 MB flash, PSRAM octal, tela ST7796 SPI + touch FT6336 I2C, codec de áudio ES8311 com microfone, conector de alto-falante (JST PH1.25), conector de bateria (MX1.25), leitor microSD, USB-C.

Por que esta e não outra: o FNK0114 é tela TN com touch resistivo; os clones de 4" ficam em ~26,50 € com portes e demoram de 9 de dezembro a 6 de janeiro, sem caixa pronta. A Freenove entrega o STEP oficial pelo suporte (respondem em ~1 dia útil).

## Bateria

| | |
|---|---|
| Modelo | LiPo 1S 3,7 V, 3000 mAh, com proteção e conector Micro JST 1,25 (YELUFT, Amazon.es B0F18QM8SJ) |
| Dimensões | 65 × 35 × 10 mm |
| Preço pago | **17,22 €** (Amazon.es, pedido em 03/11/2026) |

Atenção: a EEMB da Amazon.es vem com conector PH2.0, que **não** encaixa no BAT da placa (MX1.25).

## Impressão 3D da caixa

| | |
|---|---|
| Serviço | **Impressão 3D Portugal** (impressao3dportugal.pt), pedido em 03/11/2026 |
| Peças | frente e tampa (`caixa-fnk0104s/stl/`), qualidade 0,2 mm, preenchimento 20%, cor preta |
| Impressão | **19,20 €** (uma peça em PLA robusto, ~36,5 g; outra em PETG, ~46,9 g) |
| Envio | **4,99 €** (VASP Expresso) |
| **Total pago** | **24,19 €** (IVA incluído; MB Way) |

Antes de encomendar recebi um orçamento de 16,56 € em PLA sem envio; a A JLC3DP não oferece PETG.

## Alto-falante

O que acompanha o kit Freenove (34 mm, quadrado-arredondado). Sem custo extra.

## Outros custos indiretos

- **Hermes Agent**: software livre. O STT/TTS depende do provedor que você configurar (há opções gratuitas e pagas).
- **Tailscale**: plano gratuito basta.
- **Eletricidade**: irrelevante (ESP32-S3 consome poucos watts; ver `docs/VOICE-POWER-RESEARCH-20261108.md`).
