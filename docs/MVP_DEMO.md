# GeoLume — resumo do MVP para demonstração

## O que é

O GeoLume transforma um arquivo geográfico aceito em uma prancha cartográfica em PDF, um memorial descritivo preliminar e um arquivo JSON com os resultados técnicos. A operação é feita pelo navegador; o QGIS trabalha internamente no servidor.

## O que já funciona no MVP local

- Envio autenticado de um arquivo **GeoJSON** com um polígono simples.
- Validação do arquivo, do sistema de coordenadas e da geometria antes do processamento.
- Pré-visualização da geometria, acompanhamento do processamento e histórico dos trabalhos.
- Escolha entre nove modelos de prancha, com personalização de título, responsável, cores, estilo do polígono e logo.
- Geração de `mapa.pdf`, `memorial.pdf` preliminar e `resultado.json`.
- Rosa dos ventos em todos os modelos.
- **Comparativo de dois anos**: dois mapas de cobertura na mesma escala, a partir do limite do imóvel e de um GeoJSON por ano, com a propriedade `classe` em cada área.
- **Mapa alto**, **Quadros à direita** e **Compacto** seguem os Modelos 1, 2 e 4 do guia de layout do cliente, e o Comparativo segue o Modelo 3; os outros cinco têm design próprio.
- Encarte de localização do Brasil/UF nesses três modelos, baseado na malha IBGE 2025. O destaque de UF e o retângulo do imóvel são indicativos; o encarte não demarca limites cadastrais.

## Roteiro curto de demonstração

1. Abrir o editor local em `http://localhost:8000` e entrar com uma conta de demonstração já configurada no ambiente.
2. Selecionar um GeoJSON fictício de um polígono e conferir a pré-visualização.
3. Escolher um modelo — por exemplo, Mapa alto ou Quadros à direita — e processar.
4. Abrir o `mapa.pdf`, o `memorial.pdf` e o `resultado.json` no cartão de resultado.

Use somente arquivos fictícios nessa demonstração. Não inclua dados pessoais, arquivos de cliente nem credenciais em capturas ou materiais compartilhados.

## Limites importantes

- A entrada atual é GeoJSON com **um polígono** (no Comparativo, mais um GeoJSON por ano); KML, Shapefile e GeoPackage não estão implementados.
- O memorial é preliminar, não é laudo, certificação nem documento legal definitivo.
- O Comparativo é só visual: não calcula área por classe nem mudança. Aceita até 10 classes somando os dois anos, e o envio inteiro até 12 MB. As cores das classes não são a paleta oficial do MapBiomas.
- No Compacto e no Mapa alto, quando o imóvel alcançaria um quadro sobre o mapa, o mapa sai numa escala menor para o contorno ficar inteiro na área livre.
- A malha IBGE e o retângulo do encarte são referências visuais, não limites legais, cadastrais ou de propriedade.
- Satélite e camadas oficiais adicionais não estão ativos. O mapa-base de ruas é apenas para pré-visualização e depende da política do provedor.
- Os testes executados são técnicos e usam dados fictícios; não substituem validação de aceite do cliente.
- Fonte da geometria, marca "Gerado pelo GeoLume" e grade de coordenadas estão em todos os modelos:
  - **Padrão**, **Legenda lateral** e **Legenda inferior** trazem fonte da geometria, marca e grade de coordenadas;
  - **Mapa alto** traz fonte da geometria e marca no quadro Escala e metadados;
  - **Quadros à direita** traz fonte da geometria e marca no quadro Escala e metadados;
  - **Mapa largo** traz grade de coordenadas (latitude por dentro da borda esquerda, longitude por dentro do topo do mapa), e fonte da geometria e marca no rodapé do quadro Dados do imóvel;
  - **Moderno** traz grade de coordenadas (latitude por dentro da borda esquerda, longitude por dentro do topo do mapa) e fonte da geometria e marca no rodapé do quadro Tabela de vértices; a tabela sai inteira até 7 vértices e, acima disso, mostra 5 e avisa quantos foram exibidos, com a lista completa no memorial;
  - **Comparativo de dois anos** traz fonte e marca no quadro Metadados técnicos;
  - **Compacto** traz fonte da geometria e marca no quadro Metadados técnicos;
  - nos quatro modelos do guia, os rótulos da grade ficam por dentro do mapa e a lista de vértices fica só no memorial.
- O estado verificado neste documento é **local**. Não significa que o sistema esteja publicado, instalado no ambiente do cliente, ou pronto para produção com dados reais.

## Evidência técnica desta versão

- Worker/PyQGIS: 2.021 aprovados e 2 ignorados (2026-12-29).
- Testes unitários da interface: 305 aprovados (2026-12-29).
- Testes E2E da interface: 323 aprovados, 11 ignorados e nenhuma falha, na suíte completa, em três partes (2026-12-29). Dois dos ignorados são o teste de acesso a jobs legados (computador e celular): o banco não tinha jobs legados, então essa regra não foi verificada nesta rodada.
- Integração com PostgreSQL real: 5 testes aprovados, com usuário/job temporários removidos ao final.
- Comparação com o guia do cliente e pendências de aceite: `signoff/2026-12-29-modelos-do-guia.md`.
- PDFs A4 reais dos modelos Mapa alto, Quadros à direita, Mapa largo, Compacto e Comparativo foram gerados com dados fictícios e inspecionados.

Os testes comprovam os cenários automatizados descritos; não são garantia de adequação profissional ou legal para um caso real.
