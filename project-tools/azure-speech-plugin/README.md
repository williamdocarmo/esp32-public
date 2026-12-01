# Azure Speech para o perfil agent

Plugin local, escrito para os contratos públicos `TTSProvider` e
`TranscriptionProvider` do Hermes instalado. Regista `gadget_azure` em ambos
os catálogos, sem alterar o núcleo Hermes ou o firmware Gadget.

A configuração privada fica em `tools/azure-speech-test-20261107/config.json`
do perfil, com `AZURE_SPEECH_KEY` e `AZURE_SPEECH_REGION`, modo 600.
O plugin deve ficar em `plugins/azure-speech-gadget/` desse mesmo perfil.

Selecionar `stt.provider: gadget_azure` e `tts.provider: gadget_azure` apenas
no perfil pretendido. Isso afeta os canais de voz desse perfil; não outros
perfis. Preservar a configuração anterior para retorno.

STT recebe gravações completas, converte para PCM16 mono de 16 kHz e usa a
API REST de áudio curto. Divide gravações maiores em segmentos de 50 s para
respeitar o limite de 60 s; a separação pode cortar uma palavra na fronteira.
O caminho Gadget atual envia uma gravação após terminar a fala. Este plugin
não acrescenta legendas ao vivo nem reconhecimento enquanto o bot fala.

TTS usa `pt-BR-AntonioNeural`. `stream(format="pcm")` entrega amostras s16le
mono de 24 kHz sem cabeçalho; pode ser consumido pelo streaming por frases do
Hermes. O caminho de ficheiro produz MP3 ou WAV e devolve a extensão real.
Não há troca silenciosa para outro fornecedor em caso de erro.

Os logs mostram apenas tempos e tamanhos. Os testes locais de contrato
usam HTTP/ffmpeg simulados e as classes reais do Hermes; não comprovam
som audível, eco, estabilidade da rede ou a qualidade de uma voz humana.

Referências dos protocolos (implementação própria, sem copiar SDKs):

- https://learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-text-to-speech
- https://learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-speech-to-text-short
