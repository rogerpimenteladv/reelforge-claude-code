# ReelForge prompt bank

100 copy-paste briefs for Claude Code Desktop and Codex Desktop (Windows and Mac).

## Começo rápido

### Primeira edição completa (`primeira-edicao`)

_Do vídeo bruto ao MP4 final em um pedido_

```text
Edite em reels o vídeo em input/source.mp4. Corte as pausas, legendas cinematic-gold, barra de progresso, me mostre o plano de cortes antes de renderizar e nunca cubra meu rosto.
```

### Diagnóstico do sistema (Windows e Mac) (`doctor-windows`)

_Confirmar Python, FFmpeg e PATH_

```text
Rode reelforge doctor — se faltar algo, me diga exatamente o comando para instalar no meu sistema (PowerShell/winget no Windows, Terminal/brew no Mac) e lembre de reabrir o app (Claude Code ou Codex Desktop) depois.
```

### Testar sem gravar nada (`exemplo-sem-camera`)

_Rodar o exemplo sintético ponta a ponta_

```text
Rode o script de exemplo do meu sistema (scripts/windows/Render-Example.ps1 no Windows, scripts/macos/render-example.sh no Mac), confira a saída com reelforge probe e me explique cada arquivo gerado em work/ e output/.
```

### Analisar antes de cortar (`analise-antes-corte`)

_Velocidade de fala, pausas e muletas_

```text
Transcreva input/source.mp4 com tempos por palavra e rode reelforge analyze no transcript. Me mostre palavras por minuto, maiores pausas, muletas verbais e as palavras dos 3 primeiros segundos antes de propor qualquer corte.
```

## Cortes

### Corte apertado estilo Reels (`corte-apertado`)

_Ritmo rápido sem cortar palavra_

```text
Planeje os cortes com --max-gap 0.30 e --padding 0.05. Me mostre quantos segundos saem e onde ficam os 5 maiores cortes antes de renderizar.
```

### Corte natural e respirável (`corte-natural`)

_Preservar pausas dramáticas_

```text
Planeje com --max-gap 0.70 e --padding 0.15 para manter respiro e pausas de ênfase. Marque no EDL quais pausas longas você manteve de propósito e por quê.
```

### Punch-in a cada virada (`punch-in`)

_Zoom alternado para retenção_

```text
Gere o EDL com --punch-in para alternar zoom leve a cada segmento e renderize em reels. Extraia frames de preview e confirme que o zoom não corta minha cabeça nem o queixo.
```

### Caçar muletas verbais (`remover-muletas`)

_Listar 'né', 'tipo', 'ah' com timestamps_

```text
Use reelforge analyze para listar muletas verbais com os tempos. Não corte automaticamente: me mostre a lista e pergunte quais remover, porque algumas fazem parte do meu jeito de falar.
```

## Legendas

### Legenda dourada cinematográfica (`legenda-dourada`)

_Estilo assinatura preto e dourado_

```text
Gere legendas cinematic-gold remapeadas pelo EDL, palavra falada em dourado, acima da zona segura inferior. Me mostre os 3 primeiros cards antes do render.
```

### Legenda neon para tech/IA (`legenda-neon`)

_Visual futurista ciano_

```text
Gere legendas no estilo neon-cyan, preset reels, e um preview de frame para eu aprovar o contraste sobre o meu fundo antes de renderizar.
```

### Legenda minimalista (`legenda-minimal`)

_Discrição para conteúdo sério_

```text
Gere legendas minimal-mono sem destaque palavra a palavra (--no-highlight) e compare um frame com a cinematic-gold para eu escolher.
```

### SRT para YouTube (`srt-youtube`)

_Legenda enviável junto do vídeo_

```text
Além do render youtube 16:9, gere o SRT remapeado pelo EDL com reelforge captions work/transcript.json --edl work/edl.json --format srt -o work/captions.srt, pronto para subir no YouTube.
```

