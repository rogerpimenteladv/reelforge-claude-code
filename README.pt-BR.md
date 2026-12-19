<p align="center"><img src="assets/hero.webp" alt="ReelForge para Claude Code" width="100%"></p>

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
[Brainstorm](docs/BRAINSTORM.md) · [Fluxo completo](docs/FLOW.md) · [Ecossistema](docs/ECOSYSTEM.md) · [Cinema](docs/CINEMA.md)

<p align="center"><img src="https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/assets/pipeline.svg" alt="Pipeline do ReelForge" width="100%"></p>

## Instalação

```text
pip install reelforge-claude-code
reelforge doctor
```

Ressalvas do `pip install` puro: o script `reelforge` cai na pasta de
scripts do seu Python, que pode não estar no PATH (aí `reelforge` dá
"não encontrado" mesmo com a instalação ok — reabra o app/terminal
depois de corrigir o PATH, ou use o instalador de um comando abaixo,
que persiste o PATH). Num Python externally-managed (PEP 668, ex.:
Python do Homebrew/Debian) o pip recusa com
`externally-managed-environment`: use `pipx install
reelforge-claude-code` (depois `pipx ensurepath`), um virtualenv, ou o
instalador de um comando, em vez de `--break-system-packages`.

Ou um comando no Windows (verifica/instala Git, Python 3.11+ e FFmpeg via winget se faltarem):

```powershell
irm https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/install.ps1 | iex
```

Ou um comando no Mac (verifica/instala Git, Python 3.11+ e FFmpeg via brew se faltarem):

```bash
curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/install.sh | bash
```

**Máquina limpa primeiro** (sem Git/Python 3.11+/FFmpeg ainda): rode o
instalador de um comando acima antes do plugin — ele verifica/instala
Git, Python 3.11+ e FFmpeg, instala o ReelForge via pip (tentando o
extra `[transcribe]` e caindo para o pacote core com aviso se ele não
instalar, ex.: Python mais novo que 3.12; a transcrição fica
indisponível até o extra instalar no Python 3.11–3.12), persiste o
PATH e roda o doctor. Reabra o app depois para herdar o novo PATH.

Dentro do Claude Code Desktop (Windows ou Mac): `/plugin marketplace add
rogerpimenteladv/reelforge-claude-code` e depois `/plugin install
reelforge-claude-code@reelforge` (15 comandos, 6 skills, 6 agentes e
hook de QA; comandos do plugin são namespaced e `/doctor` puro é o
built-in do Claude Code). No Codex Desktop (Windows ou Mac), duas
rotas: clone o repositório e abra — `AGENTS.md` carrega os 3 modos e
as regras e `.codex/config.toml` registra o MCP; ou, no seu próprio
projeto, registre o servidor MCP globalmente com
`codex mcp add reelforge -- /caminho/absoluto/reelforge mcp` (caminho absoluto: apps GUI podem não herdar o PATH do shell) e copie **os dois**,
`AGENTS.md` **e** `CLAUDE.md`, do clone para o projeto (o `AGENTS.md`
aponta para o `CLAUDE.md` com as regras completas de edição) (comandos/skills/agentes/hook são do plugin do
Claude Code, não do Codex; no Codex escolha o modo no chat). Já tem
Python/FFmpeg? `pip install reelforge-claude-code` instala o motor e
o MCP (9 ferramentas); para transcrição local,
`pip install "reelforge-claude-code[transcribe]"`. Precisa de Python
3.11+ e FFmpeg/FFprobe no PATH (Windows: winget; Mac: brew). Depois reabra o app e rode `/reelforge-claude-code:doctor` para confirmar Python/FFmpeg/PATH (no Codex, peça `reelforge doctor` no chat).

## Motor cinema — 52 templates, 28 demos ao vivo

Cenas de filme de produto por código: morph-blob hero,
prompt-to-product, dot-matrix reveal, dashboard flythrough, neon
finance, editorial collage, color morph, phone calm, orbit cards,
data counters, split compare, logo resolve.

