"""Barra de escala legível no mapa.pdf: números separados, em progressão a partir de 0, em todo imóvel e layout."""

import pytest

pytest.importorskip("qgis.core")

from qgis.core import QgsLayoutItemScaleBar  # noqa: E402

from geolume_worker.input_loader import load_input  # noqa: E402
from geolume_worker.layout import export_map_pdf, montar_mapa  # noqa: E402
from geolume_worker.prancha import LEGENDAS, Prancha  # noqa: E402
from geolume_worker.processing import process  # noqa: E402

from pdf_verif import MM, palavras  # noqa: E402

IMOVEIS = (
    "lote_simples.geojson", "lote_minusculo.geojson", "lote_boa_vista.geojson", "gleba_rural_exemplo.geojson",
    "imovel_alongado.geojson", "imovel_muitos_vertices.geojson", "poligono_30_longo.geojson",
)
FOLGA_MIN_MM = 1.0  # espaço em branco mínimo entre dois números vizinhos


def _numero(texto: str) -> float | None:
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        return None


@pytest.fixture(scope="module")
def resumos(qgis_app, fixtures_dir):
    return {nome: process(load_input(fixtures_dir / nome)) for nome in IMOVEIS}


@pytest.mark.parametrize("legenda", [v for v in LEGENDAS if v != "comparativo"])  # ele: test_comparativo.py
@pytest.mark.parametrize("imovel", IMOVEIS)
def test_numeros_da_escala_separados(qgis_app, resumos, tmp_path, imovel, legenda):
    summary, prancha = resumos[imovel], Prancha(legenda=legenda)
    projeto, layout = montar_mapa(summary, prancha=prancha)  # noqa: F841 — mantém o layout vivo
    [barra] = [i for i in layout.items() if isinstance(i, QgsLayoutItemScaleBar)]
    pos, tam = barra.positionWithUnits(), barra.sizeWithUnits()
    x0, y0 = (pos.x() - 3) * MM, (pos.y() - 1) * MM
    x1, y1 = (pos.x() + tam.width() + 3) * MM, (pos.y() + tam.height() + 1) * MM

    pdf = export_map_pdf(summary, tmp_path / "mapa.pdf", prancha=prancha)
    rotulos = sorted((p for p in palavras(pdf) if p.x0 >= x0 and p.x1 <= x1 and p.y0 >= y0 and p.y1 <= y1),
                     key=lambda p: p.x0)
    numeros = [p for p in rotulos if _numero(p.texto) is not None]
    valores = [_numero(p.texto) for p in numeros]

    assert len(valores) >= 3, f"{imovel}/{legenda}: rótulos da escala {[p.texto for p in rotulos]}"
    assert valores[0] == 0
    passo = valores[1]
    assert passo > 0 and all(abs(v - i * passo) < 1e-9 * max(1, passo) for i, v in enumerate(valores)), \
        f"{imovel}/{legenda}: números grudados ou fora de ordem {[p.texto for p in rotulos]}"
    for esquerda, direita in zip(numeros, numeros[1:]):
        folga = (direita.x0 - esquerda.x1) / MM
        assert folga >= FOLGA_MIN_MM, \
            f"{imovel}/{legenda}: '{esquerda.texto}' e '{direita.texto}' a {folga:.2f} mm"
