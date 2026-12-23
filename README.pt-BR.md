<p align="center"><img src="https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/assets/hero.webp" alt="ReelForge para Claude Code" width="100%"></p>

# ReelForge para Claude Code

**Edite vídeo 100% por código, a partir do Claude Code Desktop e do Codex Desktop, no Windows ou no Mac.** Sem timeline gráfica, sem arrastar clipes: você descreve a
edição, o agente roda um pipeline determinístico e cada decisão vira um
arquivo que você lê, compara e versiona no Git.

[![CI](https://github.com/rogerpimenteladv/reelforge-claude-code/actions/workflows/ci.yml/badge.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/pyproject.toml)
[![Claude Code + Codex Desktop](https://img.shields.io/badge/Claude_Code_%2B_Codex-Desktop_Windows_%7C_Mac-D4AF37.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/ECOSYSTEM.md)
[![PyPI](https://img.shields.io/pypi/v/reelforge-claude-code.svg)](https://pypi.org/project/reelforge-claude-code/)

[Read in English](README.md) ·
**[Dashboard interativo](https://rogerpimenteladv.github.io/reelforge-claude-code/)** ·
[Guia do Studio](docs/STUDIO.md) · [Benchmark](docs/BENCHMARK.md) · [Biblioteca de cenas](docs/SCENE-LIBRARY.md) · [Banco de prompts](docs/PROMPT-BANK.md) · [Comparação honesta](docs/COMPARISON.md) ·
[Brainstorm](docs/BRAINSTORM.md) · [Fluxo completo](docs/FLOW.md) · [Ecossistema](docs/ECOSYSTEM.md) · [Cinema](docs/CINEMA.md) · [Arquitetura](docs/ARCHITECTURE.md) · [Tracking-áudio](docs/TRACKING-AUDIO.md) · [Voz](docs/VOICE.md) · [Motion/B-roll/3D](docs/MOTION-BROLL-3D.md) · [Workflows](docs/WORKFLOWS.md) · [Roadmap](docs/ROADMAP.md) · [Guia Windows](docs/WINDOWS-CLAUDE-CODE-DESKTOP.md)

<p align="center"><img src="https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/assets/pipeline.svg" alt="Pipeline do ReelForge" width="100%"></p>

## Instalação

Escolha primeiro o seu ramo:

- **Máquina limpa** (falta Git, Python 3.11+ ou FFmpeg): rode o
  instalador de um comando do seu sistema abaixo. Não comece por
  `pip install` nem `git clone` — o instalador traz os pré-requisitos.
- **Já tem Python 3.11+ e FFmpeg**: use o ramo do `pip install`
  abaixo (depois adicione o plugin do Claude Code, ou a rota do
  Codex, como descrito em seguida). O marketplace do plugin e a rota
  de clone do Codex também precisam de **Git** (eles clonam); sem
  Git, rode antes o instalador de um comando ou instale o Git.

### Máquina limpa — instalador de um comando

Windows (verifica/instala Git, Python 3.11+ e FFmpeg via winget se faltarem).
Requer winget (App Installer da Microsoft Store, padrão no
Windows 11); sem ele, instale Git, Python 3.11+ e FFmpeg manualmente
antes:

```powershell
irm https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.64/install.ps1 | iex
```

Mac (verifica o Git — pode vir das Command Line Tools da Apple — e
instala Python 3.11+ e FFmpeg via brew se faltarem). O Homebrew (`brew`) só é necessário se faltar Git utilizável (via brew ou Command Line Tools da Apple), Python 3.11+ ou
FFmpeg — num Mac limpo faltam, então, na prática, instale o
Homebrew antes, de https://brew.sh, e só depois rode o instalador.
O instalador usa o `brew`, mas não o instala. O Git pode vir das
Command Line Tools da Apple:

```bash
curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.64/install.sh | env -u BASH_ENV -u ENV bash
```

### Já tem Python 3.11+ e FFmpeg — pip

```text
pip install reelforge-claude-code
reelforge doctor
```

Ressalvas do `pip install` puro: o script `reelforge` cai na pasta de
scripts do seu Python, que pode não estar no PATH (aí `reelforge` dá
"não encontrado" mesmo com a instalação ok — reabra o app/terminal
depois de corrigir o PATH, ou use o instalador de um comando acima,
que persiste o PATH). Num Python externally-managed (PEP 668, ex.:
Python do Homebrew/Debian) o pip recusa com
`externally-managed-environment`: use `pipx install
reelforge-claude-code` (depois `pipx ensurepath`), um virtualenv, ou o
instalador de um comando, em vez de `--break-system-packages`.

## Codex Desktop (Windows ou Mac)

No Codex Desktop (Windows ou Mac), duas
rotas — não misture as duas. **Rota A, clone do repositório (precisa de Git):** clone
e abra no Codex — `AGENTS.md` carrega os 3 modos e as regras e
`.codex/config.toml` registra o MCP, sem registro global nem cópias
de arquivos; mas o clone sozinho não instala o motor: em máquina
limpa rode antes o instalador de um comando acima, senão
`pip install reelforge-claude-code`; depois reabra o Codex Desktop
(para herdar o PATH atualizado) e peça `reelforge doctor`.
**Rota B, seu próprio projeto (global, sem clone):**
`pip install reelforge-claude-code` instala o motor primeiro (e o
MCP, 9 ferramentas; para transcrição local,
`pip install "reelforge-claude-code[transcribe]"`); depois registre o
servidor MCP globalmente com
`codex mcp add reelforge -- /caminho/absoluto/reelforge mcp` (caminho absoluto: apps GUI podem não herdar o PATH do shell; descubra com `where.exe reelforge` no Windows ou `command -v reelforge` no Mac — se nenhum imprimir caminho, use o instalador de um comando, que persiste o PATH, e reabra o app) e coloque **os dois**,
`AGENTS.md` **e** `CLAUDE.md`, na raiz do projeto, baixados direto
do GitHub (sem precisar clonar):
https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/AGENTS.md
e
https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/CLAUDE.md
(o `AGENTS.md` aponta para o `CLAUDE.md` com as regras completas de edição); depois reabra o Codex Desktop e peça `reelforge doctor` (comandos/skills/agentes/hook são do plugin do
Claude Code, não do Codex; no Codex escolha o modo no chat).

## Fluxo completo (passo a passo)
Instalador de máquina limpa primeiro se faltarem Git/Python/FFmpeg,
depois instalar dentro do app (Claude Code Desktop ou Codex Desktop,
Windows ou Mac) -> primeira interação oferece os 13 repositórios companheiros
(você escolhe, licenças conferidas) -> escolha 1 de 3 modos:
1) Referência + narração + clonagem de voz; 2) Editar com referência;
3) Editar do zero (24 estilos, 52 templates cinema, 768 cenas).
Envie só o que o modo pede; o agente analisa, constrói para superar
as referências (matriz de superioridade medida no loop de QA, nunca
garantida), renderiza e roda o loop de QA até passar, atingir o
máximo de iterações ou o usuário parar (subagentes no
Claude Code; no Codex, o mesmo fluxo via `AGENTS.md` + MCP) ->
vídeo final + pacote de legenda (pacote do `reelforge seo` — título,
descrição, hashtags, capítulos — mais o SRT remapeado do
`reelforge captions work/transcript.json --edl work/edl.json --format srt -o work/captions.srt`).
Sequência completa: [docs/FLOW.md](docs/FLOW.md).

## Primeira interação: escolha 1 de 3 modos

No Claude Code Desktop, inicie um modo pelo comando slash abaixo.
No Codex Desktop não há slash commands do ReelForge: escolha o modo
no chat e descreva — o `AGENTS.md` carrega os mesmos 3 modos/regras
e, neste clone, o `.codex/config.toml` registra o servidor MCP
(no seu projeto próprio não há `.codex/config.toml` — registre o
servidor MCP globalmente, ver rota B em docs/FLOW.md).

1. **Referência + narração** — envie vídeo(s) de referência, texto da
   narração e amostra de voz (consentimento); o agente constrói
   para superar as referências (subagentes no Claude Code; no Codex,
   o mesmo fluxo no chat via `AGENTS.md` + MCP; matriz de
   superioridade medida no loop de QA, nunca garantida) e clona a voz. Claude Code:
   `/reelforge-claude-code:onboard 1`
2. **Editar com referência** — referência(s) + vídeo bruto. Claude
   Code: `/reelforge-claude-code:remake`
3. **Editar do zero** — vídeo bruto + escolha de estilo (24 estilos,
   52 templates cinema, 768 cenas). Claude Code:
   `/reelforge-claude-code:edit-video`

Ecossistema companheiro (rea-video, hypit, openmotion, OpenMontage,
popost, reelmimic, MotionClone, capsule-cinema, BlendClone,
video-remake-kit, VoiceStudio, HyperFrames, video-shotcraft):
`reelforge ecosystem catalog` — oferecido na primeira interação,
instalado só com o seu consentimento, licenças conferidas. Veja
[docs/ECOSYSTEM.md](docs/ECOSYSTEM.md).

## Instalar dentro do Claude Code Desktop (Windows ou Mac)

O ReelForge vive dentro do Claude Code Desktop, não como um app
Windows avulso.

1. **Máquina limpa primeiro** (sem Git/Python 3.11+/FFmpeg ainda):
   rode o instalador de um comando acima (`install.ps1` no Windows,
   `install.sh` no Mac) antes do plugin — ele verifica/instala
   Git, Python 3.11+ e FFmpeg, instala o ReelForge via pip (tentando o
   extra `[transcribe]` e caindo para o pacote core com aviso se ele não
   instalar, ex.: Python mais novo que 3.12; a transcrição fica
   indisponível até o extra instalar no Python 3.11–3.12), persiste o
   PATH e roda o doctor. Reabra o Claude Code Desktop depois para
   herdar o novo PATH.
2. No Claude Code Desktop, rode
   `/plugin marketplace add rogerpimenteladv/reelforge-claude-code`
   e depois `/plugin install reelforge-claude-code@reelforge`:
   15 comandos, 6 skills, 6 agentes e hook de QA.
3. Se Python/FFmpeg já estavam presentes, instale o motor que o
   plugin opera com `pip install reelforge-claude-code==6.4.64`
   (pinado para casar com o plugin; instalação sem pin arrisca
   divergência CLI/plugin; fornece o CLI `reelforge` e o servidor MCP,
   9 ferramentas; adicione `[transcribe]` —
   `pip install "reelforge-claude-code[transcribe]==6.4.64"` —
   para transcrição local com faster-whisper). Garanta FFmpeg/FFprobe
   no PATH (Windows: winget; Mac: brew), reabra o Claude Code
   Desktop e rode `/reelforge-claude-code:doctor`
   (`/doctor` puro é o built-in do Claude Code, não o ReelForge).
   Comandos do plugin são namespaced; as formas curtas só aparecem
   dentro de um clone do repositório.


## Motor cinema — 52 templates, 28 demos ao vivo

Cenas de filme de produto por código — exemplos incluem: morph-blob hero,
prompt-to-product, dot-matrix reveal, dashboard flythrough, neon
finance, editorial collage, color morph, phone calm, orbit cards,
data counters, split compare, logo resolve.
As 28 demos são prévias ilustrativas em canvas no dashboard; o render FFmpeg
é gradiente animado + título kinetic por cena (easing/câmera vivem nos
metadados do plano/player, não como movimento no render).

```text
reelforge cinema templates
# só 3 cenas; sem --templates isto renderiza os 52 templates (~130s)
reelforge cinema render --title "Meu Produto" --templates morph-blob-hero,prompt-to-product,logo-resolve -o filme.mp4
```

## Por quê

Quem grava falando para a câmera perde horas no mesmo trabalho
mecânico: cortar pausas, legendar palavra por palavra, reenquadrar para
vertical, normalizar o volume, exportar de novo. O ReelForge transforma
esse trabalho num pipeline revisável que um agente de código opera de
ponta a ponta:

```text
source.mp4
  -> probe            (o que nós realmente temos?)
  -> transcript.json  (tempos palavra por palavra)
  -> edl.json         (cortes de pausa, nunca dentro de uma palavra)
  -> captions.ass     (legenda com destaque, remapeada após os cortes)
  -> final.mp4        (render FFmpeg, verificado com ffprobe)
```

A lista de decisões de edição é JSON puro. Se o agente propuser um corte
que você não gosta, você muda um número e renderiza de novo. Esse é o
ponto: **a timeline é código.**

## Recursos

- **Remoção de pausas pelos tempos das palavras** — mantém a fala,
  descarta silêncios longos e preserva respiro em cada corte.
- **Legendas com palavra em destaque** — seis estilos ASS
  (`cinematic-gold`, `clean-white`, `bold-yellow`, `neon-cyan`,
  `minimal-mono`, `karaoke-box`) e exportação SRT,
  remapeadas para a timeline editada para nunca dessincronizar.
- **Presets de plataforma** — Reels, TikTok e Shorts (1080×1920),
  YouTube (1920×1080), quadrado e retrato, com enquadramento cover,
  contain ou blur.
- **Render com teto de tempo** — todo render FFmpeg roda sob um
  timeout (padrão 6 horas; `--render-timeout SEGUNDOS` é aceito
  pelos dez comandos que rodam FFmpeg: `extract-audio`, `render`,
  `preview`, `transcribe`, `batch`, `broll`, `tracking`, `mix`,
  `approval` e `cinema`), para um FFmpeg travado não prender o CLI
  para sempre. Ele só vale nas ações que realmente rodam FFmpeg: é
  rejeitado em `broll scan|plan`, `tracking detect|plan` e
  `cinema templates|plan|player`, e combinado com qualquer
  `--dry-run` (nada roda para estourar o teto). Em `transcribe`,
  ele cobre só a extração de áudio pelo FFmpeg, não a inferência
  do Whisper.
- **Normalização de loudness** para −14 LUFS e barra de progresso
  dourada opcional, queimada pelo FFmpeg.
- **Nativo para Claude Code e Codex Desktop** — no Claude Code, o
  plugin carrega 15 comandos, 6 skills, 6 agentes, hook de QA e MCP
  com 9 ferramentas; no Codex, o `AGENTS.md` (mesmos 3 modos e
  regras) + MCP (via `.codex/config.toml` neste clone, ou registro
  global do MCP no seu projeto próprio) — comandos/skills/agentes/
  hook são componentes do plugin do Claude Code.
- **Primeira interação em 3 modos** — (1) referência + narração + clone
  de voz com consentimento, (2) editar com referência, (3) editar do
  zero (24 estilos, 52 templates cinema, 768 cenas). No Claude Code,
  `/reelforge-claude-code:onboard 1`, `/reelforge-claude-code:remake` e `/reelforge-claude-code:edit-video` (comandos do plugin são namespaced; `/doctor` puro é o built-in do Claude Code); no Codex, escolha o modo no
  chat (`AGENTS.md` + MCP, sem slash commands do ReelForge).
- **Ecossistema companheiro** — rea-video, hypit, openmotion,
  OpenMontage, popost, reelmimic, MotionClone, capsule-cinema,
  BlendClone, video-remake-kit, VoiceStudio, HyperFrames e
  video-shotcraft (`reelforge ecosystem catalog`), instalados só com
  consentimento do usuário e licenças conferidas.
- **Setup Windows e Mac** — `pip install reelforge-claude-code` para o
  motor/MCP (sem pin de propósito nesta rota engine-only/Codex: sem
  plugin para casar versão, sem skew); no Windows, `install.ps1` verifica ou instala Git, Python 3.11+ e FFmpeg via winget, instala o ReelForge via pip (`[transcribe]` com fallback), persiste o PATH e roda o doctor; no Mac, `./install.sh` verifica ou instala Git, Python 3.11+ e FFmpeg via brew, instala o ReelForge via pip (`[transcribe]` com fallback para o core, com aviso, igual ao Windows), persiste o PATH no perfil do shell de login (`~/.zprofile`, `~/.bash_profile` ou config do fish) e roda o doctor.
- **Planejador Studio** — `reelforge studio` transforma a transcrição
  num storyboard com função por cena (hook, número-prova, risco,
  B-roll, CTA), cues de visual/SFX/música e checklist de QA.
- **Motion graphics + tipografia cinética** — lower thirds, contadores
  com easing, gráficos animados, callouts, pontos de progresso e
  quatro estilos cinéticos como camadas ASS determinísticas
  (`reelforge motion`, `reelforge kinetic`), empilháveis com
  `--overlay-ass` repetível.
- **Motor de B-roll** — catálogo de assets com metadados sidecar,
  casamento por palavras-chave da frase (tokens, sem embeddings),
  manifesto de licenças e composição
  PiP/tela cheia/split (`reelforge broll scan|plan|render`).
- **Studio de clone de voz** — manifesto de consentimento, QA da
  amostra WAV, segmentação do roteiro e planos exatos de provedores
  locais/nuvem (XTTS, F5-TTS, OpenVoice, ElevenLabs) com divulgação
  de mídia sintética (`reelforge voice`).
- **Cenas 3D** — cenas hero em Three.js e scripts Blender Cycles com
  iluminação pronta para HDRI, materiais PBR e movimentos de câmera
  cinematográficos, mais uma shot list que declara os requisitos de
  fotorrealismo sem rodeio (`reelforge 3d`).
- **Tracking facial / reframe automático** — caminhos de crop
  suavizados a partir de JSON de detecções ou OpenCV local opcional
  (extra `[tracking]` — `pip install "reelforge-claude-code[tracking]"`,
  que adiciona o opencv-python; sem ele, alimente JSON de detecções de
  qualquer motor),
  só caixas e sem reconhecimento de identidade
  (`reelforge tracking`). Âncoras de callout ao lado do rosto
  existem só como helper de biblioteca
  (`reelforge.tracking.callout_anchor`) — a CLI não as expõe.
- **Detecção de retakes** — frases repetidas em até 45s são
  propostas para remoção, mantendo a tomada posterior sem juízo de
  qualidade (revise antes: repetição retórica intencional parece
  retake). Sem `--edl`, só relata as propostas; com `--edl` e `-o`,
  escreve uma cópia nova do EDL limpo, nunca editando o original
  no lugar (`reelforge retakes`).
- **Mix de música/SFX** — ducking sidechain sob a voz, cues de SFX da
  folha do Studio, whoosh/pop/hit/tick/riser/chime sintetizados
  embutidos (`reelforge mix`).
- **Prompt OS + biblioteca de cenas** — 100 briefs curados em 17
  categorias mais **768 prompts de cena gerados originais** (12
  categorias x 8 arquétipos x 8 técnicas) com previews canvas
  executáveis: **868 prompts/cenas contados** (`reelforge prompts list`,
  `reelforge scenes list`).
- **24 estilos de um comando** (`reelforge styles`, `render --style`):
  o `render --style` aplica só o color grade do estilo. O estilo de
  legenda, a cadência de punch-in e a densidade de música/SFX são uma
  receita listada por `reelforge styles` que você (ou o agente)
  aplica nos passos de legenda, plano e mix — não são aplicados pelo
  `render --style` em si.
- **Folha de aprovação + autocheck** (`reelforge approval`,
  `reelforge qa`): um frame por segmento (ponto médio) para aprovar
  antes de renderizar; pausas, hook, ritmo, fillers e orçamento de
  B-roll como evidência passa/falha, com alvos de tamanho da legenda
  e loudness (checagem de parâmetro, não medidos).
- **Exportação de timeline** (`reelforge export`): EDL CMX3600 e
  FCPXML para Premiere Pro / DaVinci Resolve.
- **Capa + pacote SEO** (`reelforge cover`, `reelforge seo`):
  tipografia de capa em ASS; linha de hook, palavras-chave,
  exatamente 5 hashtags, capítulos.
- **Servidor MCP + manifesto do plugin** (`reelforge mcp`,
  `.claude-plugin/`, `.mcp.json`): qualquer agente pode buscar
  as 9 tools do MCP (prompts search, cenas search/show, estilos,
  benchmark, templates cinema, plano cinema, catálogo do
  ecossistema, stats).
- **Instaladores** (`install.ps1`/`install.sh`): Windows winget / Mac
  brew Git/Python/FFmpeg + pip (com o fallback do `[transcribe]`
  acima) + PATH persistente + doctor.
- **Benchmark público** — checklist de recursos separado de adoção
  (`reelforge benchmark`, [docs/BENCHMARK.md](docs/BENCHMARK.md)).
- **Analytics editorial** — `reelforge analyze` reporta WPM, pausas,
  fillers e o hook dos primeiros 3 segundos antes de qualquer corte.
- **Transcrição local** — adaptador faster-whisper opcional (extra
  `[transcribe]`); por padrão sua mídia nunca sai da máquina — só sai
  se você escolher explicitamente um provedor de nuvem opcional
  (transcrição em nuvem, ElevenLabs) ou abrir uma página gerada que
  carrega biblioteca de CDN (cenas Three.js). O ReelForge em si não faz upload de nada; note que o app do agente é separado — o que você compartilha com o Claude Code/Codex, ou arquivos que o agente lê na sessão, é processado pelo provedor desse app (Anthropic/OpenAI) nos termos dele, então pipeline local não significa que o provedor do agente não veja nada.
- **Preview com safe zones**, **cards de título/lower-third**,
  **punch-in zooms**, **renders em lote** e seis estilos de legenda.
- **Dashboard interativo** — mapa do pipeline, simulador de legendas,
  construtor de comandos e banco de prompts pesquisável no GitHub
  Pages.
- **Zero dependências no core** (extras opcionais: `[transcribe]`, `[tracking]`) — só biblioteca padrão; o FFmpeg faz o
  trabalho pesado. As ações que renderizam com FFmpeg (render, batch, broll render, mix render/sfx, tracking render, cinema render, extract-audio) exibem o comando exato com `--dry-run`; outras ações com dry-run exibem JSON, mensagem ou o plano (broll scan/plan, tracking plan/detect, cinema plan/player); preview/approval extraem frames direto.

## Começo rápido (Windows)

Máquina limpa (ainda sem Git)? O `git clone` não pode ser o primeiro
passo: rode antes o instalador remoto de um comando —
`irm https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.64/install.ps1 | iex`
— reabra o PowerShell para ele ver o novo PATH e só então clone:

```powershell
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
New-Item -ItemType Directory -Force input, work, output | Out-Null
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
```

O `Setup-ReelForge.ps1 -Install` instala a CLI no `.venv` deste
clone, então ela fica em `.venv\Scripts\reelforge.exe` e **não** está
no seu PATH: os comandos do plugin e o servidor MCP chamam `reelforge`
puro. Adicione a pasta `.venv\Scripts` deste clone ao seu PATH de
usuário, ou rode também o `install.ps1` de um comando acima (pip
`--user` + PATH persistente). Depois reabra o **Claude Code Desktop**
para herdar o PATH atualizado, abra esta pasta, coloque um vídeo em
`input\` e peça (dentro deste clone a forma curta `/edit-video`; a
forma namespaced `/reelforge-claude-code:edit-video` só existe
depois de instalar o plugin):

> /edit-video reels — legendas douradas cinematográficas, sem cobrir meu
> rosto, me mostre o plano de cortes antes de renderizar.

Prefere o terminal? O mesmo pipeline na mão:

```powershell
.venv\Scripts\reelforge.exe doctor
.venv\Scripts\reelforge.exe probe input\source.mp4
.venv\Scripts\reelforge.exe extract-audio input\source.mp4 work\audio.wav
# o transcribe exige antes o extra opcional [transcribe]:
#   pip install "reelforge-claude-code[transcribe]"  (a 1ª execução baixa o modelo)
.venv\Scripts\reelforge.exe transcribe work\audio.wav -o work\transcript.json
.venv\Scripts\reelforge.exe plan work\transcript.json --source input\source.mp4 -o work\edl.json
.venv\Scripts\reelforge.exe captions work\transcript.json --edl work\edl.json -o work\captions.ass
.venv\Scripts\reelforge.exe render input\source.mp4 output\final.mp4 --preset reels --edl work\edl.json --captions work\captions.ass --progress-bar
```

Sem material à mão? `scripts/windows/Render-Example.ps1` (Windows) ou
`env -u BASH_ENV -u ENV bash scripts/macos/render-example.sh` (Mac; forma com bash porque o arquivo publicado via snapshot pode não ter o bit executável) sintetiza um clipe de teste e
roda o pipeline completo na transcrição de exemplo embutida.

## Começo rápido (Mac)

Máquina limpa (ainda sem Git)? O `git clone` não pode ser o primeiro
passo: rode antes o instalador remoto de um comando —
`curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.64/install.sh | env -u BASH_ENV -u ENV bash`
— reabra o Terminal para ele ver o novo PATH e só então clone:

```bash
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
mkdir -p input work output
./install.sh   # verifica o Git (pode vir das Command Line Tools), instala Python 3.11+ e FFmpeg via brew se faltarem, depois pip install + reelforge doctor
```

Esse comando já instala o pacote e roda o doctor — não precisa de
`pip install` nem `reelforge doctor` separados depois dele.

Reabra o **Claude Code Desktop** ou o **Codex Desktop**, abra esta
pasta, coloque um vídeo em `input/` e peça a edição como acima.
Dentro deste clone o comando do Claude Code é a forma curta
`/edit-video` (a forma namespaced
`/reelforge-claude-code:edit-video` só existe depois de instalar o
plugin); no Codex, descreva o modo no chat.
O pipeline na mão é idêntico ao do Windows, com o comando `reelforge`
puro e caminhos com barra normal. (`.venv/bin/reelforge` só vale se
você mesmo criou um `.venv` — o fluxo do Mac não cria um.)

```bash
reelforge doctor
reelforge probe input/source.mp4
reelforge extract-audio input/source.mp4 work/audio.wav
# o transcribe exige antes o extra opcional [transcribe]:
#   pip install "reelforge-claude-code[transcribe]"  (a 1ª execução baixa o modelo)
reelforge transcribe work/audio.wav -o work/transcript.json
reelforge plan work/transcript.json --source input/source.mp4 -o work/edl.json
reelforge captions work/transcript.json --edl work/edl.json -o work/captions.ass
reelforge render input/source.mp4 output/final.mp4 --preset reels --edl work/edl.json --captions work/captions.ass --progress-bar
```

## Transcrição

O ReelForge consome JSON de tempos por palavra nos formatos do
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) e
similares (`segments[].words[]` com `word`/`start`/`end`), uma lista
plana `words`, ou transcrições por segmento como fallback. A
transcrição em si é plugável de propósito: Whisper local por
privacidade, uma API de nuvem por velocidade — o pipeline de edição
não se importa. O adaptador local embutido (`reelforge transcribe`)
precisa do extra opcional:
`pip install "reelforge-claude-code[transcribe]"` (faster-whisper,
Python 3.11–3.12). Os instaladores de um comando tentam esse extra
primeiro e caem para o pacote core com aviso se ele não instalar — a
edição/render continua funcionando, a transcrição fica indisponível
até o extra instalar.

## Layout do projeto

```text
src/reelforge/        CLI, planejamento de edição, legendas, grafos FFmpeg
.claude/              15 comandos, 6 skills, 6 agentes (plugin Claude)
hooks/                Hook de QA (plugin do Claude Code)
.claude-plugin/       Manifestos do plugin + marketplace
.codex/               Config MCP do Codex Desktop (regras no AGENTS.md)
scripts/windows/      Setup PowerShell e render de exemplo
scripts/macos/        Render de exemplo no Mac (bash)
install.ps1 / .sh     Setup de um comando Windows (winget) / Mac (brew)
examples/             Transcrição, projeto e studio plan de exemplo
docs/                 Dashboard + FLOW, ECOSYSTEM, STUDIO, VOICE, arquitetura, roadmap e mais
tests/                Testes unitários (PYTHONPATH=src python3 -m unittest discover -s tests;
                      PowerShell: $env:PYTHONPATH='src'; py -m unittest discover -s tests)
```

## Status honesto

O ReelForge está na **v6.4.64**: 3 modos de primeira interação, ecossistema companheiro com consentimento, Claude Code + Codex Desktop (Windows e Mac), plugin do Claude Code com 15 comandos, 6 skills e 6 agentes, MCP com 9 ferramentas nos dois apps, 52 templates cinema, 24 estilos, 868 prompts/cenas e dashboard interativo — 1686 testes passando.
A pilha completa — probe, transcribe, analyze, plan, captions,
storyboard do Studio, camadas kinetic/motion, composição de B-roll,
workflow de clone de voz, geração de cenas 3D, preview, render,
verify — funciona e é testada (nota: o CI do GitHub roda os workflows endurecidos
(actions pinadas, permissões mínimas) no Windows/macOS/Ubuntu.
Além dos testes unitários, o CI roda um
smoke test básico de CLI no Windows/macOS/Ubuntu e um smoke test básico
de render FFmpeg sintetizado — plan, captions, render, probe — no
Windows, macOS e Ubuntu. Os instaladores de um comando são só
checados quanto a sintaxe/parse no CI, nunca executados em máquina
limpa lá. Caminhos de render mais amplos, como crop de reframe com
tracking e mix de música/SFX com ducking, foram verificados em smoke
tests manuais de render registrados em 2026-12-16, não no CI; camadas
ASS empilhadas, PiP de B-roll e render de capa são cobertos por testes
unitários da construção dos comandos, não por render ponta a ponta
automatizado no CI). Fidelidade de
voz depende do modelo/amostra e 3D fotorreal de ativos/HDRI/GPU; o
ReelForge entrega workflow, loop de QA e pipeline de render — evidência de QA, não passe garantido; o
consentimento é exigido e validado pela CLI (o `voice plan`
recusa sem `--consent <manifesto.json>` válido para a amostra e o
escopo; o manifesto é um registro de quem consente, não prova
criptográfica).
Veja a [comparação honesta](docs/COMPARISON.md) com HyperFrames,
OpenMotion, video-shotcraft e amigos: não alegamos tê-los superado no
geral — alegamos o nicho Claude Code + Codex Desktop (Windows e Mac)
+ talking-head + português primeiro.
A qualidade da edição é controlável; views e viralização não são, e este
projeto nunca vai prometê-las.

## Contribuindo

Issues e pull requests são bem-vindos — veja
[CONTRIBUTING.md](CONTRIBUTING.md). Boas primeiras contribuições:
estilos de legenda, presets, casos de borda Windows/macOS (caminhos
com espaços e acentos) e adaptadores de transcrição.

## Licença

MIT © 2026 Roger Pimentel. Projeto open-source independente, sem
afiliação ou endosso da Anthropic ou da OpenAI. Claude e Claude Code são
marcas da Anthropic; Codex é marca da OpenAI.
