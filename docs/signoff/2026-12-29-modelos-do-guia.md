# Aceite dos modelos do guia do cliente — 2026-12-29

Verificação técnica, com dados fictícios e em ambiente local. **O aceite do cliente ainda não foi dado.** Base da
verificação: `a7715e3` mais as mudanças descritas aqui.

## Escopo (decisão do usuário, 2026-12-29)

Os quatro modelos que correspondem ao guia devem ser fiéis a ele; os outros quatro podem manter design próprio.
Referência: `modelos-layout-cartografico-atlas.pdf` (6 páginas, arquivo do cliente, fora do repositório).

Três dos oito modelos já existentes tinham correspondente. O Modelo 3 foi implementado depois, no mesmo dia, como nono modelo:

| Guia | GeoLume | Situação |
|---|---|---|
| 1. Retrato, rodapé em três colunas | Mapa alto (`retrato`) | Aprovado na verificação técnica |
| 2. Barra lateral modular | Quadros à direita (`quadros`) | Aprovado na verificação técnica |
| 3. Multiquadro, comparativo temporal | Comparativo de dois anos (`comparativo`) | Aprovado na verificação técnica |
| 4. Módulos sobrepostos | Compacto (`aberto`) | Aprovado na verificação técnica |

Padrão, Legenda lateral, Legenda inferior, Mapa largo e Moderno têm design próprio e não mudaram.

## Comparação guia × prévia × PDF

A prévia é esquemática: mostra posição e título dos quadros; o conteúdo sai no PDF.

| Exigência do guia | Antes | Agora | Prévia |
|---|---|---|---|
| Todos: margem ≥ 10 mm | 6 a 8 mm | 10 mm | mesmas medidas |
| Todos: grade com coordenadas na borda | Compacto sem grade | nos três | não mostra a grade |
| Todos: retângulo vermelho no encarte | ponto ou anel; Compacto sem encarte | retângulo vazado nos três | só a posição do encarte |
| 1: título 5%, mapa 75%, rodapé 20% em três colunas iguais | colunas de 62 mm, mapa menor | 14, 202 e 55 mm de 277 úteis (5%, 73%, 20%); colunas de 61 mm | mesmas medidas |
| 1: legenda, escala e metadados, encarte; norte no canto inferior esquerdo do mapa | norte e escala no quadro da legenda | como no guia | igual, norte como "N" |
| 2: mapa com 70% da largura e altura toda | mapa curto, tabela embaixo | 194 de 277 mm (70%) | mesmas medidas |
| 2: três módulos (encarte e norte; legenda; escala, coordenadas e fontes) | cinco quadros | três | igual |
| 3: dois quadros lado a lado, com proporções e escalas idênticas | não existia | dois mapas de 95,5 × 148 mm, mesma escala e enquadramento | mesmas medidas; os mapas se movem juntos |
| 3: escala gráfica e norte em cada quadro | não existia | embaixo de cada mapa | só a posição |
| 3: barra lateral com legenda dos dois anos, encarte e metadados | não existia | como no guia | igual; as classes aparecem abaixo da folha |
| 4: mapa até 92% da folha | módulos numa faixa inferior | 173 de 190 mm úteis de altura (91%) | mesmas medidas |
| 4: encarte e norte no alto à direita; metadados embaixo à esquerda; legenda e escala embaixo à direita | quatro quadros embaixo | como no guia | igual |

## Adaptações para o aceite do cliente

- Os rótulos da grade mantêm os segundos. O guia pede graus e minutos, mas na escala de um imóvel todos ficariam iguais.
- A logo do cliente fica na faixa do título, e não no módulo inferior do Modelo 2.
- A faixa do título é clara; nas figuras do guia ela é escura.
- O encarte mostra o Brasil com a UF realçada, não o contorno de uma só UF.
- Quadros à direita perdeu a tabela de vértices; a lista completa está no `memorial.pdf`.
- Textos longos terminam em reticências no mapa e saem inteiros no memorial.

Do Modelo 3:

- Os metadados não citam o MapBiomas como fonte, porque os arquivos são do usuário; dizem "arquivos fornecidos pelo usuário". O IBGE é citado no encarte.
- As cores das classes são próximas às do MapBiomas, não a paleta oficial.
- A comparação é só visual, sem números de mudança, por decisão do usuário.

## Evidência

As linhas de PDFs dos modelos 1, 2 e 4 e dos cinco fora do escopo são da verificação anterior ao Modelo 3; os totais das suítes são
os da versão com ele.


| Verificação | Resultado |
|---|---|
| Suíte do worker (Docker), em três partes | 2.021 aprovados e 2 ignorados |
| Unitários da interface | 305 aprovados |
| E2E completo, desktop e celular, em três pilhas locais isoladas | 323 aprovados, 11 ignorados e nenhuma falha |
| PDFs dos cinco modelos fora do escopo (6 e 30 vértices, gleba) | 15 de 15 iguais pixel a pixel aos de antes, a 80 dpi |
| PDFs dos três modelos | inspecionados com 30 vértices ou gleba; também com textos longos e logo |
| Oito modelos anteriores depois do Modelo 3 | 24 de 24 PDFs iguais aos de antes |
| PDF do Comparativo | inspecionado com 5 classes, e com 10 classes de nome longo, textos longos e logo |
| Prévia no Chrome (DevTools), desktop | medidas iguais às do PDF, polígono fora dos quadros, console sem erros |

Dois defeitos achados na verificação e corrigidos nesta fatia:

- uma cruz da grade riscava o rótulo de latitude no Mapa alto;
- na prévia, carregar outro arquivo com o mapa já aberto podia deixar o polígono fora da vista, em qualquer modelo.

Dois dos testes E2E ignorados são o de acesso a jobs legados (computador e celular), que exige um job legado no banco; essa
regra não foi verificada nesta rodada.

## Pendente

1. Aceite do cliente para os Modelos 1, 2, 3 e 4, com as adaptações acima.
