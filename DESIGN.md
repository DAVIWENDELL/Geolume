# GeoLume — Sistema visual atual

## Princípios

- A interface deve parecer uma operação técnica clara, não um clone do QGIS.
- O usuário deve entender o estado do job, a entrada e os documentos sem conhecer a implementação.
- Erros devem ser acionáveis e não revelar caminhos internos ou stack traces.
- O mapa ajuda a confirmar a geometria; não substitui a validação server-side.
- O PDF deve ser legível e tecnicamente organizado, sempre com indicação preliminar quando aplicável.

## Componentes existentes

- Editor servido por `worker/web/index.html`, sem etapa de build.
- Tokens (cores, tipografia, medidas, sombras) em `worker/web/tokens.css`; `worker/web/styles.css` usa só esses tokens, salvo branco e transparências.
- Fonte Inter Variable e ícones Lucide copiados em `worker/web/vendor/`, com licença e versão; nenhum recurso visual vem de CDN.
- Módulos JS separados para API, modelo, mapa, camadas, polling, renderização e prancha. `shell.js` cuida só da estrutura da tela (painéis, abas, menus, avisos).
- Leaflet 1.9.4 local, com fallback quando os tiles não carregam.
- Os arquivos da tela saem com `Cache-Control: no-cache` (o navegador confere o ETag a cada uso) e o `index.html` pede `tokens.css`, `styles.css`, `js/app.js` e, pelo import map, cada módulo de `js/` com `?v=AAAAMMDD[-n]`. Ao mudar CSS ou JS, atualize essa versão em todos os pontos do `index.html` (o teste `cache.spec.mjs` confere que todo módulo está no import map): quem já tinha a versão antiga em cache busca a nova na hora.
- Estados de autenticação, upload, fila, processamento, conclusão e falha.

## Marca

- O nome do sistema é **GeoLume**, sem extensão ("Studio", "Estúdio"). A logo original não é redesenhada.
- Paleta: verde profundo `#093D30`, verde `#16784F`, verde suave `#E3F1E8`, fundo `#F5F7F6`, borda `#E1E6E3`, texto `#17241F`, dourado `#C99A55` (só detalhes). O texto secundário é `#5C6C65`: o `#64746D` da paleta foi escurecido para ter contraste de 4,5:1 também sobre a área cinza.

## Composição da operação

- Barra superior: documento atual e seu estado, Pré-visualização, Processar, Exportar, Memorial, Histórico e menu do usuário: foto de perfil, acessibilidade (tamanho do texto, alto contraste, foco bem visível) e Sair. O menu abre e fecha pelo `app.js` (não é um menu do `shell.js`), para "Trocar foto" não fechá-lo.
- Navegação à esquerda, recolhível: Projeto, Modelos, Histórico e Ajuda abrem o painel esquerdo; Textos, Camadas, Estilo e Identidade abrem as propriedades, à direita. Os dois painéis fecham para dar espaço ao mapa.
- Centro: ferramentas, folha deitada ou em pé conforme o modelo, legenda e zoom. O Resultado aparece abaixo só quando há um job aberto.
- A folha é uma prévia esquemática do modelo: o mapa e os quadros (Dados do imóvel, Dados técnicos, Legenda, Norte e escala, Tabela de vértices) ficam nas posições de `LAYOUTS`, a mesma geometria das miniaturas e do PDF; no Moderno o cabeçalho vira a faixa verde do título. Os quadros mostram só o título; o conteúdo real sai no `mapa.pdf`, e uma nota abaixo do mapa diz isso. Nos originais (Padrão e legendas), sem moldura no PDF, os quadros são tracejados.
- No desktop a folha guarda a proporção do modelo, então o mapa encolhe junto: em 1024×768 com os dois painéis abertos ele tem cerca de 125 px de altura, com o Resultado aberto (Pré-visualização dá mais espaço). Abaixo de 1024 px a página rola e o corpo da folha cresce só na altura até o mapa ter 200 px; as posições relativas se mantêm.
- Um job concluído oferece "Criar nova versão": um rascunho com o mesmo GeoJSON e as opções salvas, identificado por uma faixa acima da folha com o modelo escolhido. Processar cria outro job; o de origem e os downloads dele não mudam. Se o GeoJSON original não estiver mais no servidor, o rascunho mantém as opções e pede o arquivo.
- Barra de status: arquivo, tamanho, validação ou processamento, o motivo quando Processar está bloqueado, zoom e estado da API.
- Processar fica sempre visível no desktop. Exportar e Memorial só habilitam com o job concluído que está na tela; escolher outro arquivo os desabilita.
- As opções à direita valem para o próximo envio; com um job aberto, um aviso diz isso.
- O painel Modelos mostra só o esquema da folha (título, área do mapa e quadros), desenhado com as medidas do PDF, e todo modelo listado é gerado de verdade. Mapas de terceiros não entram na tela nem no repositório, nem como exemplo.
- A partir de 1024 px a página não rola: cada painel rola por dentro. Verificado em 1024×768, 1280×720, 1366×768, 1440×900, 1920×1080 e 2560×1080.
- Abaixo de 1024 px vira uma coluna (painel, mapa e resultado, propriedades), com a navegação fixa no rodapé, e todo controle tocável tem pelo menos 44 px. No desktop os controles têm 36 px e nenhum alvo fora de texto corrido tem menos de 24 px.
- Abaixo de 640 px, o cartão do histórico mostra arquivo, estado e data e o cartão inteiro abre o job; os downloads ficam no Resultado. Links dentro do cartão ocupavam o centro dele e transformavam o toque para abrir em download.
- Identificadores técnicos ficam em detalhes expansíveis. A falha de um job mostra o motivo sem o código interno do início (`geometria_invalida: ...`).
- Painel aberto, aba e navegação recolhida ficam só em memória.

