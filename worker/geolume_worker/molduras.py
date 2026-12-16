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
    imovel: Caixa
    tecnico: Caixa
    legenda: Caixa
    orientacao: Caixa
    tabela: Caixa | None  # None: vértices só no memorial
    moderna: bool = False  # faixa colorida no título e quadros com fundo, sem contorno


MOLDURAS = {
    "quadros": Moldura(
        PAISAGEM, mapa=(8, 25, 205, 177), imovel=(217, 25, 72, 40), tecnico=(217, 68, 72, 28),
        legenda=(217, 99, 72, 18), orientacao=(217, 120, 72, 30), tabela=(217, 153, 72, 49),
    ),
    "largo": Moldura(
        PAISAGEM, mapa=(8, 25, 281, 118), imovel=(8, 146, 58, 56), tecnico=(69, 146, 58, 33),
        legenda=(69, 182, 58, 20), orientacao=(130, 146, 48, 56), tabela=(181, 146, 108, 56),
    ),
    "aberto": Moldura(
        PAISAGEM, mapa=(8, 25, 281, 139), imovel=(8, 167, 86, 35), tecnico=(97, 167, 68, 35),
        legenda=(168, 167, 46, 35), orientacao=(217, 167, 72, 35), tabela=None,
    ),
    "retrato": Moldura(
        RETRATO, mapa=(8, 25, 194, 170), imovel=(8, 198, 64, 40), tecnico=(75, 198, 60, 40),
        legenda=(138, 241, 64, 48), orientacao=(138, 198, 64, 40), tabela=(8, 241, 127, 48),
    ),
    "moderno": Moldura(
        PAISAGEM, mapa=(84, 28, 205, 174), imovel=(8, 28, 72, 40), tecnico=(8, 71, 72, 28),
        legenda=(8, 102, 72, 18), orientacao=(8, 123, 72, 30), tabela=(8, 156, 72, 46), moderna=True,
    ),
}
