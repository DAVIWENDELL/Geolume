# GeoLume — resumo do MVP para demonstração

## O que é

O GeoLume transforma um arquivo geográfico aceito em uma prancha cartográfica em PDF, um memorial descritivo preliminar e um arquivo JSON com os resultados técnicos. A operação é feita pelo navegador; o QGIS trabalha internamente no servidor.

## O que já funciona no MVP local

- Envio autenticado de um arquivo **GeoJSON** com um polígono simples.
- Validação do arquivo, do sistema de coordenadas e da geometria antes do processamento.
- Pré-visualização da geometria, acompanhamento do processamento e histórico dos trabalhos.
- Escolha entre oito modelos de prancha, com personalização de título, responsável, cores, estilo do polígono e logo.
- Geração de `mapa.pdf`, `memorial.pdf` preliminar e `resultado.json`.
- Rosa dos ventos nos oito modelos.
- Encarte de localização do Brasil/UF nos modelos **Mapa alto** e **Quadros à direita**, baseado na malha IBGE 2025. O destaque de UF e o ponto do imóvel são indicativos; o encarte não demarca limites cadastrais.

## Roteiro curto de demonstração

1. Abrir o editor local em `http://localhost:8000` e entrar com uma conta de demonstração já configurada no ambiente.
2. Selecionar um GeoJSON fictício de um polígono e conferir a pré-visualização.
3. Escolher um modelo — por exemplo, Mapa alto ou Quadros à direita — e processar.
4. Abrir o `mapa.pdf`, o `memorial.pdf` e o `resultado.json` no cartão de resultado.

Use somente arquivos fictícios nessa demonstração. Não inclua dados pessoais, arquivos de cliente nem credenciais em capturas ou materiais compartilhados.

## Limites importantes

- A entrada atual é GeoJSON com **um polígono**; KML, Shapefile, GeoPackage e comparação temporal não estão implementados.
- O memorial é preliminar, não é laudo, certificação nem documento legal definitivo.
- No Compacto e em Quadros à direita, quando o imóvel alcançaria os módulos ou o encarte, o mapa sai numa escala menor para o contorno ficar inteiro na área livre.
- A malha IBGE e o ponto do encarte são referências visuais, não limites legais, cadastrais ou de propriedade.
- Satélite e camadas oficiais adicionais não estão ativos. O mapa-base de ruas é apenas para pré-visualização e depende da política do provedor.
- Os testes executados são técnicos e usam dados fictícios; não substituem validação de aceite do cliente.
- Fonte da geometria, marca "Gerado pelo GeoLume" e grade de coordenadas não estão em todos os modelos:
  - **Padrão**, **Legenda lateral** e **Legenda inferior** trazem fonte da geometria, marca e grade de coordenadas;
  - **Mapa alto** traz fonte da geometria e marca (no quadro Dados técnicos) e grade de coordenadas (latitude por dentro da borda esquerda do mapa, longitude abaixo dele);
  - **Quadros à direita** traz grade de coordenadas (latitude por dentro da borda esquerda, longitude por dentro do topo do mapa) e fonte da geometria e marca no rodapé do quadro Tabela de vértices; para caberem, a prancha mostra até 6 vértices e avisa quantos foram exibidos, e a lista completa fica no memorial;
  - **Mapa largo** traz grade de coordenadas (latitude por dentro da borda esquerda, longitude por dentro do topo do mapa), mas sai sem fonte da geometria e sem marca;
  - **Moderno** traz grade de coordenadas (latitude por dentro da borda esquerda, longitude por dentro do topo do mapa) e fonte da geometria e marca no rodapé do quadro Tabela de vértices; a tabela sai inteira até 7 vértices e, acima disso, mostra 5 e avisa quantos foram exibidos, com a lista completa no memorial;
  - **Compacto** sai sem fonte da geometria, sem marca e sem grade.
- O estado verificado neste documento é **local**. Não significa que o sistema esteja publicado, instalado no ambiente do cliente, ou pronto para produção com dados reais.

## Evidência técnica desta versão

- Worker/PyQGIS: 1.846 testes aprovados e 2 ignorados.
- Testes unitários da interface: 280 aprovados.
- Testes E2E da interface: 303 aprovados e 11 ignorados.
- Integração com PostgreSQL real: 5 testes aprovados, com usuário/job temporários removidos ao final.
- PDFs A4 reais dos modelos Mapa alto e Quadros à direita foram gerados com dados fictícios e inspecionados.

Os testes comprovam os cenários automatizados descritos; não são garantia de adequação profissional ou legal para um caso real.
