# Escolha de projeto no FNK0104S

A placa mantém duas aplicações residentes, com a tabela de partições original:

| Projeto | Partição | Endereço | Espaço |
|---|---|---|---|
| Hermes | app0 | 0x10000 | 3 MiB |
| Painel | app1 | 0x310000 | 3 MiB |

Ao ligar a alimentação, o menu aguarda um toque em **Painel** ou **Hermes**. Não existe temporizador nem escolha automática. O botão físico BOOT serve de alternativa para escolher Hermes. Enquanto o menu aguarda, o microfone permanece fechado e não se inicia a ligação ao agente. A escolha de projeto não depende de Internet.

Se a escolha exigir mudar de partição, uma marca NVS de utilização única permite entrar diretamente na aplicação escolhida após esse reinício. A marca só vale para um reinício por software e é consumida no arranque; uma nova ligação à corrente apresenta sempre o menu.

## Controlos locais de manutenção

A API na porta 8088 exige a chave privada do backup; o utilitário lê-a sem a imprimir:

```
.venv/bin/python projetos.py status
.venv/bin/python projetos.py menu
.venv/bin/python projetos.py painel
.venv/bin/python projetos.py hermes
```

`hermes` e `painel` selecionam aplicações já instaladas. Não gravam firmware.

Para atualizar Hermes, entrar primeiro no Painel; depois usar `projetos.py atualizar-hermes`, que envia a imagem verificada por ArduinoOTA para app0. Para atualizar o painel, entrar primeiro no Hermes e usar `projetos.py atualizar-painel`, que escreve exclusivamente app1, verifica a assinatura da imagem esperada e mantém o projeto em execução.

Os scripts USB do painel escrevem app1 (0x310000). Não gravar o ficheiro merged, bootloader, tabela de partições ou app0 com o painel. O original permanece no backup verificado `backups/20261106-131014-painel/`.

## Tailscale

O Hermes foi compilado com TailTiny, a integração experimental Tailscale já existente no SDK. Não é o cliente Linux completo: usa o protocolo WireGuard e ligação direta/DERP para alcançar o servidor pelo IP Tailscale 100.100.100.1. A sincronização de hora também fica ativa quando a Tailscale é utilizada, para validar os certificados TLS.

É necessária uma auth key Tailscale para o registo inicial. Não a guardar em código, documentação, logs ou commits. O ficheiro local opcional `.secrets/tailscale-auth-key` está excluído do Git e deve ter permissões 600.

Fora de casa continua a ser necessário Wi-Fi com Internet, por exemplo um hotspot de 2,4 GHz. A placa não tem modem móvel. A Tailscale remove a dependência da rede doméstica/ponte SSH depois de provisionada e validada. Não considerar o acesso externo validado apenas por compilar.

## Evidência

- Compilação Arduino do painel: 1 280 992 bytes; imagem verificada com esptool.
- Compilação IDF do Hermes: ver os manifestos privados em `firmwares/`.
- Três executáveis de testes do SDK passaram; teste adicional de marca NVS e limites dos cartões em `project-tools/test-project-boot.cpp`.
- Pré-visualização usa o mesmo renderer do menu Hermes: `project-tools/boot-menu-preview.cpp`.
- O teste físico de desligar e voltar a ligar a alimentação deve ser registado separadamente dos testes por API/reinício.

Validação real por API: Hermes → Painel → Hermes passou sem regravação;
os dois menus aceitaram escolha explícita. Após reinício para o menu, chamada
recusada e microfone fechado; continuou à espera após 35,1 s. Estado final:
menu aberto. Relatório: `firmwares/dualboot-validation.json`. Tailscale ainda
sem chave e desligada. Corte físico de alimentação e hotspot externo não testados.