## Ainda não existe

Não criar botão para isto antes de haver suporte real: desfazer/refazer, formatos além do A4, subtítulo, espessura livre do contorno, pastas de projetos, salvamento automático, tela de configurações e tema escuro.

## Mapa

- Mapa-base padrão: OpenStreetMap, com atribuição.
- Opção sem mapa-base.
- Satélite permanece desabilitado até existir provedor com licença adequada.
- Catálogo de camadas vem do servidor (`GET /camadas`), em três grupos: disponíveis, dependem de fonte oficial e planejadas; camadas indisponíveis ficam desabilitadas com aviso.
- OSM aparece só na pré-visualização, com o aviso "Somente na pré-visualização — não entra no PDF"; se o catálogo falhar, a tela fica sem mapa-base e o polígono continua visível.
- Polígono pode ser mostrado/ocultado; estilo (Padrão, Técnico, Preto e branco) e opacidade do preenchimento ficam nas propriedades da prancha, valem igual na tela e no PDF, e o contorno nunca fica transparente.
- A amostra "Polígono do imóvel" da legenda usa as mesmas cores e opacidade aplicadas ao polígono no mapa.
- O botão de enquadrar deve continuar funcionando mesmo quando o polígono estiver oculto.
- Falha de tiles não pode impedir upload, processamento ou downloads.

## Prancha e PDF

- Mapa: A4 paisagem, ou retrato no modelo "Mapa alto", margem mínima de 5 mm, sem sobreposição.
- Memorial: A4 retrato, páginas adicionais quando necessário, rodapé em todas as páginas.
- Layouts da prancha: os originais (Padrão, Legenda lateral, Legenda inferior) e as molduras Quadros à direita, Mapa largo, Mapa aberto, Mapa alto e Moderno.
- Logo: PNG/JPEG validado e normalizado pelo servidor.
- Texto fornecido pelo usuário ou GeoJSON deve ser literal; não pode ser avaliado como expressão QGIS.
- A tabela do mapa pode ser truncada com aviso; o memorial mantém todos os vértices.

## Regras para novas telas

- Preserve o fluxo de login → novo processamento → acompanhamento → resultado/histórico.
- Mostre estados vazios e falhas de rede sem quebrar a tela.
- Não dependa de `localStorage` para decisões críticas ou segurança.
- Adicione testes de unidade para lógica pura e E2E para o fluxo visual/real.
- Inspecione visualmente PDFs e telas quando alterar layout.

## Licenciamento e produção

Não ativar novos mapas-base, imagens de satélite, fontes ou bibliotecas sem registrar licença e condições de uso. Desenvolvimento local com OSM não autoriza automaticamente tráfego comercial em escala.