## Hook e retenção

### Auditoria dos 3 primeiros segundos (`hook-3-segundos`)

_O hook segura o dedo?_

```text
Leia as palavras dos 3 primeiros segundos no analyze. Se o hook for fraco, proponha começar o vídeo numa frase posterior mais forte, mostre o EDL alternativo e só renderize após meu ok.
```

### Título de impacto no topo (`titulo-impacto`)

_Promessa visual sem cobrir o rosto_

```text
Crie um título ASS com reelforge title: texto curto de impacto, subtítulo com a promessa, 3 segundos, dentro da zona segura, abaixo da faixa superior coberta. Preview antes do render final.
```

### Barra de progresso dourada (`barra-progresso`)

_Sinal visual de 'falta pouco'_

```text
Renderize com --progress-bar e confirme no preview que a barra não briga com a legenda nem com a interface do Instagram.
```

### Final que emenda no começo (`loop-final`)

_Loop para reassistir_

```text
Analise a última frase e a primeira. Se der para emendar em loop sem cortar palavra, proponha o ajuste no EDL e me mostre a duração final.
```

## Advogado e autoridade

### Reel jurídico de autoridade (`reel-juridico`)

_Lei como virada, nunca aula_

```text
Edite em reels este tema jurídico para empresários. Corte apertado, legenda dourada, título com o risco em dinheiro ou prazo, lower third com meu nome e área. Nada de texto sobre meu rosto.
```

### Alerta de golpe urgente (`alerta-golpe`)

_Tensão sem sensacionalismo falso_

```text
Edite como alerta: hook na primeira frase, punch-in nas viradas, legenda bold-yellow, título com o golpe em 4 palavras. Confira cada afirmação factual antes de renderizar e me mostre as fontes.
```

### Explicação simples com metáfora (`explicacao-simples`)

_Jurídico que qualquer um entende_

```text
Edite mantendo ritmo natural, legenda clean-white e título com a metáfora central. Se alguma frase tiver jargão sem explicação, aponte o timestamp para eu regravar.
```

### Depoimento com privacidade (`depoimento-cliente`)

_Prova social sem expor dados_

```text
Edite o depoimento cortando pausas e qualquer trecho com nome, documento ou dado sensível que eu marcar. Liste os trechos removidos por privacidade antes do render.
```

## Vendas e negócios

### VSL curta vertical (`vsl-curta`)

_Oferta em menos de 90 segundos_

```text
Edite para até 90 segundos: corte apertado, legenda cinematic-gold, título com a oferta, barra de progresso. Me mostre onde cada bloco (dor, mecanismo, oferta, CTA) começa no EDL.
```

### Antes e depois com números (`antes-depois`)

_Contraste visual e numérico_

```text
Monte o corte destacando os números falados nas legendas e no título. Preview dos frames dos números antes de renderizar.
```

### FAQ que quebra objeção (`faq-vendas`)

_Uma objeção por vídeo_

```text
Edite a resposta à objeção mantendo a pergunta como título nos 3 primeiros segundos e legenda remapeada. Duração alvo: menos de 60 segundos.
```

## Educação e podcast

### Aula curta 16:9 (`aula-curta`)

_YouTube com capítulos_

```text
Renderize preset youtube, fit contain, gere SRT e me entregue a lista de capítulos com timestamps a partir das pausas longas do transcript.
```

### Clipe de podcast vertical (`clipe-podcast`)

_Trecho forte de conversa longa_

```text
A partir do transcript do episódio, aponte os 5 trechos com maior densidade de frase citável, gere EDL e legenda de cada um em reels e me deixe escolher antes de renderizar todos.
```

### Lote da semana (`batch-semana`)

_Vários vídeos, mesmo padrão_

```text
Use reelforge batch na pasta input/semana com preset reels e fit blur. Me entregue a tabela final com duração e tamanho de cada saída verificada por probe.
```

