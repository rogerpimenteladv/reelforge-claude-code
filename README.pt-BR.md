<p align="center"><img src="assets/hero.svg" alt="ReelForge para Claude Code" width="100%"></p>

# ReelForge para Claude Code

**Edite vídeo 100% por código, a partir do Claude Code Desktop no
Windows.** Sem timeline gráfica, sem arrastar clipes: você descreve a
edição, o Claude roda um pipeline determinístico e cada decisão vira um
arquivo que você lê, compara e versiona no Git.

[Read in English](README.md) ·
**[Dashboard interativo](https://rogerpimenteladv.github.io/reelforge-claude-code/)** ·
[Banco de prompts](docs/PROMPT-BANK.md) · [Comparação honesta](docs/COMPARISON.md)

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
- **Legendas com palavra em destaque** — estilos ASS
  (`cinematic-gold`, `clean-white`, `bold-yellow`) e exportação SRT,
  remapeadas para a timeline editada para nunca dessincronizar.
- **Presets de plataforma** — Reels, TikTok e Shorts (1080×1920),
  YouTube (1920×1080), quadrado e retrato, com enquadramento cover,
  contain ou blur.
- **Normalização de loudness** para −14 LUFS e barra de progresso
  dourada opcional, queimada pelo FFmpeg.
- **Nativo para Claude Code** — traz `CLAUDE.md`, a skill
  `video-editing` e os comandos `/edit-video`, `/captions` e `/doctor`.
- **Setup pensado para Windows** — um script PowerShell verifica ou
  instala Python e FFmpeg via winget e cria o ambiente virtual.
- **Zero dependências Python** — só biblioteca padrão; o FFmpeg faz o
  trabalho pesado. Todo render pode ser exibido com `--dry-run`.

## Começo rápido (Windows)

```powershell
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
powershell -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
```

Reabra o **Claude Code Desktop**, abra esta pasta, coloque um vídeo em
`input\` e peça:

> /edit-video reels — legendas douradas cinematográficas, sem cobrir meu
> rosto, me mostre o plano de cortes antes de renderizar.

## Status honesto

O ReelForge está na **v1.0.0 (Studio)**: probe, transcrição local, analyze,
EDL com punch-in, legendas remapeadas, storyboard do studio, kinetic
typography, motion graphics, B-roll com manifesto de licenças, estúdio de
clone de voz com consentimento e QA, cenas 3D Three.js/Blender, preview
com zonas seguras, títulos, batch, banco de 100 prompts em 17 categorias e
dashboard interativo — 35 testes e smoke test real de render no CI.
Fidelidade de voz depende do modelo/amostra e 3D fotorreal de ativos/HDRI/GPU;
o ReelForge garante workflow, consentimento, QA e pipeline de render.
edição é controlável; views e viralização não são, e este projeto nunca
vai prometê-las.

## Licença

MIT © 2026 Roger Pimentel. Projeto open-source independente, sem
afiliação ou endosso da Anthropic. Claude e Claude Code são marcas da
Anthropic.
