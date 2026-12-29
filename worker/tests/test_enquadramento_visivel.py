"""Enquadramento só na área visível: nenhum trecho do contorno do imóvel fica sob os módulos opacos do Compacto.
Polígonos fictícios, perto de Brasília."""

import json
import math
import subprocess

import pytest

pytest.importorskip("qgis.core")

from geolume_worker.geometry import denominador_legivel  # noqa: E402
from geolume_worker.input_loader import load_input  # noqa: E402
from geolume_worker.layout import export_map_pdf, montar_mapa  # noqa: E402
from geolume_worker.molduras import MOLDURAS  # noqa: E402
from geolume_worker.prancha import Prancha  # noqa: E402
from geolume_worker.processing import process  # noqa: E402

LON0, LAT0 = -47.90, -15.80
_KX, _KY = 1 / (111320 * math.cos(math.radians(LAT0))), 1 / 110574  # graus por metro
_W = 12  # largura das faixas diagonais, m
POLIGONOS = {  # vértices em metros a partir de (LON0, LAT0)
    "quadrado": [(0, 0), (140, 0), (140, 140), (0, 140)],
    "diagonal_descendo": [(0, 140), (_W, 140 + _W), (140 + _W, _W), (140, 0)],  # ponta de baixo à direita
    "diagonal_subindo": [(0, 0), (140, 140), (140 - _W, 140 + _W), (-_W, _W)],  # ponta de baixo à esquerda
    "faixa_larga": [(0, 0), (600, 0), (600, 40), (0, 40)],  # baixa: fica no meio do mapa
}
# Compacto: módulos em três cantos do mapa; Mapa alto: norte num canto; Quadros: nada sobre o mapa.
CAIXAS_OPACAS = {"aberto": ("encarte", "tecnico", "legenda"), "retrato": ("orientacao",), "quadros": ()}
# Casos que, no mapa inteiro, ficariam sob uma caixa ou a menos de 2 mm dela; os demais são controles.
COBERTOS = {("aberto", "quadrado"), ("aberto", "diagonal_descendo"), ("aberto", "diagonal_subindo"),
            ("retrato", "quadrado"), ("retrato", "diagonal_subindo")}
CASOS = [(legenda, nome) for legenda in CAIXAS_OPACAS for nome in POLIGONOS]


def _summary(tmp_path, nome):
    anel = [[LON0 + x * _KX, LAT0 + y * _KY] for x, y in POLIGONOS[nome]]
    anel.append(anel[0])
    arquivo = tmp_path / f"{nome}.geojson"
    arquivo.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [anel]}}]}))
    return process(load_input(arquivo))


def _mapa_principal(layout):
    from qgis.core import QgsLayoutItemMap

    return max((i for i in layout.items() if isinstance(i, QgsLayoutItemMap)), key=lambda i: i.sizeWithUnits().width())


def _contorno_na_folha(mapa, summary, passo=0.25):
    """Pontos do contorno, a cada `passo` mm, em mm da folha."""
    x0, y0 = mapa.positionWithUnits().x(), mapa.positionWithUnits().y()
    largura, altura = mapa.sizeWithUnits().width(), mapa.sizeWithUnits().height()
    e = mapa.extent()
    anel = [(x0 + (v.x() - e.xMinimum()) / e.width() * largura, y0 + (e.yMaximum() - v.y()) / e.height() * altura)
            for v in summary.geometry_utm.vertices()]
    pontos = []
    for a, b in zip(anel, anel[1:]):
        n = max(2, int(math.dist(a, b) / passo))
        pontos += [(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(n)]
    return pontos


def _escala_na_moldura_inteira(mapa, summary):
    """Escala do enquadramento pelo retângulo inteiro do mapa (o critério dos originais e das demais molduras)."""
    from qgis.core import QgsLayoutItemMap

    teste = QgsLayoutItemMap(mapa.layout())
    teste.attemptResize(mapa.sizeWithUnits())
    teste.setCrs(mapa.crs())
    extent = summary.geometry_utm.boundingBox()
    extent.scale(1.2)
    teste.zoomToExtent(extent)
    return denominador_legivel(teste.scale())


@pytest.mark.parametrize(("legenda", "nome"), CASOS)
def test_contorno_inteiro_fora_das_caixas_opacas(qgis_app, tmp_path, legenda, nome):
    """Nenhum ponto do contorno cai sob uma caixa opaca, e todo ele aparece com tinta no PDF a 300 dpi."""
    from PIL import Image

    summary = _summary(tmp_path, nome)
    prancha = Prancha(legenda=legenda)
    projeto, layout = montar_mapa(summary, prancha=prancha)  # noqa: F841
    pontos = _contorno_na_folha(_mapa_principal(layout), summary)
    moldura = MOLDURAS[legenda]
    caixas = [getattr(moldura, c) for c in CAIXAS_OPACAS[legenda]]
    sob = [(round(x, 1), round(y, 1)) for x, y in pontos
           if any(cx <= x <= cx + cw and cy <= y <= cy + ch for cx, cy, cw, ch in caixas)]
    assert sob == [], f"{len(sob)} de {len(pontos)} pontos sob caixas opacas, ex.: {sob[:5]}"

    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha)
    dpi = 300
    px = dpi / 25.4
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", str(pdf), str(tmp_path / "pagina")], check=True)
    imagem = Image.open(tmp_path / "pagina.png").convert("RGB").load()

    def tinta(x, y, raio=3):  # contorno vermelho num raio de ~0,25 mm
        cx, cy = int(x * px), int(y * px)
        return any((lambda p: p[0] > 150 and p[1] < 90 and p[2] < 90)(imagem[i, j])
                   for i in range(cx - raio, cx + raio + 1) for j in range(cy - raio, cy + raio + 1))

    sem_tinta = [(round(x, 1), round(y, 1)) for x, y in pontos if not tinta(x, y)]
    assert sem_tinta == [], f"{len(sem_tinta)} de {len(pontos)} pontos sem contorno no PDF, ex.: {sem_tinta[:5]}"


@pytest.mark.parametrize(("legenda", "nome"), [
    *[c for c in CASOS if c not in COBERTOS],
    ("largo", "quadrado"), ("moderno", "quadrado"),
])
def test_escala_so_muda_quando_o_contorno_ficaria_coberto(qgis_app, tmp_path, legenda, nome):
    """Controles e molduras sem caixa sobre o mapa: a escala continua a do enquadramento no mapa inteiro."""
    summary = _summary(tmp_path, nome)
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda=legenda))  # noqa: F841
    mapa = _mapa_principal(layout)
    assert round(mapa.scale()) == _escala_na_moldura_inteira(mapa, summary)


@pytest.mark.parametrize(("legenda", "nome"), sorted(COBERTOS))
def test_escala_reduzida_so_o_necessario_e_legivel(qgis_app, tmp_path, legenda, nome):
    """Quando o contorno ficaria coberto, a escala diminui (denominador maior), continua com 2 dígitos significativos
    e a redução é limitada: o imóvel cabe na maior área livre do mapa, com a mesma folga de 10% de cada lado."""
    summary = _summary(tmp_path, nome)
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda=legenda))  # noqa: F841
    mapa = _mapa_principal(layout)
    inteira = _escala_na_moldura_inteira(mapa, summary)
    escala = round(mapa.scale())
    assert escala > inteira
    assert escala == denominador_legivel(escala)
    assert escala <= 2 * inteira, (escala, inteira)
