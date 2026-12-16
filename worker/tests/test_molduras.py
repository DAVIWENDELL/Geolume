"""Molduras novas do mapa.pdf: página, quadros sem sobreposição, conteúdo dentro do quadro e textos."""

import io
import itertools
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from geolume_worker.molduras import MOLDURAS

FIXTURE = Path(__file__).parent / "fixtures" / "molduras.json"
QUADROS = ("mapa", "imovel", "tecnico", "legenda", "orientacao", "tabela")


def test_fixture_compartilhada_com_o_navegador():
    assert json.loads(FIXTURE.read_text(encoding="utf-8")) == json.loads(json.dumps({k: asdict(m) for k, m in MOLDURAS.items()}))


@pytest.mark.parametrize("nome", MOLDURAS)
def test_quadros_na_margem_e_sem_sobreposicao(nome):
    moldura = MOLDURAS[nome]
    caixas = [c for c in (getattr(moldura, q) for q in QUADROS) if c]
    for x, y, w, h in caixas:
        assert x >= 5 and y >= 24 and x + w <= moldura.pagina[0] - 5 and y + h <= moldura.pagina[1] - 5
    for a, b in itertools.combinations(caixas, 2):
        assert a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1], (a, b)


CASOS = list(itertools.product(MOLDURAS, (False, True), (6, 30)))


@pytest.mark.parametrize("nome, cheio, n", CASOS)
def test_pdf_da_moldura(qgis_app, tmp_path, nome, cheio, n):
    from PIL import Image
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture, QgsLayoutItemScaleBar

    import pdf_verif
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import export_map_pdf, montar_mapa
    from geolume_worker.prancha import Prancha, normalizar_logo
    from geolume_worker.processing import process

    moldura = MOLDURAS[nome]
    longo = ("Fazenda Santa Maria " * 10)[:100]
    valor = "W" * 300 if cheio else "Sítio Boa Vista"
    propriedades = {"nome_imovel": valor, "proprietario": valor, "municipio": "Brasília", "uf": "DF", "matricula": "M-1",
                    "tipo": "Gleba rural"}
    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", n, propriedades)))
    prancha = Prancha(projeto=longo if cheio else "Sol", responsavel=longo if cheio else "Ana", legenda=nome, logo=cheio)
    logo = None
    if cheio:
        buffer = io.BytesIO()
        Image.new("RGB", (400, 100), (20, 90, 160)).save(buffer, "PNG")
        logo = tmp_path / "logo.png"
        normalizar_logo(buffer.getvalue(), logo)

    projeto, layout = montar_mapa(summary, prancha=prancha, logo=logo)  # noqa: F841 — o projeto vive com o layout
    tamanho = layout.pageCollection().page(0).pageSize()
    assert (round(tamanho.width()), round(tamanho.height())) == moldura.pagina
    quadros = [c for c in (getattr(moldura, q) for q in QUADROS[1:]) if c]
    for item in layout.items():
        if not isinstance(item, (QgsLayoutItemLabel, QgsLayoutItemPicture, QgsLayoutItemScaleBar)):
            continue
        pos, tam = item.positionWithUnits(), item.sizeWithUnits()
        x0, y0, x1, y1 = pos.x(), pos.y(), pos.x() + tam.width(), pos.y() + tam.height()
        if y0 < 24:  # cabeçalho
            assert x1 <= moldura.pagina[0] - 5 and y1 <= moldura.mapa[1], (x0, y0, x1, y1)
            continue
        assert any(x <= x0 and y <= y0 and x1 <= x + w and y1 <= y + h for x, y, w, h in quadros), \
            (type(item).__name__, getattr(item, "currentText", str)(), (x0, y0, x1, y1))

    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha, logo=logo)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.sobrepostas(pdf) == []
    texto = " ".join(pdf_verif.texto(pdf).split())
    for esperado in ("Dados do imóvel", "Dados técnicos", "Legenda", "Limite do imóvel", "Escala 1:", "Mapa de Localização",
                     f"Vértices: {n}", f"{summary.area_ha:.4f} ha"):
        assert esperado in texto, esperado
    assert ("Tabela de vértices" in texto) == (moldura.tabela is not None)
    if moldura.tabela and n == 30:
        assert "de 30 vértices. Demais" in texto


def test_escala_numerica_e_a_do_mapa(qgis_app, tmp_path):
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemMap

    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6)))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda="retrato"))  # noqa: F841
    [mapa] = [i for i in layout.items() if isinstance(i, QgsLayoutItemMap)]
    [rotulo] = [i.currentText() for i in layout.items() if isinstance(i, QgsLayoutItemLabel) and i.currentText().startswith("Escala 1:")]
    medida = mapa.extent().width() / (mapa.sizeWithUnits().width() / 1000)  # metros no terreno por metro no papel
    assert int(rotulo[9:].replace(".", "")) == pytest.approx(medida, rel=0.002)