## Revisão e QA

### QA antes de postar (`qa-final`)

_Checklist técnico completo_

```text
Confira a entrega em duas partes: (1) QA do plano com reelforge qa --edl work/edl.json --analysis work/analysis.json (não confere o MP4); (2) MP4 final com probe, frames de preview com zonas seguras, legenda sincronizada no começo/meio/fim, loudness e rosto descoberto. Liste aprovado/reprovado item a item.
```

### Preview com zonas seguras (`preview-zonas`)

_Ver onde a interface cobre_

```text
Rode reelforge preview nos segundos 1, metade e penúltimo segundo, com overlay de zonas seguras, e me mostre os frames antes do render final.
```

### Mostrar o comando exato (`dry-run`)

_Transparência total do render_

```text
Mostre o comando FFmpeg exato com --dry-run e explique cada filtro em linguagem simples. Não renderize ainda.
```

### Comparar duas versões (`comparar-versoes`)

_A/B de corte e legenda_

```text
Renderize duas versões mudando só uma variável (max-gap ou estilo de legenda), nomeie final-a.mp4 e final-b.mp4 e compare duração, tamanho e frames lado a lado.
```

## Windows, Mac e apps desktop

### Instalar do zero (Windows e Mac) (`instalar-windows`)

_Setup guiado com winget ou brew_

```text
Me guie pela instalação no meu sistema. Primeiro, só verificações manuais, sem instalar nada: rode git --version, py --version (Windows) ou python3 --version (Mac), ffmpeg -version e, se o ReelForge já estiver instalado, reelforge doctor; me diga o que falta e o que cada comando mostrou. Não rode install.ps1 nem install.sh nessa etapa de check — o instalador instala de verdade, ele não é um modo de verificação. Só depois do meu ok explícito, rode o instalador do meu sistema (install.ps1 no Windows, install.sh no Mac). No fim, doctor verde e lembrete de reabrir o app (Claude Code ou Codex Desktop).
```

### Pasta com espaços e acentos (`pasta-com-espacos`)

_Caminhos reais no Windows e no Mac_

```text
Meu vídeo está numa pasta com espaços e acentos. Monte todos os comandos do meu terminal (PowerShell no Windows, Terminal no Mac) com aspas corretas e confirme com probe antes de editar.
```

### Transcrição local privada (`transcrever-local`)

_Whisper na própria máquina (mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI))_

```text
Transcreva localmente com reelforge transcribe --model small --language pt. Se o faster-whisper não estiver instalado, me mostre o comando pip exato e peça meu ok antes. A transcrição roda local, mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI) — não trate o fluxo como 100% privado.
```

### Novo projeto organizado (`projeto-novo`)

_Estrutura input/work/output_

```text
Crie um projeto novo com reelforge init, explique onde coloco o vídeo, onde ficam transcript/EDL/legendas e onde sai o final.
```

## Voz clonada

### Consentimento antes do clone (`voz-consentimento`)

_Manifesto de consentimento antes de gerar (sem assinatura verificada pela CLI)_

```text
Crie o manifesto de consentimento com reelforge voice consent para minha própria voz, finalidade conteúdo educativo, e só prossiga depois que eu confirmar. Nunca clone voz de terceiros sem autorização documentada.
```

### QA da amostra de voz (`voz-qa-amostra`)

_Clipping, silêncio e duração_

```text
Rode reelforge voice qa na minha amostra WAV e me diga, item a item, se ela está pronta para clone ou o que regravar.
```

### Clone local com XTTS (`voz-xtts-local`)

_Sem upload da voz p/ provedor de voz (mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI))_

```text
Monte o plano reelforge voice plan --provider xtts --purpose "conteúdo educativo" --sample input/voz.wav --consent work/consent.json --script work/roteiro.txt com minha amostra e este roteiro, mostre os comandos exatos e peça meu ok antes de instalar qualquer pacote. O XTTS roda local, mas o conteúdo que o agente lê nesta sessão é processado pelo provedor do app (Anthropic/OpenAI) — não trate o fluxo como 100% privado.
```