```text
reelforge cinema templates
reelforge cinema render --title "Meu Produto" -o filme.mp4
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
- **Normalização de loudness** para −14 LUFS e barra de progresso
  dourada opcional, queimada pelo FFmpeg.
- **Nativo para Claude Code e Codex Desktop** — no Claude Code, o
  plugin carrega 15 comandos, 6 skills, 6 agentes, hook de QA e MCP
  com 9 ferramentas; no Codex, o `AGENTS.md` (mesmos 3 modos e
  regras) + MCP via `.codex/config.toml` — comandos/skills/agentes/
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
  motor/MCP; no Windows, `install.ps1` verifica ou instala Git, Python 3.11+ e FFmpeg via winget, instala o ReelForge via pip (`[transcribe]` com fallback), persiste o PATH e roda o doctor; no Mac, `./install.sh` verifica ou instala Git, Python 3.11+ e FFmpeg via brew, instala o ReelForge via pip (`[transcribe]` com fallback para o core, com aviso, igual ao Windows), persiste o PATH no `~/.zprofile` e roda o doctor.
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
  âncoras de callout ao lado do rosto, só caixas e sem reconhecimento
  de identidade (`reelforge tracking`).
- **Detecção de retakes** — frases repetidas mantêm a última tomada
  limpa, aplicadas direto no EDL (`reelforge retakes`).
- **Mix de música/SFX** — ducking sidechain sob a voz, cues de SFX da
  folha do Studio, whoosh/pop/hit/tick/riser/chime sintetizados
  embutidos (`reelforge mix`).
- **Prompt OS + biblioteca de cenas** — 100 briefs curados em 17
  categorias mais **768 prompts de cena gerados originais** (12
  categorias x 8 arquétipos x 8 técnicas) com previews canvas
  executáveis: **868 prompts/cenas contados** (`reelforge prompts`,
  `reelforge scenes`).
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
  prompts/cenas/estilos/benchmark.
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
  trabalho pesado. Os subcomandos que renderizam com FFmpeg (render/batch/broll/mix/tracking/cinema/extract-audio) exibem o comando exato com `--dry-run`; preview/approval extraem frames direto.

## Começo rápido (Windows)

```powershell
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
powershell -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
```

O `Setup-ReelForge.ps1 -Install` instala a CLI no `.venv` deste
clone, então ela fica em `.venv\Scripts\reelforge.exe` e **não** está
no seu PATH: os comandos do plugin e o servidor MCP chamam `reelforge`
puro. Adicione a pasta `.venv\Scripts` deste clone ao seu PATH de
usuário, ou rode também o `install.ps1` de um comando acima (pip
`--user` + PATH persistente). Depois reabra o **Claude Code Desktop**
para herdar o PATH atualizado, abra esta pasta, coloque um vídeo em
`input\` e peça (forma namespaced do plugin; dentro do clone a forma
curta `/edit-video` também aparece):

> /reelforge-claude-code:edit-video reels — legendas douradas cinematográficas, sem cobrir meu
> rosto, me mostre o plano de cortes antes de renderizar.

Prefere o terminal? O mesmo pipeline na mão:

```powershell
.venv\Scripts\reelforge.exe doctor
.venv\Scripts\reelforge.exe probe input\source.mp4
.venv\Scripts\reelforge.exe extract-audio input\source.mp4 work\audio.wav
# transcreva work\audio.wav com tempos por palavra -> work\transcript.json
.venv\Scripts\reelforge.exe plan work\transcript.json --source input\source.mp4 -o work\edl.json
.venv\Scripts\reelforge.exe captions work\transcript.json --edl work\edl.json -o work\captions.ass
.venv\Scripts\reelforge.exe render input\source.mp4 output\final.mp4 --preset reels --edl work\edl.json --captions work\captions.ass --progress-bar
```

Sem material à mão? `scripts/windows/Render-Example.ps1` (Windows) ou
`scripts/macos/render-example.sh` (Mac) sintetiza um clipe de teste e
roda o pipeline completo na transcrição de exemplo embutida.

## Começo rápido (Mac)

```bash
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
./install.sh   # brew instala Git/Python 3.11+/FFmpeg se faltarem, depois pip install + reelforge doctor
```

Esse comando já instala o pacote e roda o doctor — não precisa de
`pip install` nem `reelforge doctor` separados depois dele.

Reabra o **Claude Code Desktop** ou o **Codex Desktop**, abra esta
pasta, coloque um vídeo em `input/` e peça a edição como acima
(`/reelforge-claude-code:edit-video` no Claude Code; no Codex, descreva o modo no chat).
O pipeline na mão é idêntico ao do Windows, com o comando `reelforge`
puro e caminhos com barra normal. (`.venv/bin/reelforge` só vale se
você mesmo criou um `.venv` — o fluxo do Mac não cria um.)

## Fluxo completo (passo a passo)
Instalador de máquina limpa primeiro se faltarem Git/Python/FFmpeg,
depois instalar dentro do app (Claude Code Desktop ou Codex Desktop,
Windows ou Mac) -> primeira interação oferece os 13 repositórios companheiros
(você escolhe, licenças conferidas) -> escolha 1 de 3 modos:
1) Referência + narração + clonagem de voz; 2) Editar com referência;
3) Editar do zero (24 estilos, 52 templates cinema, 768 cenas).
Envie só o que o modo pede; o agente analisa, constrói para superar
as referências (matriz de superioridade medida no loop de QA, nunca
garantida), renderiza e roda o loop de QA até passar (subagentes no
Claude Code; no Codex, o mesmo fluxo via `AGENTS.md` + MCP) ->
vídeo final + pacote de legenda.
Sequência completa: [docs/FLOW.md](docs/FLOW.md).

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
tests/                Testes unitários (python -m unittest discover -s tests)
```

## Status honesto

O ReelForge está na **v6.4.25**: 3 modos de primeira interação, ecossistema companheiro com consentimento, Claude Code + Codex Desktop (Windows e Mac), plugin do Claude Code com 15 comandos, 6 skills e 6 agentes, MCP com 9 ferramentas nos dois apps, 52 templates cinema, 24 estilos, 868 prompts/cenas e dashboard interativo — 439 testes passando.
A pilha completa — probe, transcribe, analyze, plan, captions,
storyboard do Studio, camadas kinetic/motion, composição de B-roll,
workflow de clone de voz, geração de cenas 3D, preview, render,
verify — funciona e é testada (além dos testes unitários, o CI roda um
smoke test básico de CLI no Windows/macOS/Ubuntu e um smoke test básico
de render FFmpeg sintetizado — plan, captions, render, probe — só no
Ubuntu. Caminhos de render mais amplos, como crop de reframe com
tracking e mix de música/SFX com ducking, foram verificados em smoke
tests manuais de render registrados em 2026-12-16, não no CI; camadas
ASS empilhadas, PiP de B-roll e render de capa são cobertos por testes
unitários da construção dos comandos, não por render ponta a ponta
automatizado no CI). Fidelidade de
voz depende do modelo/amostra e 3D fotorreal de ativos/HDRI/GPU; o
ReelForge entrega workflow, loop de QA e pipeline de render — evidência de QA, não passe garantido; o
consentimento é procedimental (o plano de voz marca
`requires_consent_manifest`, mas a CLI não verifica se o manifesto
existe).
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
afiliação ou endosso da Anthropic. Claude e Claude Code são marcas da
Anthropic.
