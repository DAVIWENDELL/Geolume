"""Molduras da prancha: onde ficam mapa e quadros na folha, em mm. Só dados, sem QGIS.

O navegador desenha as miniaturas com as mesmas medidas (LAYOUTS em web/js/prancha.js);
tests/fixtures/molduras.json é conferido pelos testes dos dois lados.
"""

from dataclasses import dataclass

Caixa = tuple[float, float, float, float]  # x, y, largura, altura

PAISAGEM = (297, 210)
RETRATO = (210, 297)


@dataclass(frozen=True)
class Moldura:
    pagina: tuple[int, int]
    mapa: Caixa
    imovel: Caixa | None
    tecnico: Caixa | None
    legenda: Caixa | None
    orientacao: Caixa | None
    tabela: Caixa | None  # None: vértices só no memorial
    encarte: Caixa | None = None  # mapa regional indicativo, com fonte
    moderna: bool = False  # faixa colorida no título e quadros com fundo, sem contorno
    # Modelo do guia de layout do cliente que esta moldura segue (margem de 10 mm). Nesses modelos: encarte (com o
    # norte, se não houver orientacao), legenda (com os dados do imóvel ou a escala) e tecnico (metadados).
    guia: int | None = None
    # Comparativo: `mapa` é o quadro do ano inicial e `mapa_final`, do mesmo tamanho, o do ano final. Cada um tem em
    # cima a faixa do ano e embaixo o rodapé com a própria escala e a própria rosa dos ventos (inicial, final).
    mapa_final: Caixa | None = None
    anos: tuple[Caixa, Caixa] | None = None
    rodapes: tuple[Caixa, Caixa] | None = None


MOLDURAS = {
    # Modelo 2 do guia: mapa com 70% da largura útil e três módulos empilhados à direita.
    "quadros": Moldura(
        PAISAGEM, mapa=(10, 27, 194, 173), imovel=None, tecnico=(207, 139, 80, 61),
        legenda=(207, 86, 80, 50), orientacao=None, tabela=None, encarte=(207, 27, 80, 56), guia=2,
    ),
    "largo": Moldura(
        PAISAGEM, mapa=(8, 25, 281, 118), imovel=(8, 146, 58, 56), tecnico=(69, 146, 58, 33),
        legenda=(69, 182, 58, 20), orientacao=(130, 146, 48, 56), tabela=(181, 146, 108, 56),
    ),
    # Modelo 4 do guia: mapa em ~92% da área útil e módulos opacos nos cantos.
    "aberto": Moldura(
        PAISAGEM, mapa=(10, 27, 277, 173), imovel=None, tecnico=(16, 142, 84, 52),
        legenda=(203, 159, 78, 35), orientacao=None, tabela=None, encarte=(203, 33, 78, 50), guia=4,
    ),
    # Modelo 1 do guia: rodapé com 20% da altura útil em três colunas iguais; norte num canto do mapa.
    "retrato": Moldura(
        RETRATO, mapa=(10, 27, 190, 202), imovel=None, tecnico=(74.5, 232, 61, 55),
        legenda=(10, 232, 61, 55), orientacao=(16, 201, 22, 22), tabela=None, encarte=(139, 232, 61, 55), guia=1,
    ),
    "moderno": Moldura(
        PAISAGEM, mapa=(84, 28, 205, 174), imovel=(8, 28, 72, 40), tecnico=(8, 71, 72, 28),
        legenda=(8, 102, 72, 18), orientacao=(8, 123, 72, 30), tabela=(8, 156, 72, 46), moderna=True,
    ),
    # Modelo 3 do guia: dois quadros de ~35% da largura útil, de escala idêntica, e barra lateral única à direita.
    "comparativo": Moldura(
        PAISAGEM, mapa=(10, 34, 95.5, 148), imovel=None, tecnico=(207, 145, 80, 55),
        legenda=(207, 80, 80, 62), orientacao=None, tabela=None, encarte=(207, 27, 80, 50), guia=3,
        mapa_final=(108.5, 34, 95.5, 148), anos=((10, 27, 95.5, 7), (108.5, 27, 95.5, 7)),
        rodapes=((10, 182, 95.5, 18), (108.5, 182, 95.5, 18)),
    ),
}
