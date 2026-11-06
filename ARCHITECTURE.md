# GeoLume — Arquitetura atual

## Visão geral

```text
Navegador
   │ HTTP + cookie de sessão + CSRF
   ▼
FastAPI (api.py + worker/web)
   ├── valida autenticação, uploads e autorização
   ├── grava entrada em /saida/inputs
   ├── fluxo síncrono: geolume_worker.job.run_job()
   └── fluxo assíncrono: Redis → Celery → process_job()
                                      │
                                      ▼
                         sessão PyQGIS headless por processo
                                      │
                                      ▼
                    geometria → PDF mapa + PDF memorial + JSON

FastAPI/Celery ───────────────► PostgreSQL/PostGIS
FastAPI/Celery ◄────────────── Redis
```

## Componentes

### API e interface

- `worker/api.py`: FastAPI, autenticação, CSRF, limites de upload, jobs, downloads, camadas, foto de perfil e arquivos estáticos (`web_estatico.py`, com `Cache-Control: no-cache`).
- `worker/avatar.py`: validação e normalização da foto de perfil (PNG 256 px, guardada em `users.avatar_png`).
- `worker/web/`: HTML/CSS/JavaScript sem etapa de build.
- `worker/web/js/`: módulos de API, estado, mapa, camadas, polling, renderização, personalização da prancha e menu do perfil (`perfil.js`: foto e preferências de acessibilidade no `localStorage`).
- `worker/web/vendor/leaflet/`: Leaflet 1.9.4 local.

A API publica somente `127.0.0.1:8000` no Compose de desenvolvimento. `/health` é público; a documentação OpenAPI pública está desativada.

### Processamento geoespacial

- `geolume_worker/input_loader.py`: carrega e valida GeoJSON.
- `geolume_worker/geometry.py`: regras geométricas puras, UTM e tabela de vértices.
- `geolume_worker/processing.py`: processamento e resumo da parcela.
- `geolume_worker/qgis_session.py`: inicialização/finalização controlada do QGIS.
- `geolume_worker/job.py`: contrato do job, métricas e artefatos.
- `geolume_worker/layout.py`: mapa A4 paisagem.
- `geolume_worker/memorial.py`: memorial A4 retrato paginado.
- `geolume_worker/prancha.py`: validação de opções/logo e personalização da prancha.
- `geolume_worker/camadas.py`: catálogo de camadas e estilos.
- `geolume_worker/texto.py`: saneamento e preservação literal de texto.

### Execução assíncrona

`worker/celery_app.py` registra `geolume.process_job`. Redis transporta a tarefa e o resultado. PostgreSQL registra usuário, sessão e estado do job. O processo Celery mantém uma sessão QGIS aberta; `process_job()` usa essa sessão e atualiza o job para `started`, `completed` ou `failed`.

### Persistência e arquivos

- Volume PostgreSQL: `geolume-postgis`.
- `/saida/inputs/`: entradas de uploads assíncronos.
- `/saida/<job_id>/` e estruturas de jobs existentes: artefatos gerados.
- Artefatos públicos do job concluído: `mapa.pdf`, `memorial.pdf`, `resultado.json`.
- A API resolve e valida caminhos antes de servir arquivos; caminhos internos não são retornados ao cliente.

## Contrato de entrada atual

- GeoJSON com exatamente um polígono simples.
- EPSG:4326 ou EPSG:4674.
- Sem furos, sem múltiplas feições e sem múltiplas partes.
- Limite de 10 MB e até 5.000 vértices.
- Cobertura UTM SIRGAS 2000 suportada: fusos 17N–22N e 18S–25S.
- Upload assíncrono total: 12 MB, incluindo logo de até 2 MB.

## Contratos de saída

`resultado.json` inclui versão do esquema, identificação da entrada/job, propriedades, EPSG de saída, área, perímetro, vértices e métricas. O mapa é A4 paisagem; o memorial é A4 retrato, pode ser paginado e contém rodapé indicando que é preliminar.

## Segurança relevante

- Sessão opaca em cookie `HttpOnly`, `Secure`, `SameSite=Lax`; somente hash do token no banco.
- Senhas com hash scrypt e bloqueio após tentativas inválidas.
- Todo POST e DELETE exige `X-GeoLume-CSRF: 1` e validação de `Origin` quando presente.
- Jobs e artefatos respeitam usuário/tenant; inexistente e não autorizado respondem 404.
- Uploads são limitados antes e durante a leitura do multipart.
- Logos são validadas pelo conteúdo, normalizadas para PNG e recebem nome derivado do job.
- A foto de perfil é validada pelo conteúdo, regravada como PNG novo (sem metadados) e só acessível pelo próprio usuário (`/auth/me/avatar`).
- Arquivos são abertos com validações contra links simbólicos/hard links.

## Verificação por camada

| Camada | Verificação |
|---|---|
| Geometria pura | `docker compose run --rm worker` / pytest |
| PyQGIS e PDF | worker dentro do Docker + inspeção textual/visual |
| API/banco | stack `api redis postgis celery` + testes de integração |
| Frontend | `npm run test:unit` e `npm run test:e2e` em localhost |

## Limitações atuais

O fluxo é orientado a um polígono GeoJSON. KML/Shapefile, dados de clientes, autenticação expandida, concorrência maior, APIs comerciais de mapas/satélite e produção são etapas posteriores, não devem ser presumidos como implementados.

O MVP atual deve continuar sem dependência de APIs comerciais que gerem cobrança. OSM pode ser usado apenas dentro da política aplicável para pré-visualização; o `mapa.pdf` deve continuar gerado sem depender de rede ou de imagens externas não licenciadas. A integração de satélite, mapas comerciais e fontes oficiais remotas deve ser planejada depois de apoio/financiamento e de uma decisão documentada sobre licença, custo, cache e uso comercial.
