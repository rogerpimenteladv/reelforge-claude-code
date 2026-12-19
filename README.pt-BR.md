<p align="center"><img src="assets/hero.webp" alt="ReelForge para Claude Code" width="100%"></p>

# ReelForge para Claude Code

**Edite vídeo 100% por código, a partir do Claude Code Desktop e do Codex Desktop, no Windows ou no Mac.** Sem timeline gráfica, sem arrastar clipes: você descreve a
edição, o Claude roda um pipeline determinístico e cada decisão vira um
arquivo que você lê, compara e versiona no Git.

[Read in English](README.md) ·
**[Dashboard interativo](https://rogerpimenteladv.github.io/reelforge-claude-code/)** ·
[Banco de prompts](docs/PROMPT-BANK.md) · [Comparação honesta](docs/COMPARISON.md)

## Instalação

```text
pip install reelforge-claude-code
reelforge doctor
```

Dentro do Claude Code Desktop (Windows ou Mac): `/plugin marketplace add
rogerpimenteladv/reelforge-claude-code` e depois `/plugin install
reelforge-claude-code@reelforge`. No Codex Desktop (Windows ou Mac):
clone o repositório e abra — `AGENTS.md` carrega os 3 modos e as
regras e `.codex/config.toml` registra o MCP (comandos/skills/
agentes/hook são do plugin do Claude Code, não do Codex). Windows completo: `install.ps1` (winget); Mac:
`./install.sh` (brew). Precisa de Python 3.11+ e FFmpeg no PATH.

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

A lista de decisões de edição é JSON puro. Se o Claude propuser um corte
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
  motor/MCP; no Windows, `install.ps1` verifica ou instala Python 3.11+ e FFmpeg via winget, instala o ReelForge via pip (`[transcribe]` com fallback), persiste o PATH e roda o doctor; no Mac, `./install.sh` verifica ou instala Python 3.11+ e FFmpeg via brew, instala o ReelForge via pip, persiste o PATH no `~/.zprofile` e roda o doctor.
- **Studio/motion/kinetic** — plano de cenas, lower thirds, contadores,
  gráficos, callouts e tipografia cinética palavra a palavra.
- **B-roll, voz e 3D** — slots de B-roll com manifesto de licença,
  clone de voz com consentimento/QA, cenas Three.js e script Blender.
- **Tracking, mix e retakes** — reframe seguindo o rosto, música com
  ducking sidechain + SFX, remoção de retakes.
- **Biblioteca contada** — 100 briefs + 768 cenas jogáveis (868),
  52 templates cinema, 24 estilos, aprovação/exportação (CMX3600/
  FCPXML), capa/SEO e dashboard interativo.
- **Zero dependências Python** — só biblioteca padrão; o FFmpeg faz o
  trabalho pesado. Os subcomandos que renderizam com FFmpeg (render/batch/broll/mix/tracking/cinema/extract-audio) exibem o comando exato com `--dry-run`; preview/approval extraem frames direto.

## Começo rápido (Windows)

```powershell
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
powershell -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
```

Reabra o **Claude Code Desktop**, abra esta pasta, coloque um vídeo em
`input\` e peça:

> /reelforge-claude-code:edit-video reels — legendas douradas cinematográficas, sem cobrir meu
> rosto, me mostre o plano de cortes antes de renderizar.

## Começo rápido (Mac)

```bash
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
./install.sh   # brew instala Python 3.11+/FFmpeg se faltarem, depois pip install + reelforge doctor
```

Esse comando já instala o pacote e roda o doctor — não precisa de
`pip install` nem `reelforge doctor` separados depois dele.

Reabra o **Claude Code Desktop** ou o **Codex Desktop**, abra esta
pasta, coloque um vídeo em `input/` e peça a edição como acima
(`/reelforge-claude-code:edit-video` no Claude Code; no Codex, descreva o modo no chat).

## Fluxo completo (passo a passo)
Instalar dentro do app (Claude Code Desktop ou Codex Desktop, Windows
ou Mac) -> primeira interação oferece os 13 repositórios companheiros
(você escolhe, licenças conferidas) -> escolha 1 de 3 modos:
1) Referência + narração + clonagem de voz; 2) Editar com referência;
3) Editar do zero (24 estilos, 52 templates cinema, 768 cenas).
Envie só o que o modo pede; o agente analisa, supera, renderiza e
roda o loop de QA até passar (subagentes no Claude Code; no Codex, o
mesmo fluxo via `AGENTS.md` + MCP). Sequência completa: docs/FLOW.md.

## Status honesto

O ReelForge está na **v6.4.19**: 3 modos de primeira interação, ecossistema companheiro com consentimento, Claude Code + Codex Desktop (Windows e Mac), plugin do Claude Code com 15 comandos, 6 skills e 6 agentes, MCP com 9 ferramentas nos dois apps, 52 templates cinema, 24 estilos, 868 prompts/cenas e dashboard interativo — 166 testes passando.
Fidelidade de voz depende do modelo/amostra e 3D fotorreal de ativos/HDRI/GPU;
o ReelForge garante workflow, consentimento, QA e pipeline de render.
A qualidade da edição é controlável; views e viralização não são, e este
projeto nunca vai prometê-las.

## Licença

MIT © 2026 Roger Pimentel. Projeto open-source independente, sem
afiliação ou endosso da Anthropic. Claude e Claude Code são marcas da
Anthropic.