### Clone PT-BR com F5-TTS (`voz-f5-ptbr`)

_Qualidade em português_

```text
Monte o plano F5-TTS (voice plan --provider f5 --purpose "conteúdo educativo" --sample input/voz.wav --consent work/consent.json --script work/roteiro.txt; o --consent é exigido e validado contra a amostra/escopo) para este roteiro em pt-BR, segmente em trechos naturais e me mostre tempo estimado por trecho antes de sintetizar.
```

### Clone em nuvem ElevenLabs (`voz-elevenlabs`)

_Payload sem expor chave_

```text
Gere o payload ElevenLabs com reelforge voice plan --provider elevenlabs --purpose "conteúdo educativo" --sample input/voz.wav --consent work/consent.json --script work/roteiro.txt. Exige consentimento gravado com --allow-cloud (o texto do roteiro sai da máquina). A chave fica só na variável de ambiente; nunca cole a chave no chat nem no repositório.
```

### Dublagem com minha voz (`voz-dublagem`)

_Outro idioma, mesma identidade_

```text
Monte o plano de dublagem para inglês preservando números e termos jurídicos, com revisão humana da tradução e rótulo de voz sintética.
```

### Corrigir um trecho regravando só ele (`voz-correcao-trecho`)

_Sem refazer o vídeo todo_

```text
Identifique a frase errada no transcript, gere só esse trecho com meu clone autorizado, encaixe no EDL e confira a emenda no preview.
```

### Rótulo de IA e transparência (`voz-rotulo-ia`)

_Conformidade com a plataforma_

```text
Prepare o texto de divulgação de voz sintética e me lembre de ativar o rótulo de IA da plataforma antes de postar.
```

## Motion graphics

### Lower third cinematográfico (`motion-lower-third`)

_Nome e área animados_

```text
Gere um lower third com reelforge motion lower-third com meu nome e área, dentro da zona segura, fora das faixas cobertas, e me mostre um frame antes do render.
```

### Contador de dinheiro (`motion-contador-dinheiro`)

_Número que sobe com easing_

```text
Crie um counter card do valor falado no vídeo com reelforge motion counter, sincronizado com a palavra do número no transcript.
```

### Gráfico de barras animado (`motion-grafico-barras`)

_Comparação visual de dados_

```text
Monte um bar chart com os três números da minha fala usando reelforge motion chart, destaque o maior em dourado e confira cada valor contra o transcript.
```

### Callout apontando detalhe (`motion-callout`)

_Anel pulsante no ponto certo_

```text
Gere um callout com reelforge motion callout apontando para o documento na tela, sem cobrir meu rosto, e valide no preview.
```

### Progresso em pontos (`motion-progresso-pontos`)

_Retenção sem barra comum_

```text
Adicione os pontos de progresso com reelforge motion progress combinando com a duração editada do EDL.
```

### Pacote motion completo (`motion-pacote-completo`)

_Lower third + contador + callout_

```text
Planeje o pacote motion do vídeo inteiro a partir do studio plan: um elemento por virada, nunca dois competindo na mesma frase.
```

### Identidade preto e dourado (`motion-identidade-marca`)

_Consistência visual total_

```text
Aplique a identidade preto e dourado em título, legenda, lower third e contador, e me mostre os frames lado a lado para aprovar.
```

### Motion com restraint (`motion-sem-exagero`)

_Impacto sem poluição_

```text
Revise o plano e remova qualquer motion que não mude a compreensão da frase. Menos elementos, cada um no momento exato.
```

## B-roll

### Catalogar minha biblioteca (`broll-catalogo`)

_Tags e licenças organizadas_

```text
Rode reelforge broll scan na minha pasta de B-roll e liste arquivos sem licença registrada antes de usar qualquer um.
```

