# Ecrã Hermes FNK0104S

Layout 480×320, fundo escuro com ciano e roxo. Mantém o avatar do Hermes e
usa seis bandas de desenho para só atualizar as zonas que mudam.

| Zona | Conteúdo / controlo |
| --- | --- |
| Topo | Hermes / agent e ligação online/offline |
| Estado | A ouvir, a pensar, a pesquisar, a falar, mic mutado ou em espera |
| Atividade | Nível real do microfone e indicação explícita aberto/em espera/mutado |
| Mensagem | Prévia da fala transcrita durante processamento ou da resposta mais recente |
| Mute | Fecha o microfone mantendo a chamada e a saída de som; preferência persistente |
| Cortar | Para a resposta imediatamente e retoma escuta se a chamada não estiver mutada |
| Volume | Menos, barra arrastável e mais; 0–100%, sem gravar flash durante cada movimento |
| Chamada | Ligar / desligar sempre acessível |

O estado “a pesquisar” vem de mensagens reais de atividade do servidor, não
de um temporizador. Aprovações e definições mantêm os controlos próprios.
Tocar no corpo do ecrã e BOOT continuam a interromper a resposta, mas os
controlos de mute e volume têm prioridade para evitar toques acidentais.

Mute mantém-se após desligar/reiniciar. A chamada começa desligada após
reinício ou perda de rede. Ativar o microfone com a chamada desligada não
abre gravação. Uma gravação parcial é descartada ao mutar ou desligar.

Versão instalada: `0.5.0-fnk-hud.1`. Testes dedicados cobrem mute durante
captura/reprodução, ausência de transmissão de frames enfileirados depois do
mute, persistência, corte sem desligar, volume imediato, persistência só no
fim do arrasto, hitboxes, estado real de pesquisa e perguntas digitadas.

Validação na placa concluída: mute manteve a chamada e fechou captura;
o altifalante reproduziu a resposta com o mic mutado; cortar parou a saída
sem desmutar; desmutar retomou a captura; alteração de volume foi confirmada
no dispositivo e restaurada para 100%. Estado final: chamada desligada,
microfone fechado, mute desativado, emparelhado no perfil agent. Relatório
privado em `firmwares/hud-validation.json`.

Previews com o renderer real: `project-tools/render-hud-preview.sh`.
