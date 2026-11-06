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
- [x] Personalização opcional da prancha com cores, logo e três layouts.
- [x] Catálogo de camadas servido por `GET /camadas`, estilos do polígono (Padrão, Técnico, Preto e branco) e opacidade do preenchimento iguais na pré-visualização e no `mapa.pdf` (verificação final em 2026-10-01: suítes completas verdes, PDFs reais inspecionados, geração em container sem rede).
- [x] Tela principal reorganizada para o fluxo de cliente: arquivo e configuração à esquerda, mapa e resultado à direita, histórico compacto abaixo; desktop e mobile verificados pelo Playwright.
- [x] Botão Processar mantido alcançável com a prancha aberta, removendo o sticky da coluna de fluxo e cobrindo o comportamento com E2E.
- [x] Varredura final de UX da tela principal (2026-10-01): amostra da legenda segue o estilo do polígono, alvos de 44 px em tablet e celular, histórico mobile sem links no cartão e falha sem código interno; cobertos por unitário e E2E.
- [x] Pré-visualização e resultado fixos (sticky) no desktop enquanto o fluxo rola; tablet e celular sem mudança; coberto por E2E (2026-10-12, branch `feature/frontend-design-miller`, aguardando revisão).
- [x] Responsividade: coluna fixa deixou de cortar o resultado em notebooks (fixa no fim quando é mais alta que a tela, sem rolagem interna) e zoom do mapa com 44 px no toque; E2E em 1024×768, 1280×720, 1366×768 e 1536×864 e varredura em Chrome, Firefox e WebKit (2026-10-19, mesma branch, aguardando revisão).
- [x] Barra do topo fixa ao rolar em todos os tamanhos, sem esconder a coluna fixa nem o foco do teclado; E2E em 5 tamanhos e teste de foco (2026-10-19, mesma branch, aguardando revisão).
- [ ] Backend: o cookie de sessão `Secure` não é enviado pelo WebKit/Safari em `http://localhost`, então o login não funciona no Safari durante o desenvolvimento local (em produção com HTTPS funciona). Avaliar se vale ajustar só para desenvolvimento.
- [x] Histórico movido para a coluna do fluxo, abaixo de "Confira e processe", em cartões, resumido em 5 itens com "Ver mais"/"Ver menos", sem mudar a API; unitário e E2E (2026-10-12, mesma branch, aguardando revisão).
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

- [ ] Melhorar acessibilidade e UX pendentes sem alterar o contrato de jobs.
- [x] Menu do perfil: foto de perfil no servidor (`/auth/me/avatar`) e acessibilidade (tamanho do texto, alto contraste, foco visível), com testes de API, unidade e E2E.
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