### Plano de B-roll por frase (`broll-plano-semantico`)

_Match por palavras-chave/tokens do catálogo (não é busca semântica)_

```text
Gere o plano com reelforge broll plan --catalog work/catalog.json --transcript work/transcript.json --edl work/edl.json a partir do transcript (match por palavras-chave da frase com os tokens do catálogo, não busca semântica/embeddings), mostre os slots sem asset e as queries de busca sugeridas.
```

### B-roll em PiP dourado (`broll-pip`)

_Rosto continua âncora_

```text
Composite o B-roll em PiP com borda dourada usando reelforge broll render --mode pip e confira que não cobre meu rosto nem a legenda.
```

### B-roll tela cheia (`broll-fullscreen`)

_Respiro visual total_

```text
Use fullscreen só nas frases de exemplo concreto, voltando para mim na virada. Mostre os timestamps antes de renderizar.
```

### Split screen falante + prova (`broll-split`)

_Prova visual simultânea_

```text
Monte split com documento/prova em cima e eu embaixo nas frases de evidência, legenda sempre legível.
```

### Manifesto de licenças (`broll-licencas`)

_Nada sem direito de uso_

```text
Entregue o manifesto de licenças de todos os B-rolls usados e bloqueie o render se algum estiver como unknown.
```

### Queries para banco de mídia (`broll-busca-stock`)

_Buscar o que falta_

```text
Para cada slot sem asset, gere 3 queries de busca em inglês para bancos de mídia e o nome de arquivo ideal para salvar no catálogo.
```

### B-roll gerado por IA (`broll-ia-generativo`)

_Prompt + continuidade_

```text
Para os slots sem asset, escreva prompts de vídeo generativo com continuidade visual, duração exata do slot e instrução de rótulo de IA.
```

## Kinetic typography

### Kinetic impact nas palavras-chave (`kinetic-impact`)

_Pop de escala sincronizado_

```text
Gere kinetic typography estilo impact com reelforge kinetic, só palavras de ênfase em dourado e tamanho maior.
```

### Cascade de pergunta (`kinetic-cascade`)

_Palavras caem no lugar_

```text
Use estilo cascade na frase-pergunta do meio do vídeo e silêncio de respiro logo depois.
```

### Orbit para abertura (`kinetic-orbit`)

_Energia nos 3 primeiros segundos_

```text
Use estilo orbit só no hook e volte para legenda normal depois, para não cansar.
```

### Kinetic minimalista (`kinetic-minimal`)

_Sério, sem gritaria visual_

```text
Use estilo minimal com fades suaves para tema sensível, mantendo a palavra falada destacada.
```

### Números gigantes (`kinetic-numeros`)

_O número é o hook_

```text
Destaque cada número falado em kinetic gigante sincronizado, conferindo valor e unidade contra o transcript.
```

### Kinetic ou legenda? (`kinetic-vs-legenda`)

_Escolha por frase_

```text
A partir do studio plan, decida frase a frase onde kinetic substitui a legenda e onde os dois competiriam; me mostre a tabela.
```

## 3D e CGI

### Hero 3D no navegador (`tresd-three-hero`)

_Three.js via CDN — sem instalar nada, mas precisa de internet na primeira abertura_

```text
Gere a cena com reelforge 3d three com meu título, partículas douradas e órbita cinematográfica; me diga como gravar/renderizar em 1080x1920.
```

### Produto fotorreal no Blender (`tresd-blender-produto`)

_Cycles + HDRI + PBR_

```text
Gere o script Blender com reelforge 3d blender apontando para meu modelo GLB e HDRI, e liste o que falta para fotorrealismo de verdade.
```

### Shot list cinematográfica (`tresd-shotlist`)

_Planos, lentes e movimentos_

```text
Monte a shot list 3D de 6 segundos com lente, movimento e propósito de cada plano antes de renderizar qualquer frame.
```

