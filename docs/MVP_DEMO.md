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
- **Mapa alto**, **Quadros à direita** e **Compacto** seguem os Modelos 1, 2 e 4 do guia de layout do cliente; os outros cinco têm design próprio.
- Encarte de localização do Brasil/UF nesses três modelos, baseado na malha IBGE 2025. O destaque de UF e o retângulo do imóvel são indicativos; o encarte não demarca limites cadastrais.

## Roteiro curto de demonstração

1. Abrir o editor local em `http://localhost:8000` e entrar com uma conta de demonstração já configurada no ambiente.
2. Selecionar um GeoJSON fictício de um polígono e conferir a pré-visualização.
3. Escolher um modelo — por exemplo, Mapa alto ou Quadros à direita — e processar.
4. Abrir o `mapa.pdf`, o `memorial.pdf` e o `resultado.json` no cartão de resultado.

Use somente arquivos fictícios nessa demonstração. Não inclua dados pessoais, arquivos de cliente nem credenciais em capturas ou materiais compartilhados.

## Limites importantes

- A entrada atual é GeoJSON com **um polígono**; KML, Shapefile, GeoPackage e comparação temporal não estão implementados.
- O memorial é preliminar, não é laudo, certificação nem documento legal definitivo.
- O Modelo 3 do guia (comparativo de dois anos) não está implementado: exige duas entradas.
- No Compacto e no Mapa alto, quando o imóvel alcançaria um quadro sobre o mapa, o mapa sai numa escala menor para o contorno ficar inteiro na área livre.
- A malha IBGE e o retângulo do encarte são referências visuais, não limites legais, cadastrais ou de propriedade.
- Satélite e camadas oficiais adicionais não estão ativos. O mapa-base de ruas é apenas para pré-visualização e depende da política do provedor.
- Os testes executados são técnicos e usam dados fictícios; não substituem validação de aceite do cliente.
- Fonte da geometria, marca "Gerado pelo GeoLume" e grade de coordenadas estão nos oito modelos:
  - **Padrão**, **Legenda lateral** e **Legenda inferior** trazem fonte da geometria, marca e grade de coordenadas;
  - **Mapa alto** traz fonte da geometria e marca no quadro Escala e metadados;
  - **Quadros à direita** traz fonte da geometria e marca no quadro Escala e metadados;
  - **Mapa largo** traz grade de coordenadas (latitude por dentro da borda esquerda, longitude por dentro do topo do mapa), e fonte da geometria e marca no rodapé do quadro Dados do imóvel;
  - **Moderno** traz grade de coordenadas (latitude por dentro da borda esquerda, longitude por dentro do topo do mapa) e fonte da geometria e marca no rodapé do quadro Tabela de vértices; a tabela sai inteira até 7 vértices e, acima disso, mostra 5 e avisa quantos foram exibidos, com a lista completa no memorial;
  - **Compacto** traz fonte da geometria e marca no quadro Metadados técnicos;
  - nesses três, os rótulos da grade ficam por dentro do mapa e a lista de vértices fica só no memorial.
- O estado verificado neste documento é **local**. Não significa que o sistema esteja publicado, instalado no ambiente do cliente, ou pronto para produção com dados reais.

## Evidência técnica desta versão

- Worker/PyQGIS: 1.934 aprovados e 2 ignorados (2026-12-29).
- Testes unitários da interface: 286 aprovados (2026-12-29).
- Testes E2E da interface: 311 aprovados, 11 ignorados e nenhuma falha, na suíte completa, em três partes (2026-12-29). Dois dos ignorados são o teste de acesso a jobs legados (computador e celular): o banco não tinha jobs legados, então essa regra não foi verificada nesta rodada.
- Integração com PostgreSQL real: 5 testes aprovados, com usuário/job temporários removidos ao final.
- Comparação com o guia do cliente e pendências de aceite: `signoff/2026-12-29-modelos-do-guia.md`.
- PDFs A4 reais dos modelos Mapa alto, Quadros à direita, Mapa largo e Compacto foram gerados com dados fictícios e inspecionados.

Os testes comprovam os cenários automatizados descritos; não são garantia de adequação profissional ou legal para um caso real.
