"""Studio-era prompt bank extension (voice, motion, B-roll, 3D, AI, distribution).

Kept separate so prompts.py stays readable; imported and appended there.
Single source of truth: dashboard and PROMPT-BANK.md are generated from
the combined list.
"""

from __future__ import annotations

EXTRA_PROMPTS: list[dict[str, str]] = [
    {
        "id": "voz-consentimento",
        "category": "Voz clonada",
        "title": "Consentimento antes do clone",
        "goal": "Manifesto de consentimento antes de gerar (sem assinatura verificada pela CLI)",
        "prompt": "Crie o manifesto de consentimento com reelforge voice consent para minha própria voz, finalidade conteúdo educativo, e só prossiga depois que eu confirmar. Nunca clone voz de terceiros sem autorização documentada."
    },
    {
        "id": "voz-qa-amostra",
        "category": "Voz clonada",
        "title": "QA da amostra de voz",
        "goal": "Clipping, silêncio e duração",
        "prompt": "Rode reelforge voice qa na minha amostra WAV e me diga, item a item, se ela está pronta para clone ou o que regravar."
    },
    {
        "id": "voz-xtts-local",
        "category": "Voz clonada",
        "title": "Clone local com XTTS",
        "goal": "Sem upload da voz p/ provedor de voz (mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI))",
        "prompt": "Monte o plano reelforge voice plan --provider xtts --sample input/voz.wav --consent work/consent.json --script work/roteiro.txt com minha amostra e este roteiro, mostre os comandos exatos e peça meu ok antes de instalar qualquer pacote. O XTTS roda local, mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI) — não trate o fluxo como 100% privado."
    },
    {
        "id": "voz-f5-ptbr",
        "category": "Voz clonada",
        "title": "Clone PT-BR com F5-TTS",
        "goal": "Qualidade em português",
        "prompt": "Monte o plano F5-TTS para este roteiro em pt-BR, segmente em trechos naturais e me mostre tempo estimado por trecho antes de sintetizar."
    },
    {
        "id": "voz-elevenlabs",
        "category": "Voz clonada",
        "title": "Clone em nuvem ElevenLabs",
        "goal": "Payload sem expor chave",
        "prompt": "Gere o payload ElevenLabs com reelforge voice plan --provider elevenlabs --sample input/voz.wav --consent work/consent.json --script work/roteiro.txt. A chave fica só na variável de ambiente; nunca cole a chave no chat nem no repositório."
    },
    {
        "id": "voz-dublagem",
        "category": "Voz clonada",
        "title": "Dublagem com minha voz",
        "goal": "Outro idioma, mesma identidade",
        "prompt": "Monte o plano de dublagem para inglês preservando números e termos jurídicos, com revisão humana da tradução e rótulo de voz sintética."
    },
    {
        "id": "voz-correcao-trecho",
        "category": "Voz clonada",
        "title": "Corrigir um trecho regravando só ele",
        "goal": "Sem refazer o vídeo todo",
        "prompt": "Identifique a frase errada no transcript, gere só esse trecho com meu clone autorizado, encaixe no EDL e confira a emenda no preview."
    },
    {
        "id": "voz-rotulo-ia",
        "category": "Voz clonada",
        "title": "Rótulo de IA e transparência",
        "goal": "Conformidade com a plataforma",
        "prompt": "Prepare o texto de divulgação de voz sintética e me lembre de ativar o rótulo de IA da plataforma antes de postar."
    },
    {
        "id": "motion-lower-third",
        "category": "Motion graphics",
        "title": "Lower third cinematográfico",
        "goal": "Nome e área animados",
        "prompt": "Gere um lower third com reelforge motion lower-third com meu nome e área, dentro da zona segura, fora das faixas cobertas, e me mostre um frame antes do render."
    },
    {
        "id": "motion-contador-dinheiro",
        "category": "Motion graphics",
        "title": "Contador de dinheiro",
        "goal": "Número que sobe com easing",
        "prompt": "Crie um counter card do valor falado no vídeo com reelforge motion counter, sincronizado com a palavra do número no transcript."
    },
    {
        "id": "motion-grafico-barras",
        "category": "Motion graphics",
        "title": "Gráfico de barras animado",
        "goal": "Comparação visual de dados",
        "prompt": "Monte um bar chart com os três números da minha fala usando reelforge motion chart, destaque o maior em dourado e confira cada valor contra o transcript."
    },
    {
        "id": "motion-callout",
        "category": "Motion graphics",
        "title": "Callout apontando detalhe",
        "goal": "Anel pulsante no ponto certo",
        "prompt": "Gere um callout com reelforge motion callout apontando para o documento na tela, sem cobrir meu rosto, e valide no preview."
    },
    {
        "id": "motion-progresso-pontos",
        "category": "Motion graphics",
        "title": "Progresso em pontos",
        "goal": "Retenção sem barra comum",
        "prompt": "Adicione os pontos de progresso com reelforge motion progress combinando com a duração editada do EDL."
    },
    {
        "id": "motion-pacote-completo",
        "category": "Motion graphics",
        "title": "Pacote motion completo",
        "goal": "Lower third + contador + callout",
        "prompt": "Planeje o pacote motion do vídeo inteiro a partir do studio plan: um elemento por virada, nunca dois competindo na mesma frase."
    },
    {
        "id": "motion-identidade-marca",
        "category": "Motion graphics",
        "title": "Identidade preto e dourado",
        "goal": "Consistência visual total",
        "prompt": "Aplique a identidade preto e dourado em título, legenda, lower third e contador, e me mostre os frames lado a lado para aprovar."
    },
    {
        "id": "motion-sem-exagero",
        "category": "Motion graphics",
        "title": "Motion com restraint",
        "goal": "Impacto sem poluição",
        "prompt": "Revise o plano e remova qualquer motion que não mude a compreensão da frase. Menos elementos, cada um no momento exato."
    },
    {
        "id": "broll-catalogo",
        "category": "B-roll",
        "title": "Catalogar minha biblioteca",
        "goal": "Tags e licenças organizadas",
        "prompt": "Rode reelforge broll scan na minha pasta de B-roll e liste arquivos sem licença registrada antes de usar qualquer um."
    },
    {
        "id": "broll-plano-semantico",
        "category": "B-roll",
        "title": "Plano de B-roll por frase",
        "goal": "Match por palavras-chave/tokens do catálogo (não é busca semântica)",
        "prompt": "Gere o plano com reelforge broll plan --catalog work/catalog.json --transcript work/transcript.json --edl work/edl.json a partir do transcript (match por palavras-chave da frase com os tokens do catálogo, não busca semântica/embeddings), mostre os slots sem asset e as queries de busca sugeridas."
    },
    {
        "id": "broll-pip",
        "category": "B-roll",
        "title": "B-roll em PiP dourado",
        "goal": "Rosto continua âncora",
        "prompt": "Composite o B-roll em PiP com borda dourada usando reelforge broll render --mode pip e confira que não cobre meu rosto nem a legenda."
    },
    {
        "id": "broll-fullscreen",
        "category": "B-roll",
        "title": "B-roll tela cheia",
        "goal": "Respiro visual total",
        "prompt": "Use fullscreen só nas frases de exemplo concreto, voltando para mim na virada. Mostre os timestamps antes de renderizar."
    },
    {
        "id": "broll-split",
        "category": "B-roll",
        "title": "Split screen falante + prova",
        "goal": "Prova visual simultânea",
        "prompt": "Monte split com documento/prova em cima e eu embaixo nas frases de evidência, legenda sempre legível."
    },
    {
        "id": "broll-licencas",
        "category": "B-roll",
        "title": "Manifesto de licenças",
        "goal": "Nada sem direito de uso",
        "prompt": "Entregue o manifesto de licenças de todos os B-rolls usados e bloqueie o render se algum estiver como unknown."
    },
    {
        "id": "broll-busca-stock",
        "category": "B-roll",
        "title": "Queries para banco de mídia",
        "goal": "Buscar o que falta",
        "prompt": "Para cada slot sem asset, gere 3 queries de busca em inglês para bancos de mídia e o nome de arquivo ideal para salvar no catálogo."
    },
    {
        "id": "broll-ia-generativo",
        "category": "B-roll",
        "title": "B-roll gerado por IA",
        "goal": "Prompt + continuidade",
        "prompt": "Para os slots sem asset, escreva prompts de vídeo generativo com continuidade visual, duração exata do slot e instrução de rótulo de IA."
    },
    {
        "id": "kinetic-impact",
        "category": "Kinetic typography",
        "title": "Kinetic impact nas palavras-chave",
        "goal": "Pop de escala sincronizado",
        "prompt": "Gere kinetic typography estilo impact com reelforge kinetic, só palavras de ênfase em dourado e tamanho maior."
    },
    {
        "id": "kinetic-cascade",
        "category": "Kinetic typography",
        "title": "Cascade de pergunta",
        "goal": "Palavras caem no lugar",
        "prompt": "Use estilo cascade na frase-pergunta do meio do vídeo e silêncio de respiro logo depois."
    },
    {
        "id": "kinetic-orbit",
        "category": "Kinetic typography",
        "title": "Orbit para abertura",
        "goal": "Energia nos 3 primeiros segundos",
        "prompt": "Use estilo orbit só no hook e volte para legenda normal depois, para não cansar."
    },
    {
        "id": "kinetic-minimal",
        "category": "Kinetic typography",
        "title": "Kinetic minimalista",
        "goal": "Sério, sem gritaria visual",
        "prompt": "Use estilo minimal com fades suaves para tema sensível, mantendo a palavra falada destacada."
    },
    {
        "id": "kinetic-numeros",
        "category": "Kinetic typography",
        "title": "Números gigantes",
        "goal": "O número é o hook",
        "prompt": "Destaque cada número falado em kinetic gigante sincronizado, conferindo valor e unidade contra o transcript."
    },
    {
        "id": "kinetic-vs-legenda",
        "category": "Kinetic typography",
        "title": "Kinetic ou legenda?",
        "goal": "Escolha por frase",
        "prompt": "A partir do studio plan, decida frase a frase onde kinetic substitui a legenda e onde os dois competiriam; me mostre a tabela."
    },
    {
        "id": "tresd-three-hero",
        "category": "3D e CGI",
        "title": "Hero 3D no navegador",
        "goal": "Three.js via CDN — sem instalar nada, mas precisa de internet na primeira abertura",
        "prompt": "Gere a cena com reelforge 3d three com meu título, partículas douradas e órbita cinematográfica; me diga como gravar/renderizar em 1080x1920."
    },
    {
        "id": "tresd-blender-produto",
        "category": "3D e CGI",
        "title": "Produto fotorreal no Blender",
        "goal": "Cycles + HDRI + PBR",
        "prompt": "Gere o script Blender com reelforge 3d blender apontando para meu modelo GLB e HDRI, e liste o que falta para fotorrealismo de verdade."
    },
    {
        "id": "tresd-shotlist",
        "category": "3D e CGI",
        "title": "Shot list cinematográfica",
        "goal": "Planos, lentes e movimentos",
        "prompt": "Monte a shot list 3D de 6 segundos com lente, movimento e propósito de cada plano antes de renderizar qualquer frame."
    },
    {
        "id": "tresd-logo-reveal",
        "category": "3D e CGI",
        "title": "Reveal de logo 3D",
        "goal": "Abertura de marca",
        "prompt": "Crie o reveal da minha marca em 3D dourado sobre preto, 2 segundos, terminando no frame exato do início do Reel."
    },
    {
        "id": "tresd-transicao-portal",
        "category": "3D e CGI",
        "title": "Transição portal 3D",
        "goal": "Entre cenas sem corte seco",
        "prompt": "Planeje uma transição portal 3D entre a cena do problema e a da solução, com SFX sincronizado."
    },
    {
        "id": "tresd-personagem",
        "category": "3D e CGI",
        "title": "Personagem/objeto 3D",
        "goal": "Ativo real, sem promessa mágica",
        "prompt": "Me diga exatamente quais ativos (modelo, texturas, rig) são necessários para o personagem 3D que quero e gere o script Blender preparado para recebê-los."
    },
    {
        "id": "tresd-render-fila",
        "category": "3D e CGI",
        "title": "Fila de render 3D",
        "goal": "GPU, samples e tempo",
        "prompt": "Estime frames, samples e tempo de render Cycles para 6s em 1080x1920 e proponha o equilíbrio qualidade/tempo."
    },
    {
        "id": "tresd-composite",
        "category": "3D e CGI",
        "title": "Compositar 3D no Reel",
        "goal": "Grão, cor e sombra casados",
        "prompt": "Composite o insert 3D no vídeo editado casando cor, grão e vinheta com FFmpeg, e confira o frame de emenda."
    },
    {
        "id": "studio-plano-completo",
        "category": "Studio e storyboard",
        "title": "Studio plan completo",
        "goal": "Storyboard + cues + QA",
        "prompt": "Rode reelforge studio no transcript e me entregue o storyboard cena a cena com job, visual, SFX e música antes de qualquer render."
    },
    {
        "id": "studio-hook-primeiro",
        "category": "Studio e storyboard",
        "title": "Hook como cena 1",
        "goal": "Frame 1 vende o vídeo",
        "prompt": "Garanta que a cena 1 seja hook com kinetic impact e título legível sem som; se não for, proponha reordenar frases."
    },
    {
        "id": "studio-ritmo",
        "category": "Studio e storyboard",
        "title": "Auditoria de ritmo",
        "goal": "Uma virada a cada poucos segundos",
        "prompt": "Analise o studio plan e aponte trechos longos sem virada visual ou de argumento, com sugestão de corte ou B-roll."
    },
    {
        "id": "studio-musica-sfx",
        "category": "Studio e storyboard",
        "title": "Mapa de música e SFX",
        "goal": "Ducking e hits nos lugares certos",
        "prompt": "Monte o mapa de música/SFX a partir dos jobs das cenas: ducking sob a voz, hit só em virada, silêncio antes da pergunta."
    },
    {
        "id": "studio-versao-15s",
        "category": "Studio e storyboard",
        "title": "Versão de 15 segundos",
        "goal": "Corte cirúrgico do mesmo material",
        "prompt": "A partir do studio plan, selecione as cenas indispensáveis para uma versão de 15s sem perder a tese."
    },
    {
        "id": "studio-versao-youtube",
        "category": "Studio e storyboard",
        "title": "Versão YouTube 16:9",
        "goal": "Mesmo plano, outra tela",
        "prompt": "Adapte o studio plan para youtube 16:9: B-roll fullscreen mais longo, chart maior, capítulos por cena."
    },
    {
        "id": "studio-serie",
        "category": "Studio e storyboard",
        "title": "Série a partir de um vídeo",
        "goal": "Um tema, cinco peças",
        "prompt": "Divida o storyboard em 5 Reels autônomos, cada um com hook próprio, sem repetir frase entre eles."
    },
    {
        "id": "studio-qa-checklist",
        "category": "Studio e storyboard",
        "title": "QA checklist do studio",
        "goal": "Nada sai sem conferir",
        "prompt": "Rode o QA do plano (reelforge qa --edl work/edl.json --analysis work/analysis.json --studio work/studio.json --captions work/captions.ass, se o ASS já tiver sido gerado): ele confere o plano, não o MP4. Para o vídeo final, some probe + preview com zonas seguras e reporte aprovado/reprovado item a item com evidência."
    },
    {
        "id": "ia-prompt-video",
        "category": "IA generativa",
        "title": "Prompt de vídeo generativo",
        "goal": "Cena, câmera, luz, duração",
        "prompt": "Escreva o prompt de vídeo para esta cena com sujeito, ação, câmera, lente, luz, duração e prompt negativo, pronto para colar no gerador."
    },
    {
        "id": "ia-prompt-imagem-capa",
        "category": "IA generativa",
        "title": "Capa cinematográfica",
        "goal": "Hook visual da capa",
        "prompt": "Escreva o prompt da capa: cena de ação no momento da dor, tipografia épica, espaço para título, sem deformar rostos."
    },
    {
        "id": "ia-continuidade",
        "category": "IA generativa",
        "title": "Continuidade entre gerações",
        "goal": "Mesmo personagem, mesma luz",
        "prompt": "Monte a folha de continuidade (personagem, roupa, luz, paleta) para gerar todas as cenas sem quebrar identidade."
    },
    {
        "id": "ia-negative-prompt",
        "category": "IA generativa",
        "title": "Prompt negativo completo",
        "goal": "Evitar os erros clássicos",
        "prompt": "Gere o prompt negativo para vídeo de advogado falando: mãos deformadas, texto ilegível, logo inventado, rosto derretendo."
    },
    {
        "id": "ia-upscale-interpolacao",
        "category": "IA generativa",
        "title": "Upscale e interpolação",
        "goal": "Qualidade final de entrega",
        "prompt": "Planeje upscale/interpolação do material gerado para 1080x1920 30fps sem artefato, com comando FFmpeg exato."
    },
    {
        "id": "ia-avatar-apresentador",
        "category": "IA generativa",
        "title": "Avatar apresentador",
        "goal": "Clone visual com consentimento",
        "prompt": "Monte o fluxo de avatar com minha imagem autorizada, voz clonada consentida e rótulo de IA, sem prometer indistinguibilidade."
    },
    {
        "id": "ia-traducao-dublagem-total",
        "category": "IA generativa",
        "title": "Localização completa",
        "goal": "Voz, legenda e capa traduzidos",
        "prompt": "Localize o Reel para inglês: dublagem com meu clone, legenda remapeada, capa traduzida e QA de termos."
    },
    {
        "id": "ia-roteiro-cena",
        "category": "IA generativa",
        "title": "Roteiro cena a cena",
        "goal": "Do tema ao storyboard",
        "prompt": "Transforme este tema em roteiro cena a cena com hook, viradas, prova, CTA e job visual de cada frase para o studio plan."
    },
    {
        "id": "ia-thumbnail-teste",
        "category": "IA generativa",
        "title": "Teste A/B de capas",
        "goal": "Duas hipóteses, um vencedor",
        "prompt": "Gere duas capas com hipóteses diferentes de hook visual e o critério de leitura em 24-72h para escolher."
    },
    {
        "id": "ia-direitos-ativos",
        "category": "IA generativa",
        "title": "Direitos dos ativos de IA",
        "goal": "Licença e registro",
        "prompt": "Liste cada ativo gerado, ferramenta, licença de uso comercial e onde registrar antes de publicar."
    },
    {
        "id": "dist-legenda-post",
        "category": "Distribuição e QA",
        "title": "Legenda do post completa",
        "goal": "Texto que complementa o vídeo",
        "prompt": "Escreva a legenda do post com palavra-chave na primeira linha, conhecimento complementar, CTA de envio para pessoa nomeada e exatamente 5 hashtags."
    },
    {
        "id": "dist-comentario-fixado",
        "category": "Distribuição e QA",
        "title": "Comentário fixado binário",
        "goal": "Resposta em duas palavras",
        "prompt": "Crie o comentário fixado com pergunta binária respondível em duas palavras, sem mecânica de palavra-chave."
    },
    {
        "id": "dist-capa-titulo",
        "category": "Distribuição e QA",
        "title": "Título de capa que para o dedo",
        "goal": "Promessa em 4 palavras",
        "prompt": "Proponha 5 títulos de capa de até 4 palavras com tensão e número/prazo, e recomende um com justificativa."
    },
    {
        "id": "dist-horario-formato",
        "category": "Distribuição e QA",
        "title": "Formato e duração ideais",
        "goal": "Decisão com dados do perfil",
        "prompt": "Recomende duração e formato com base nas métricas recentes que eu colar aqui, sem prometer alcance."
    },
    {
        "id": "dist-leitura-metricas",
        "category": "Distribuição e QA",
        "title": "Leitura de métricas 24-72h",
        "goal": "Skip, sends, saves, follows",
        "prompt": "Leia as métricas que eu colar (skip 3s, sends/saves/follows por alcance) e diga o que mudar no próximo vídeo, sem inventar benchmark."
    },
    {
        "id": "dist-trial-reel",
        "category": "Distribuição e QA",
        "title": "Trial Reel de ângulo novo",
        "goal": "Teste sem repetir",
        "prompt": "Proponha um Trial Reel com ângulo genuinamente diferente do mesmo tema, nunca microvariação."
    },
    {
        "id": "dist-reaproveitar",
        "category": "Distribuição e QA",
        "title": "Reaproveitar sem repetir",
        "goal": "Novo ângulo, mesmo ativo",
        "prompt": "Transforme este Reel em carrossel e em Shorts mudando ângulo e abertura, sem repostar idêntico."
    },
    {
        "id": "dist-acessibilidade",
        "category": "Distribuição e QA",
        "title": "Acessibilidade completa",
        "goal": "Legenda, contraste, descrição",
        "prompt": "Confira contraste da legenda, velocidade de leitura, SRT anexo e descrição acessível do vídeo."
    },
    {
        "id": "dist-arquivo-projeto",
        "category": "Distribuição e QA",
        "title": "Arquivar o projeto",
        "goal": "Reprodutível daqui a um ano",
        "prompt": "Organize input/work/output, EDL, planos e licenças para eu re-renderizar idêntico daqui a um ano."
    },
    {
        "id": "dist-release-github",
        "category": "Distribuição e QA",
        "title": "Release do projeto",
        "goal": "Changelog e tag",
        "prompt": "Prepare a release: changelog, testes verdes, dashboard atualizado e notas honestas do que mudou."
    }
]