### Reveal de logo 3D (`tresd-logo-reveal`)

_Abertura de marca_

```text
Crie o reveal da minha marca em 3D dourado sobre preto, 2 segundos, terminando no frame exato do início do Reel.
```

### Transição portal 3D (`tresd-transicao-portal`)

_Entre cenas sem corte seco_

```text
Planeje uma transição portal 3D entre a cena do problema e a da solução, com SFX sincronizado.
```

### Personagem/objeto 3D (`tresd-personagem`)

_Ativo real, sem promessa mágica_

```text
Me diga exatamente quais ativos (modelo, texturas, rig) são necessários para o personagem 3D que quero e gere o script Blender preparado para recebê-los.
```

### Fila de render 3D (`tresd-render-fila`)

_GPU, samples e tempo_

```text
Estime frames, samples e tempo de render Cycles para 6s em 1080x1920 e proponha o equilíbrio qualidade/tempo.
```

### Compositar 3D no Reel (`tresd-composite`)

_Grão, cor e sombra casados_

```text
Composite o insert 3D no vídeo editado casando cor, grão e vinheta com FFmpeg, e confira o frame de emenda.
```

## Studio e storyboard

### Studio plan completo (`studio-plano-completo`)

_Storyboard + cues + QA_

```text
Rode reelforge studio no transcript e me entregue o storyboard cena a cena com job, visual, SFX e música antes de qualquer render.
```

### Hook como cena 1 (`studio-hook-primeiro`)

_Frame 1 vende o vídeo_

```text
Garanta que a cena 1 seja hook com kinetic impact e título legível sem som; se não for, proponha reordenar frases.
```

### Auditoria de ritmo (`studio-ritmo`)

_Uma virada a cada poucos segundos_

```text
Analise o studio plan e aponte trechos longos sem virada visual ou de argumento, com sugestão de corte ou B-roll.
```

### Mapa de música e SFX (`studio-musica-sfx`)

_Ducking e hits nos lugares certos_

```text
Monte o mapa de música/SFX a partir dos jobs das cenas: ducking sob a voz, hit só em virada, silêncio antes da pergunta.
```

### Versão de 15 segundos (`studio-versao-15s`)

_Corte cirúrgico do mesmo material_

```text
A partir do studio plan, selecione as cenas indispensáveis para uma versão de 15s sem perder a tese.
```

### Versão YouTube 16:9 (`studio-versao-youtube`)

_Mesmo plano, outra tela_

```text
Adapte o studio plan para youtube 16:9: B-roll fullscreen mais longo, chart maior, capítulos por cena.
```

### Série a partir de um vídeo (`studio-serie`)

_Um tema, cinco peças_

```text
Divida o storyboard em 5 Reels autônomos, cada um com hook próprio, sem repetir frase entre eles.
```

### QA checklist do studio (`studio-qa-checklist`)

_Nada sai sem conferir_

```text
Rode o QA do plano (reelforge qa --edl work/edl.json --analysis work/analysis.json --studio work/studio.json): ele confere o plano, não o MP4. Para o vídeo final, some probe + preview com zonas seguras e reporte aprovado/reprovado item a item com evidência.
```

## IA generativa

### Prompt de vídeo generativo (`ia-prompt-video`)

_Cena, câmera, luz, duração_

```text
Escreva o prompt de vídeo para esta cena com sujeito, ação, câmera, lente, luz, duração e prompt negativo, pronto para colar no gerador.
```

### Capa cinematográfica (`ia-prompt-imagem-capa`)

_Hook visual da capa_

```text
Escreva o prompt da capa: cena de ação no momento da dor, tipografia épica, espaço para título, sem deformar rostos.
```

### Continuidade entre gerações (`ia-continuidade`)

_Mesmo personagem, mesma luz_

```text
Monte a folha de continuidade (personagem, roupa, luz, paleta) para gerar todas as cenas sem quebrar identidade.
```

