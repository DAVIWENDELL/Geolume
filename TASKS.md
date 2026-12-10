# GeoLume — Tarefas e próximos passos

Legenda: `[ ]` pendente · `[x]` verificado no repositório · `[?]` precisa de decisão ou validação externa.

## Estado confirmado

- [x] Worker PyQGIS headless com validação de um polígono GeoJSON.
- [x] Reprojeção para SIRGAS 2000 / UTM dentro da cobertura suportada.
- [x] Geração de `mapa.pdf`, `memorial.pdf` preliminar e `resultado.json`.
- [x] API FastAPI síncrona e assíncrona.
- [x] Redis + Celery com uma sessão QGIS por processo.
- [x] PostgreSQL para usuários, sessões e jobs.
- [x] Upload, histórico, polling, downloads e mapa Leaflet local.
- [x] Personalização opcional da prancha com cores, logo e oito layouts; cinco são molduras próprias, com A4 retrato e escala numérica (2026-12-08: PDFs reais inspecionados).
- [x] Catálogo de camadas servido por `GET /camadas`, estilos do polígono (Padrão, Técnico, Preto e branco) e opacidade do preenchimento iguais na pré-visualização e no `mapa.pdf` (verificação final em 2026-10-01: suítes completas verdes, PDFs reais inspecionados, geração em container sem rede).
- [x] Redesign da interface como editor (2026-12-08): barra superior, navegação recolhível, painéis Projeto/Modelos/Histórico/Ajuda, folha central, propriedades em abas e barra de status, sem mudar API, worker ou PDFs. Substitui a composição anterior da tela; unitários e E2E adaptados e ampliados (`tests-web/e2e/interface.spec.mjs`).
- [x] Varredura final de UX da tela principal (2026-10-01): amostra da legenda segue o estilo do polígono, alvos de 44 px em tablet e celular, histórico mobile sem links no cartão e falha sem código interno; cobertos por unitário e E2E.
- [x] Testes unitários, worker, API e Playwright versionados.
- [x] Proteções de autenticação, autorização, CSRF, limites e arquivos.

## Próxima prioridade — produto

- [ ] Finalizar o MVP demonstrável sem custos de APIs comerciais.
- [ ] Implementar e validar o layout profissional real do `mapa.pdf` no backend/QGIS.
- [ ] Demonstrar o fluxo atual a apoiadores e possíveis parceiros, deixando clara a diferença entre MVP implementado e visão futura.
- [ ] Confirmar requisitos profissionais do memorial antes de chamá-lo de documento final.
- [ ] Validar arquivos fictícios maiores e variados sem colocá-los no Git.
- [ ] Definir critérios mensuráveis para tempo de processamento e concorrência.
- [ ] Registrar como pós-financiamento a decisão sobre KML, Shapefile, satélite e provedores de mapas.

## Próxima prioridade — experiência

- [x] Teste dos modelos (2026-12-09): `prancha.spec.mjs` esperava `POST /jobs`, mas a tela envia `/jobs/async`. Agora cobre os oito modelos pelo task_id da resposta 202 e confere no `mapa.pdf` a orientação, a tabela de vértices e a posição dos quadros contra `LAYOUTS`.
- [x] Nova versão de um job concluído pelo Histórico (2026-12-09), com o caso de GeoJSON original indisponível; `versao.spec.mjs` em desktop e celular.
- [x] Prévia esquemática na folha central (2026-12-09): mapa e quadros do modelo, faixa do Moderno, legibilidade conferida na tela e em PDFs A4 com imóvel alongado e com 240 vértices (`previa.spec.mjs`).
- [x] Barra de escala legível (2026-12-10): com o imóvel de 240 vértices os números se encostavam ("0 100200300400 m") nos três layouts originais. A barra agora reduz os segmentos quando os números não cabem; saiu "0 200 400 600 m". `test_escala_legivel.py` cobre 7 imóveis × 8 layouts no PDF real; os demais imóveis ficaram iguais.
- [x] Descrição perimetral trecho a trecho no memorial (2026-12-10): azimute, distância e coordenadas de cada vértice, do V1 de volta ao V1, coerentes com o quadro. Memorial continua preliminar. A regra de uma página passou de 14 para 6 vértices, porque o texto completo ocupa mais espaço.
- [ ] Ajustar os layouts da prancha conforme a revisão do cliente (mudanças ainda a definir).
- [ ] Melhorar acessibilidade e UX pendentes sem alterar o contrato de jobs.
- [ ] Confirmar o provedor de tiles para uso comercial antes de ativar satélite ou abrir tráfego de produção.
- [ ] Refinar estados de erro e recuperação de jobs presos.
- [ ] Separar claramente dados de demonstração de dados de cliente.

## Depois da validação do MVP

- [ ] Modelar clientes/imóveis somente após confirmar o fluxo com usuários.
- [ ] Definir autorização e multi-tenancy de produção.
- [ ] Planejar object storage, backups, HTTPS, secrets e observabilidade.
- [ ] Benchmarkar frio/quente com fixture determinística, RSS e limites do container.
- [ ] Adicionar formatos de entrada com testes de contrato específicos.

## Regras de execução

1. Não começar pelo frontend ou por infraestrutura de produção quando a decisão de produto ainda estiver aberta.
2. Cada tarefa de código deve ter escopo pequeno, teste e critério de aceitação.
3. Mudanças em PDF exigem geração real e inspeção visual.
4. Mudanças no worker QGIS exigem execução dentro do Docker.
5. Não apagar volume PostgreSQL ou artefatos existentes como forma de reset.
6. Marcar como concluída apenas após evidência real, não apenas após editar o arquivo.
