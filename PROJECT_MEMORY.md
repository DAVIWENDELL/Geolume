# GeoLume — Memória operacional do projeto

## Decisões confirmadas

- GeoLume é uma experiência web SaaS; QGIS permanece como motor interno headless.
- A primeira entrada suportada é um GeoJSON com um polígono simples.
- O worker gera mapa, memorial preliminar e JSON técnico.
- O fluxo síncrono permanece útil para depuração; o assíncrono usa Redis/Celery.
- PostgreSQL/PostGIS é a persistência local do projeto.
- Celery usa `--pool=solo` enquanto a segurança de QGIS em outros pools não for demonstrada.
- O mapa-base OSM é adequado para desenvolvimento, mas não deve ser tratado como provedor de produção em escala sem verificar a política/licença.
- O memorial deve continuar identificado como preliminar até que requisitos profissionais e legais sejam definidos.
- 2026-10-01 — Catálogo de camadas definido só no servidor (`geolume_worker/camadas.py`, servido por `GET /camadas` com sessão). Motivo: uma fonte única para tela e PDF. Camadas sem fonte licenciada (satélite, limites, hidrografia, rodovias) ficam desabilitadas e sem URL até haver provedor confirmado.
- 2026-10-01 — O `mapa.pdf` não contém camada raster nem acessa a rede; OSM é só pré-visualização. Verificado gerando PDFs em container `--network none`.
- 2026-10-01 — Alfa do preenchimento: `alfa8 = floor(alfa × 255 + 0,5)` (metade para cima) no Python e no JavaScript. O `round()` do Python foi rejeitado porque arredonda ao par e faria tela e PDF divergirem em 30 % e 70 %. Alfa inválido é recusado, nunca corrigido.
- 2026-10-01 — Jobs antigos sem `estilo`/`alfa_preenchimento` valem `padrao`/0.35, sem migração de banco.
- 2026-10-01 — O frontend não tem mais lista local de mapas-base nem fallback de catálogo: sem catálogo válido, `withBase` não troca o mapa-base e a legenda mostra "Mapa-base: nenhum". O polígono muda só por `mapView.setStyle` (prancha completa). Não reintroduzir lista fixa no navegador.
- 2026-10-03 — Estratégia financeira e de produto: finalizar primeiro um MVP demonstrável sem criar custos de APIs pagas, usando dados fictícios, GeoJSON, QGIS headless e pré-visualização controlada. APIs de satélite/mapas comerciais, formatos adicionais, cobrança, revisão paga e editor completo ficam para depois de obter apoio, parceria ou financiamento. Motivo: o cliente não pode financiar o desenvolvimento neste momento; o sistema inicial será demonstrado a possíveis apoiadores como prova da ideia.
- 2026-12-08 — A interface passou a ser um editor (navegação, painel, folha, propriedades), ainda em HTML/CSS/JS puro. Motivo: pedido do cliente, com imagem de referência. O nome é só "GeoLume". Elementos da referência sem suporte no sistema (desfazer, formatos além do A4, pastas, tema escuro) ficaram de fora em vez de virar botões sem função. Lista em `DESIGN.md`.
- 2026-12-08 — Modelos de prancha são molduras próprias, sem mapas de terceiros. Motivo: o cliente quer evitar plágio e quer que cada modelo possa ser escolhido e saia no PDF. Os valores novos (`quadros`, `largo`, `aberto`, `retrato`, `moderno`) entram no campo `legenda` que já existia, sem migração de banco; os três layouts originais não mudaram. Alternativa rejeitada: mostrar mapas prontos como referência.

- 2026-12-09 — "Criar nova versão" é feito só no navegador: o GeoJSON vem de `GET /jobs/{id}/input` (rota autorizada, bytes intactos), a logo de `GET /jobs/{id}/logo` e o envio é o `POST /jobs/async` de sempre. Motivo: nenhum contrato de API novo e o job de origem fica intocado. Alternativa rejeitada: rota de servidor que reprocessasse o arquivo guardado. Limite conhecido: o controle de opacidade anda de 1 %, então um alfa salvo pela API com mais casas é arredondado no rascunho.
- 2026-12-09 — A folha central virou prévia esquemática do modelo, com as medidas de `LAYOUTS`. O PDF do QGIS continua sendo o resultado final. Troca aceita: no desktop o mapa encolhe com a proporção da folha (cerca de 125 px em 1024×768 com painéis e Resultado abertos); o mínimo de 200 px do mapa passou a valer só onde a página rola (abaixo de 1024 px), e no desktop o teste exige 120 px e a proporção do modelo.

## Fatos verificados no repositório

- A interface é HTML/CSS/JavaScript puro servido pelo FastAPI.
- Há autenticação por sessão, autorização por job, CSRF, limites de upload e sanitização de arquivos.
- Há personalização de prancha: projeto, responsável, logo, cores e layout.
- Há pré-visualização Leaflet e catálogo de camadas.
- Testes de unidade, API, worker e E2E estão versionados.
- O Git do projeto estava limpo no início desta documentação.

## Contexto do AI Brain

A memória compartilhada foi consultada antes da documentação. Ela contém notas históricas sobre identidade, arquitetura planejada e estado do MVP. Algumas notas antigas descrevem o projeto como ainda não implementado; o código atual comprova que o MVP já possui API, Celery, Redis, PostgreSQL, interface e testes. Por isso, código e testes são o estado atual; a memória deve continuar sendo atualizada com fatos aprovados, sem substituir a inspeção do repositório.

## Pendências conhecidas

- Existem referências históricas a jobs que ficaram presos em `started` durante uma falha anterior; investigar antes de criar rotina de recuperação.
- Ainda faltam validação com clientes, arquivos reais maiores, concorrência e definição de requisitos profissionais do memorial.
- KML, Shapefile, clientes, imóveis, multi-tenancy de produção e billing não devem ser tratados como implementados.

## Registro de decisões futuras

Ao tomar uma decisão que afete produto, contrato de API, segurança, formato de arquivo, PDF ou infraestrutura, adicionar:

- data;
- decisão;
- motivo;
- alternativas rejeitadas;
- impacto e testes necessários.

Não registrar senhas, tokens, dados pessoais de clientes ou conteúdo bruto de arquivos enviados.