### Prompt negativo completo (`ia-negative-prompt`)

_Evitar os erros clássicos_

```text
Gere o prompt negativo para vídeo de advogado falando: mãos deformadas, texto ilegível, logo inventado, rosto derretendo.
```

### Upscale e interpolação (`ia-upscale-interpolacao`)

_Qualidade final de entrega_

```text
Planeje upscale/interpolação do material gerado para 1080x1920 30fps sem artefato, com comando FFmpeg exato.
```

### Avatar apresentador (`ia-avatar-apresentador`)

_Clone visual com consentimento_

```text
Monte o fluxo de avatar com minha imagem autorizada, voz clonada consentida e rótulo de IA, sem prometer indistinguibilidade.
```

### Localização completa (`ia-traducao-dublagem-total`)

_Voz, legenda e capa traduzidos_

```text
Localize o Reel para inglês: dublagem com meu clone, legenda remapeada, capa traduzida e QA de termos.
```

### Roteiro cena a cena (`ia-roteiro-cena`)

_Do tema ao storyboard_

```text
Transforme este tema em roteiro cena a cena com hook, viradas, prova, CTA e job visual de cada frase para o studio plan.
```

### Teste A/B de capas (`ia-thumbnail-teste`)

_Duas hipóteses, um vencedor_

```text
Gere duas capas com hipóteses diferentes de hook visual e o critério de leitura em 24-72h para escolher.
```

### Direitos dos ativos de IA (`ia-direitos-ativos`)

_Licença e registro_

```text
Liste cada ativo gerado, ferramenta, licença de uso comercial e onde registrar antes de publicar.
```

## Distribuição e QA

### Legenda do post completa (`dist-legenda-post`)

_Texto que complementa o vídeo_

```text
Escreva a legenda do post com palavra-chave na primeira linha, conhecimento complementar, CTA de envio para pessoa nomeada e exatamente 5 hashtags.
```

### Comentário fixado binário (`dist-comentario-fixado`)

_Resposta em duas palavras_

```text
Crie o comentário fixado com pergunta binária respondível em duas palavras, sem mecânica de palavra-chave.
```

### Título de capa que para o dedo (`dist-capa-titulo`)

_Promessa em 4 palavras_

```text
Proponha 5 títulos de capa de até 4 palavras com tensão e número/prazo, e recomende um com justificativa.
```

### Formato e duração ideais (`dist-horario-formato`)

_Decisão com dados do perfil_

```text
Recomende duração e formato com base nas métricas recentes que eu colar aqui, sem prometer alcance.
```

### Leitura de métricas 24-72h (`dist-leitura-metricas`)

_Skip, sends, saves, follows_

```text
Leia as métricas que eu colar (skip 3s, sends/saves/follows por alcance) e diga o que mudar no próximo vídeo, sem inventar benchmark.
```

### Trial Reel de ângulo novo (`dist-trial-reel`)

_Teste sem repetir_

```text
Proponha um Trial Reel com ângulo genuinamente diferente do mesmo tema, nunca microvariação.
```

### Reaproveitar sem repetir (`dist-reaproveitar`)

_Novo ângulo, mesmo ativo_

```text
Transforme este Reel em carrossel e em Shorts mudando ângulo e abertura, sem repostar idêntico.
```

### Acessibilidade completa (`dist-acessibilidade`)

_Legenda, contraste, descrição_

```text
Confira contraste da legenda, velocidade de leitura, SRT anexo e descrição acessível do vídeo.
```

### Arquivar o projeto (`dist-arquivo-projeto`)

_Reprodutível daqui a um ano_

```text
Organize input/work/output, EDL, planos e licenças para eu re-renderizar idêntico daqui a um ano.
```

### Release do projeto (`dist-release-github`)

_Changelog e tag_

```text
Prepare a release: changelog, testes verdes, dashboard atualizado e notas honestas do que mudou.
```
