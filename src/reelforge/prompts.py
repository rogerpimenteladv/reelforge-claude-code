"""Prompt bank: copy-paste editing briefs for Claude Code/Codex Desktop.

Each prompt is written to be pasted into Claude Code Desktop or Codex
Desktop (Windows or Mac) with this repository open, so generic briefs
avoid Claude-only slash commands and Windows-only paths; the Windows
category is explicitly Windows-scoped. They all assume the ReelForge
guardrails in CLAUDE.md / AGENTS.md:
show the plan before rendering, never cover the face, verify the output,
never promise views.
"""

from __future__ import annotations

import re

import unicodedata

from .core import _short_repr
from .prompts_extra import EXTRA_PROMPTS


def _fold(text: str) -> str:
    """Casefold + strip accents (NFKD): "transcrição" and
    "transcricao" must find each other in search/list."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed
                   if not unicodedata.combining(c))

PROMPTS: list[dict[str, str]] = [
    # --- Começo rápido -------------------------------------------------
    {"id": "primeira-edicao", "category": "Começo rápido", "title": "Primeira edição completa",
     "goal": "Do vídeo bruto ao MP4 final em um pedido",
     "prompt": "Edite em reels o vídeo em input/source.mp4. Corte as pausas, legendas cinematic-gold, barra de progresso, me mostre o plano de cortes antes de renderizar e nunca cubra meu rosto."},
    {"id": "doctor-windows", "category": "Começo rápido", "title": "Diagnóstico do sistema (Windows e Mac)",
     "goal": "Confirmar Python, FFmpeg e PATH",
     "prompt": "Rode reelforge doctor — se faltar algo, me diga exatamente o comando para instalar no meu sistema (PowerShell/winget no Windows, Terminal/brew no Mac) e lembre de reabrir o app (Claude Code ou Codex Desktop) depois."},
    {"id": "exemplo-sem-camera", "category": "Começo rápido", "title": "Testar sem gravar nada",
     "goal": "Rodar o exemplo sintético ponta a ponta",
     "prompt": "Rode o script de exemplo do meu sistema (scripts/windows/Render-Example.ps1 no Windows, scripts/macos/render-example.sh no Mac), confira a saída com reelforge probe e me explique cada arquivo gerado em work/ e output/."},
    {"id": "analise-antes-corte", "category": "Começo rápido", "title": "Analisar antes de cortar",
     "goal": "Velocidade de fala, pausas e muletas",
     "prompt": "Transcreva input/source.mp4 com tempos por palavra e rode reelforge analyze no transcript. Me mostre palavras por minuto, maiores pausas, muletas verbais e as palavras dos 3 primeiros segundos antes de propor qualquer corte."},
    # --- Cortes --------------------------------------------------------
    {"id": "corte-apertado", "category": "Cortes", "title": "Corte apertado estilo Reels",
     "goal": "Ritmo rápido sem cortar palavra",
     "prompt": "Planeje os cortes com --max-gap 0.30 e --padding 0.05. Me mostre quantos segundos saem e onde ficam os 5 maiores cortes antes de renderizar."},
    {"id": "corte-natural", "category": "Cortes", "title": "Corte natural e respirável",
     "goal": "Preservar pausas dramáticas",
     "prompt": "Planeje com --max-gap 0.70 e --padding 0.15 para manter respiro e pausas de ênfase. Marque no EDL quais pausas longas você manteve de propósito e por quê."},
    {"id": "punch-in", "category": "Cortes", "title": "Punch-in a cada virada",
     "goal": "Zoom alternado para retenção",
     "prompt": "Gere o EDL com --punch-in para alternar zoom leve a cada segmento e renderize em reels. Extraia frames de preview e confirme que o zoom não corta minha cabeça nem o queixo."},
    {"id": "remover-muletas", "category": "Cortes", "title": "Caçar muletas verbais",
     "goal": "Listar 'né', 'tipo', 'ah' com timestamps",
     "prompt": "Use reelforge analyze para listar muletas verbais com os tempos. Não corte automaticamente: me mostre a lista e pergunte quais remover, porque algumas fazem parte do meu jeito de falar."},
    # --- Legendas ------------------------------------------------------
    {"id": "legenda-dourada", "category": "Legendas", "title": "Legenda dourada cinematográfica",
     "goal": "Estilo assinatura preto e dourado",
     "prompt": "Gere legendas cinematic-gold remapeadas pelo EDL, palavra falada em dourado, acima da zona segura inferior. Me mostre os 3 primeiros cards antes do render."},
    {"id": "legenda-neon", "category": "Legendas", "title": "Legenda neon para tech/IA",
     "goal": "Visual futurista ciano",
     "prompt": "Gere legendas no estilo neon-cyan, preset reels, e um preview de frame para eu aprovar o contraste sobre o meu fundo antes de renderizar."},
    {"id": "legenda-minimal", "category": "Legendas", "title": "Legenda minimalista",
     "goal": "Discrição para conteúdo sério",
     "prompt": "Gere legendas minimal-mono sem destaque palavra a palavra (--no-highlight) e compare um frame com a cinematic-gold para eu escolher."},
    {"id": "srt-youtube", "category": "Legendas", "title": "SRT para YouTube",
     "goal": "Legenda enviável junto do vídeo",
     "prompt": "Além do render youtube 16:9, gere o SRT remapeado pelo EDL com reelforge captions work/transcript.json --edl work/edl.json --format srt -o work/captions.srt, pronto para subir no YouTube."},
    # --- Hook e retenção ----------------------------------------------
    {"id": "hook-3-segundos", "category": "Hook e retenção", "title": "Auditoria dos 3 primeiros segundos",
     "goal": "O hook segura o dedo?",
     "prompt": "Leia as palavras dos 3 primeiros segundos no analyze. Se o hook for fraco, proponha começar o vídeo numa frase posterior mais forte, mostre o EDL alternativo e só renderize após meu ok."},
    {"id": "titulo-impacto", "category": "Hook e retenção", "title": "Título de impacto no topo",
     "goal": "Promessa visual sem cobrir o rosto",
     "prompt": "Crie um título ASS com reelforge title: texto curto de impacto, subtítulo com a promessa, 3 segundos, dentro da zona segura, abaixo da faixa superior coberta. Preview antes do render final."},
    {"id": "barra-progresso", "category": "Hook e retenção", "title": "Barra de progresso dourada",
     "goal": "Sinal visual de 'falta pouco'",
     "prompt": "Renderize com --progress-bar e confirme no preview que a barra não briga com a legenda nem com a interface do Instagram."},
    {"id": "loop-final", "category": "Hook e retenção", "title": "Final que emenda no começo",
     "goal": "Loop para reassistir",
     "prompt": "Analise a última frase e a primeira. Se der para emendar em loop sem cortar palavra, proponha o ajuste no EDL e me mostre a duração final."},
    # --- Advogado e autoridade ----------------------------------------
    {"id": "reel-juridico", "category": "Advogado e autoridade", "title": "Reel jurídico de autoridade",
     "goal": "Lei como virada, nunca aula",
     "prompt": "Edite em reels este tema jurídico para empresários. Corte apertado, legenda dourada, título com o risco em dinheiro ou prazo, lower third com meu nome e área. Nada de texto sobre meu rosto."},
    {"id": "alerta-golpe", "category": "Advogado e autoridade", "title": "Alerta de golpe urgente",
     "goal": "Tensão sem sensacionalismo falso",
     "prompt": "Edite como alerta: hook na primeira frase, punch-in nas viradas, legenda bold-yellow, título com o golpe em 4 palavras. Confira cada afirmação factual antes de renderizar e me mostre as fontes."},
    {"id": "explicacao-simples", "category": "Advogado e autoridade", "title": "Explicação simples com metáfora",
     "goal": "Jurídico que qualquer um entende",
     "prompt": "Edite mantendo ritmo natural, legenda clean-white e título com a metáfora central. Se alguma frase tiver jargão sem explicação, aponte o timestamp para eu regravar."},
    {"id": "depoimento-cliente", "category": "Advogado e autoridade", "title": "Depoimento com privacidade",
     "goal": "Prova social sem expor dados",
     "prompt": "Edite o depoimento cortando pausas e qualquer trecho com nome, documento ou dado sensível que eu marcar. Liste os trechos removidos por privacidade antes do render."},
    # --- Vendas e negócios --------------------------------------------
    {"id": "vsl-curta", "category": "Vendas e negócios", "title": "VSL curta vertical",
     "goal": "Oferta em menos de 90 segundos",
     "prompt": "Edite para até 90 segundos: corte apertado, legenda cinematic-gold, título com a oferta, barra de progresso. Me mostre onde cada bloco (dor, mecanismo, oferta, CTA) começa no EDL."},
    {"id": "antes-depois", "category": "Vendas e negócios", "title": "Antes e depois com números",
     "goal": "Contraste visual e numérico",
     "prompt": "Monte o corte destacando os números falados nas legendas e no título. Preview dos frames dos números antes de renderizar."},
    {"id": "faq-vendas", "category": "Vendas e negócios", "title": "FAQ que quebra objeção",
     "goal": "Uma objeção por vídeo",
     "prompt": "Edite a resposta à objeção mantendo a pergunta como título nos 3 primeiros segundos e legenda remapeada. Duração alvo: menos de 60 segundos."},
    # --- Educação e podcast -------------------------------------------
    {"id": "aula-curta", "category": "Educação e podcast", "title": "Aula curta 16:9",
     "goal": "YouTube com capítulos",
     "prompt": "Renderize preset youtube, fit contain, gere SRT e me entregue a lista de capítulos com timestamps a partir das pausas longas do transcript."},
    {"id": "clipe-podcast", "category": "Educação e podcast", "title": "Clipe de podcast vertical",
     "goal": "Trecho forte de conversa longa",
     "prompt": "A partir do transcript do episódio, aponte os 5 trechos com maior densidade de frase citável, gere EDL e legenda de cada um em reels e me deixe escolher antes de renderizar todos."},
    {"id": "batch-semana", "category": "Educação e podcast", "title": "Lote da semana",
     "goal": "Vários vídeos, mesmo padrão",
     "prompt": "Use reelforge batch na pasta input/semana com preset reels e fit blur. Me entregue a tabela final com duração e tamanho de cada saída verificada por probe."},
    # --- Revisão e QA --------------------------------------------------
    {"id": "qa-final", "category": "Revisão e QA", "title": "QA antes de postar",
     "goal": "Checklist técnico completo",
     "prompt": "Confira a entrega em duas partes: (1) QA do plano com reelforge qa --edl work/edl.json --analysis work/analysis.json --captions work/captions.ass (se o ASS já tiver sido gerado; sem ele o QA presume o tamanho da legenda — não confere o MP4); (2) MP4 final com probe, frames de preview com zonas seguras, legenda sincronizada no começo/meio/fim, loudness e rosto descoberto. Liste aprovado/reprovado item a item."},
    {"id": "preview-zonas", "category": "Revisão e QA", "title": "Preview com zonas seguras",
     "goal": "Ver onde a interface cobre",
     "prompt": "Rode reelforge preview nos segundos 1, metade e penúltimo segundo, com overlay de zonas seguras, e me mostre os frames antes do render final."},
    {"id": "dry-run", "category": "Revisão e QA", "title": "Mostrar o comando exato",
     "goal": "Transparência total do render",
     "prompt": "Mostre o comando FFmpeg exato com --dry-run e explique cada filtro em linguagem simples. Não renderize ainda."},
    {"id": "comparar-versoes", "category": "Revisão e QA", "title": "Comparar duas versões",
     "goal": "A/B de corte e legenda",
     "prompt": "Renderize duas versões mudando só uma variável (max-gap ou estilo de legenda), nomeie final-a.mp4 e final-b.mp4 e compare duração, tamanho e frames lado a lado."},
    # --- Windows, Mac e apps desktop -------------------------------------
    {"id": "instalar-windows", "category": "Windows, Mac e apps desktop", "title": "Instalar do zero (Windows e Mac)",
     "goal": "Setup guiado com winget ou brew",
     "prompt": "Me guie pela instalação no meu sistema. Primeiro, só verificações manuais, sem instalar nada: rode git --version, py --version (Windows) ou python3 --version (Mac), ffmpeg -version e, se o ReelForge já estiver instalado, reelforge doctor; me diga o que falta e o que cada comando mostrou. Não rode install.ps1 nem install.sh nessa etapa de check — o instalador instala de verdade, ele não é um modo de verificação. Só depois do meu ok explícito, rode o instalador do meu sistema (install.ps1 no Windows, install.sh no Mac). No fim, doctor verde e lembrete de reabrir o app (Claude Code ou Codex Desktop)."},
    {"id": "pasta-com-espacos", "category": "Windows, Mac e apps desktop", "title": "Pasta com espaços e acentos",
     "goal": "Caminhos reais no Windows e no Mac",
     "prompt": "Meu vídeo está numa pasta com espaços e acentos. Monte todos os comandos do meu terminal (PowerShell no Windows, Terminal no Mac) com aspas corretas e confirme com probe antes de editar."},
    {"id": "transcrever-local", "category": "Windows, Mac e apps desktop", "title": "Transcrição local privada",
     "goal": "Whisper na própria máquina (mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI))",
     "prompt": "Transcreva localmente com reelforge transcribe --model small --language pt. Se o faster-whisper não estiver instalado, me mostre o comando pip exato e peça meu ok antes. A transcrição roda local, mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI) — não trate o fluxo como 100% privado."},
    {"id": "projeto-novo", "category": "Windows, Mac e apps desktop", "title": "Novo projeto organizado",
     "goal": "Estrutura input/work/output",
     "prompt": "Crie um projeto novo com reelforge init, explique onde coloco o vídeo, onde ficam transcript/EDL/legendas e onde sai o final."},
]

PROMPTS.extend(EXTRA_PROMPTS)


def list_prompts(category: str | None = None) -> list[dict[str, str]]:
    # Copies, never the shared dicts: a caller mutating a returned
    # prompt must not rewrite the bank for every later caller.
    if category is not None and not isinstance(category, str):
        raise TypeError(
            f"category must be a string or None, "
            f"got {type(category).__name__}: {_short_repr(category)}")
    if category is None:
        return [dict(p) for p in PROMPTS]
    if len(category) > 200:
        raise ValueError(
            f"prompt category too long: {len(category)} chars "
            "(cap 200)")
    needle = _fold(category.strip())
    if not needle.strip():
        raise ValueError(
            "prompt category has no searchable characters: "
            f"{category[:160]!r}")
    # Whole-word(s) match, not raw substring: "a" used to return
    # 80 prompts across categories while the CLI promises an
    # exact category list. "retencao" still matches the word in
    # "Hook e retenção".
    _pattern = re.compile(r"(?<!\w)" + re.escape(needle) + r"(?!\w)")
    return [dict(p) for p in PROMPTS
            if _pattern.search(_fold(p["category"]))]


# OS-neutral aliases for the two briefs whose legacy ids say "windows"
# although they cover Windows and Mac; legacy ids keep working.
PROMPT_ALIASES = {"doctor-sistema": "doctor-windows",
                  "instalar-do-zero": "instalar-windows"}


def get_prompt(prompt_id: str) -> dict[str, str]:
    if not isinstance(prompt_id, str):
        raise TypeError(
            f"prompt_id must be a string, "
            f"got {type(prompt_id).__name__}: {_short_repr(prompt_id)}")
    prompt_id = PROMPT_ALIASES.get(prompt_id, prompt_id)
    for prompt in PROMPTS:
        if prompt["id"] == prompt_id:
            return dict(prompt)
    raise ValueError(
        f"unknown prompt {str(prompt_id)[:160]!r}; "
        "run `reelforge prompts list`"
    )


def search_prompts(term: str) -> list[dict[str, str]]:
    if not isinstance(term, str):
        raise TypeError(
            f"term must be a string, "
            f"got {type(term).__name__}: {_short_repr(term)}")
    if not term.strip():
        raise ValueError("prompt search term must be non-empty")
    if len(term) > 200:
        raise ValueError(
            f"prompt search term too long: {len(term)} chars (cap 200)")
    needle = _fold(term.strip())
    if not needle.strip():
        raise ValueError(
            f"prompt search term has no searchable characters: "
            f"{term[:160]!r}")
    _aliases = {}
    for _alias, _target in PROMPT_ALIASES.items():
        _aliases.setdefault(_target, []).append(_alias)
    return [
        dict(p)
        for p in PROMPTS
        if needle in _fold("\n".join(
            (p["id"], p["category"], p["title"], p["goal"], p["prompt"],
             *_aliases.get(p["id"], ()))))
    ]
