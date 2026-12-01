# esp32-public — Freenove FNK0104S como gadget de voz do Hermes Agent

Este repositório documenta e entrega tudo o que foi usado para transformar uma
**Freenove ESP32-S3 Display 4" (FNK0104S)** num **assistente de voz de mesa**
ligado ao [Hermes Agent](https://github.com/NousResearch/hermes-agent): você
aperta um botão, fala, e ouve a resposta pelo alto-falante. Funciona com bateria,
em qualquer rede Wi-Fi, e ainda acessível de fora de casa por Tailscale.

Aqui está o firmware (SDK com as adaptações para esta placa), a caixa 3D com
espaço para bateria e alto-falante, os scripts de gravação, os custos reais e
as configurações de integração com o Hermes.

> Sem afiliação com a Freenove, Nous Research ou Tailscale. Projeto pessoal
> aberto para quem quiser repetir.

## O que ele faz

- **Voz bidirecional**: segure o botão **talk**, fale, e o Hermes responde por voz (STT + TTS do seu Hermes).
- **Botões**: talk (push-to-talk), touch na tela e cancel (interrompe a resposta).
- **Tela 480×320 IPS** com HUD de estado, painel de sessões e relógio.
- **Bateria LiPo 1S** com leitura de tensão e carga por USB.
- **Emparelhamento obrigatório**: o dispositivo só entra no gateway depois de aprovado com um código (`hermes gadget pair`).
- **Atualização OTA** direto do Hermes (`hermes gadget update`).
- **Acesso remoto**: cliente WireGuard leve embutido (TailTiny) para falar com o Hermes pela tailnet.
- **Boot duplo**: um segundo firmware "residente" pode viver no slot OTA_1 e ser escolhido no boot (ver `DUAL-BOOT.md`).

## Lista de material e custos

Detalhes completos em [`CUSTOS.md`](CUSTOS.md). Resumo:

| Item | Modelo | Preço pago | Observação |
|---|---|---|---|
| Placa | Freenove ESP32-S3 Display 4" IPS touch — **FNK0104S** (rev A1B0) | **US$ 27,99** (frete grátis), compra direta na loja Freenove, out/2026 | ESP32-S3 WROOM-1, 16 MB flash, PSRAM, ST7796 + FT6336, conector SPEAKER, BAT (MX1.25), microSD, microfone ES8311 |
| Bateria | LiPo 1S 3,7 V **3000 mAh** com conector Micro JST 1,25 e proteção (YELUFT, Amazon.es) | **17,22 €** | cabe no berço da caixa (65 × 35 × 10 mm). Não solda |
| Caixa 3D | `caixa-fnk0104s/` (frente + tampa), Impressão 3D Portugal, PETG/PLA preto | **24,19 €** (19,20 € + 4,99 € de envio) |
| Alto-falante | o que vem no kit da Freenove (34 mm) | incluso | liga no conector SPEAKER |

Total: **US$ 27,99 + 41,41 €** (bateria + caixa impressa).

## Hardware: o que importa nesta placa

- **Revisão A1B0 = 480×320.** O modelo atual da loja (FNK0115) é 800×480 e tem outra PCB; confira o silk da sua placa antes de imprimir a caixa.
- **Alto-falante**: conector `SPEAKER` (JST PH1.25). O amplificador tem enable **ativo em nível baixo**; o firmware o liga só durante a reprodução e desliga depois, para não aquecer nem zumbir (ver changelog do SDK).
- **Bateria**: conector `BAT` MX1.25, **BAT+ = pino 1**. Confirme com multímetro antes de plugar (USB ligado, o pino com ~4,1 V é o +).
- **Medidas**: lado longo ~110–121 mm, lado curto 51 mm. Tudo em `caixa-fnk0104s/MEDIDAS-DA-UNIDADE.md`.
- Esquemático e pinout oficiais: `github.com/Freenove/Freenove_ESP32_S3_Display` e `docs.freenove.com/projects/fnk0104`.

## Firmware

O firmware é o do projeto aberto
[Adolanium/hermes-gadget-sdk](https://github.com/Adolanium/hermes-gadget-sdk)
(versão de plugin 0.5.0), vendored em `hermes-gadget-sdk/` com um perfil de placa
**`freenove-fnk0104s`** e componentes extras:

- `firmware/esp32/boards/freenove-fnk0104s/` — perfil da placa (pinos, tela, áudio, `sdkconfig.defaults`).
- `firmware/esp32/components/tailtiny/` — cliente Tailscale/WireGuard para ESP32.
- `firmware/esp32/components/wireguard_lwip/` — WireGuard sobre lwIP.
- `firmware/esp32/main/fnk0104s_control.hpp` — servidor de controle HTTP (porta 8088) com `/console`, `/panel`, `/install-panel`, `/crash-dump`.
- Espressif IoT Development Framework (ESP-IDF) + PlatformIO/Arduino para o painel residente.

Compile e grave (USB):

```bash
cd hermes-gadget-sdk/firmware/esp32
idf.py set-target esp32s3 build
idf.py -b /dev/ttyACM0 flash monitor      # ou ./gravar-usb.sh ajustando o caminho
```

Ou pelo navegador com o instalador do SDK (`site/`), que grava por Web Serial e já pede Wi-Fi e o endereço do servidor Hermes.

## Integração com o Hermes Agent (passo a passo)

Requisitos: Hermes Agent **0.21.6 ou mais novo**, com um provedor de **STT** e uma **voz (TTS)** configurados.

1. **Instalar o plugin do gadget** (está em `hermes-gadget-sdk/plugin/`, ou direto do upstream):

   ```bash
   hermes plugins install https://github.com/Adolanium/hermes-gadget-sdk/tree/main/plugin --enable
   hermes gateway setup        # escolha "Hermes Gadget" e reinicie o gateway
   ```

2. **Descobrir o endereço do servidor**: `hermes gadget info` mostra a URL WebSocket (porta **8765**, caminho `/gadget`), por exemplo `ws://192.168.1.20:8765/gadget`.

3. **Configurar a placa**: ligue-a pelo USB, abra o instalador em https://adolanium.github.io/hermes-gadget-sdk/installer.html, escolha a placa **Freenove FNK0104S**, informe o nome do Wi-Fi, a senha e o endereço do servidor. O firmware guarda tudo na NVS.

   Sem navegador, dá para configurar pela rede de setup que a placa abre (`Hermes-XXXX`, página em `http://192.168.4.1`) ou pelo console serial:

   ```
   set wifi "NomeDaRede" "senha"
   set server ws://192.168.1.20:8765/gadget
   ```

4. **Emparelhar**: no servidor, `hermes gadget pair` gera um código; a placa mostra o `device_id` na tela. Aprove e ela vira um chat direto do Hermes.

5. **Falar**: segure o botão **talk** e fale. O Hermes transcreve, responde e o áudio volta pelo alto-falante.

6. **Acesso fora de casa (opcional)**: `set tailnet on` com a chave do seu tailnet (`set ts_key …`). O firmware usa o TailTiny para alcançar o servidor pela Tailscale. Detalhes em `hermes-gadget-sdk/docs/tailnet.md`.

7. **Manter atualizado**: `hermes gadget update <dispositivo> --latest` envia o firmware novo por OTA.

### Configuração de segurança do gateway

No `~/.hermes/config.yaml`, limite quem chega à porta 8765:

```yaml
platforms:
  gadget:
    host: 192.168.1.20          # só a interface da sua LAN; use wss:// se a rede for partilhada
    allowed_users: []           # em branco = emparelhamento obrigatório
```

Outras peças usadas aqui e inclusas em `project-tools/`:

- `homeassistant-gadget-plugin/` — plugin que deixa o gadget falar com o Home Assistant.
- `azure-speech-plugin/` — STT/TTS pelo Azure Speech (alternativa ao provedor padrão).
- `live-voice-test.py` — teste ponta a ponta de voz.
- `verify-dualboot.py`, `backup.py`, `prepare-backup.py` — verificação do boot duplo e backup da flash.

## Caixa 3D

Em `caixa-fnk0104s/`: modelo paramétrico (`gerar_caixa.py` + OpenSCAD), desenho cotado em SVG, STLs prontos (`stl/frente_corpo.stl`, `stl/tampa_traseira.stl`), peça de teste de encaixe (`stl/teste_encaixe_frente.stl`) e uma montagem virtual com placa, bateria, alto-falante e vidro.

- Imprimir em **PETG ou PLA, 0,2 mm**, frente com a janela do tela virada para cima.
- Imprima primeiro o **teste de encaixe** (~5 g) antes das peças inteiras.
- Berço da bateria: 38 × 69 mm; grade de furos para o alto-falante; janela para USB, microSD e BAT.
- Instruções completas em `caixa-fnk0104s/LE-ME.txt`.

## Documentação do projeto

| Arquivo | Conteúdo |
|---|---|
| `HUD-SCREEN.md` | Tela, HUD e painéis |
| `DUAL-BOOT.md` | Dois firmwares na mesma placa e menu de boot |
| `hermes-gadget-sdk/docs/` | Documentação oficial do SDK (placa, instalação, tailnet, hardware) |

> **Firmware do painel (dual-boot)**: o segundo firmware citado em `DUAL-BOOT.md` e nos scripts (`painel-residente/`) fica em um repositório privado. Os scripts de gravação e o `projetos.py` esperam esse checkout local, além dos segredos locais (`painel-residente/secrets.h` e a chave de backup), que não são públicos.

## Problemas que já enfrentamos

- **Silêncio total** mesmo com o par emparelhado: o amplificador da FNK0104S tem enable ativo-baixo; versões antigas do firmware deixavam-no desligado. O perfil atual liga durante a reprodução e desliga ao terminar.
- **Mensagens de voz vazias**: quase sempre microfone/codec (ES8311) ou alimentação por USB fraca; reinicie a alimentação e teste de novo.
- **A placa some da rede depois de um flash**: o mDNS muda; ache o IP novo com `nmap -Pn -p 8088 --open 192.168.1.0/24` (só ela e algumas impressoras HP abrem a 8088).
- **Hang sem pânico**: `/crash-dump` na porta 8088 entrega o core dump; `POST /panel` reinicia a placa remotamente.
- **A atualização do núcleo do Hermes quebrou a voz**: o `_synthesize_auto_tts` do plugin passou a receber um argumento extra; a correção está no plugin deste repositório (aceita `*args, **kwargs`).

## Licenças

O `hermes-gadget-sdk/` mantém a licença e os avisos do upstream (`LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`, `LICENSES/`). WireGuard-lwIP é BSD-3-Clause; TailTiny segue a licença do projeto original. O resto do repositório é disponibilizado como está, sem garantia.
