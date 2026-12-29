"""Molduras novas do mapa.pdf: margens, quadros informativos sem colisão entre si, conteúdo e textos."""

import io
import itertools
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from geolume_worker.molduras import MOLDURAS

FIXTURE = Path(__file__).parent / "fixtures" / "molduras.json"
QUADROS = ("mapa", "imovel", "tecnico", "legenda", "orientacao", "tabela", "encarte", "mapa_final")
# O Comparativo exige os dois períodos: o PDF dele é conferido em test_comparativo.py.
UM_MAPA = tuple(nome for nome, m in MOLDURAS.items() if not m.mapa_final)


def test_fixture_compartilhada_com_o_navegador():
    assert json.loads(FIXTURE.read_text(encoding="utf-8")) == json.loads(json.dumps({k: asdict(m) for k, m in MOLDURAS.items()}))


@pytest.mark.parametrize("nome", MOLDURAS)
def test_quadros_na_margem_e_sem_sobreposicao(nome):
    moldura = MOLDURAS[nome]
    caixas = [c for c in (*(getattr(moldura, q) for q in QUADROS), *(moldura.anos or ()), *(moldura.rodapes or ())) if c]
    for x, y, w, h in caixas:
        assert x >= 5 and y >= 24 and x + w <= moldura.pagina[0] - 5 and y + h <= moldura.pagina[1] - 5
    for a, b in itertools.combinations(caixas, 2):
        sobre_o_mapa = {"aberto": (moldura.encarte, moldura.legenda, moldura.tecnico), "retrato": (moldura.orientacao,)}
        if a == moldura.mapa and b in sobre_o_mapa.get(nome, ()):
            continue  # sobreposição do guia: módulos do Compacto e norte do Mapa alto
        assert a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1], (a, b)


# Modelos do guia do cliente com um mapa: Mapa alto = Modelo 1, Quadros à direita = Modelo 2, Compacto = Modelo 4.
GUIA = {"retrato": 1, "quadros": 2, "aberto": 4}


def test_so_os_modelos_do_guia_sao_marcados():
    assert {nome: m.guia for nome, m in MOLDURAS.items() if m.guia} == {**GUIA, "comparativo": 3}


@pytest.mark.parametrize("nome", (*GUIA, "comparativo"))
def test_modelos_do_guia_respeitam_a_margem_de_10_mm(nome):
    m = MOLDURAS[nome]
    for x, y, w, h in (c for c in (getattr(m, q) for q in QUADROS) if c):
        assert x >= 10 and y >= 10 and x + w <= m.pagina[0] - 10 and y + h <= m.pagina[1] - 10
    assert m.tabela is None  # o guia não tem tabela na prancha: a lista fica no memorial


def test_modelo_2_tem_mapa_de_70_por_cento_e_tres_modulos_empilhados():
    m = MOLDURAS["quadros"]
    util = m.pagina[0] - 20
    assert m.mapa[2] / util == pytest.approx(0.70, abs=0.01)
    assert m.encarte[2] / util == pytest.approx(0.30, abs=0.015)
    coluna = [m.encarte, m.legenda, m.tecnico]  # de cima para baixo: encarte e norte, legenda, escala e metadados
    assert {(c[0], c[2]) for c in coluna} == {(m.encarte[0], m.encarte[2])}
    assert coluna[0][0] > m.mapa[0] + m.mapa[2]
    assert coluna[0][1] == m.mapa[1]
    assert coluna[-1][1] + coluna[-1][3] == m.mapa[1] + m.mapa[3]
    assert {b[1] - (a[1] + a[3]) for a, b in itertools.pairwise(coluna)} == {3}
    assert m.imovel is None and m.orientacao is None


def test_modelo_1_tem_mapa_de_75_por_cento_e_rodape_de_20_em_tres_colunas_iguais():
    m = MOLDURAS["retrato"]
    util = m.pagina[1] - 20
    assert m.mapa[3] / util == pytest.approx(0.75, abs=0.03)  # os vãos entre os blocos saem do mapa
    colunas = [m.legenda, m.tecnico, m.encarte]  # legenda, escala e metadados, encarte
    assert colunas[0][3] / util == pytest.approx(0.20, abs=0.01)
    assert len({(c[1], c[2], c[3]) for c in colunas}) == 1
    vaos = [b[0] - (a[0] + a[2]) for a, b in itertools.pairwise(colunas)]
    assert vaos[0] == vaos[1] >= 3
    assert colunas[0][0] == m.mapa[0] and colunas[-1][0] + colunas[-1][2] == m.mapa[0] + m.mapa[2]
    x, y, w, h = m.orientacao  # norte: canto inferior esquerdo, dentro do mapa
    assert m.mapa[0] < x and x + w < m.pagina[0] / 2 and y > m.mapa[1] + m.mapa[3] / 2 and y + h < m.mapa[1] + m.mapa[3]


def test_modelo_4_cobre_a_prancha_e_poe_os_modulos_nos_cantos():
    m = MOLDURAS["aberto"]
    x, y, w, h = m.mapa
    assert w * h / ((m.pagina[0] - 20) * (m.pagina[1] - 20)) == pytest.approx(0.92, abs=0.015)
    meio_x, meio_y = x + w / 2, y + h / 2
    for cx, cy, cw, ch in (m.encarte, m.legenda, m.tecnico):
        assert x < cx and cx + cw < x + w and y < cy and cy + ch < y + h
    assert m.encarte[0] > meio_x and m.encarte[1] + m.encarte[3] < meio_y  # superior direita
    assert m.tecnico[0] + m.tecnico[2] < meio_x and m.tecnico[1] > meio_y  # inferior esquerda
    assert m.legenda[0] > meio_x and m.legenda[1] > meio_y  # inferior direita
    assert m.imovel is None and m.orientacao is None


CASOS = list(itertools.product(UM_MAPA, (False, True), (6, 30)))


@pytest.mark.parametrize("nome", ("nenhuma", "lateral", "inferior", *UM_MAPA))
def test_titulo_centralizado_em_faixa_em_todos_os_modelos(qgis_app, tmp_path, nome):
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemShape
    from qgis.PyQt.QtCore import Qt

    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6)))
    proyecto, layout = montar_mapa(summary, prancha=Prancha(projeto="mapa de localização", legenda=nome))
    titulos = [i for i in layout.items() if isinstance(i, QgsLayoutItemLabel) and i.id() == "Título da prancha"]
    faixas = [i for i in layout.items() if isinstance(i, QgsLayoutItemLabel) and i.id() == "Faixa do título"]

    assert len(titulos) == 1
    assert len(faixas) == 1
    titulo = titulos[0]
    assert titulo.currentText() == "MAPA DE LOCALIZAÇÃO"
    assert titulo.hAlign() == Qt.AlignHCenter
    assert titulo.textFormat().font().bold()
    largura_pagina = layout.pageCollection().page(0).sizeWithUnits().width()
    assert abs(titulo.positionWithUnits().x() + titulo.sizeWithUnits().width() / 2 - largura_pagina / 2) < 0.1


@pytest.mark.parametrize("com_logo", (False, True))
@pytest.mark.parametrize("nome", ("nenhuma", "lateral", "inferior", *UM_MAPA))
def test_responsavel_tecnico_centralizado_sob_o_titulo(qgis_app, tmp_path, nome, com_logo):
    """Mede o texto no PDF, não a caixa do rótulo: o centro da linha coincide com o centro da folha, como o título."""
    from PIL import Image

    import pdf_verif
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import export_map_pdf
    from geolume_worker.prancha import Prancha, normalizar_logo
    from geolume_worker.processing import process

    logo = None
    if com_logo:
        buffer = io.BytesIO()
        Image.new("RGB", (400, 100), (20, 90, 160)).save(buffer, "PNG")
        logo = tmp_path / "logo.png"
        normalizar_logo(buffer.getvalue(), logo)
    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6)))
    prancha = Prancha(projeto="Loteamento Sol", responsavel="Eng. Ana Souza", legenda=nome, logo=com_logo)
    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha, logo=logo)

    mm = 25.4 / 72
    linha = [p for p in pdf_verif.palavras(pdf) if 16.5 <= p.y0 * mm < 23]  # segunda linha da faixa do título
    assert len(linha) == 5, linha  # Responsável técnico: Eng. Ana Souza
    centro = (min(p.x0 for p in linha) + max(p.x1 for p in linha)) / 2 * mm
    largura_pagina = MOLDURAS[nome].pagina[0] if nome in MOLDURAS else 297  # originais: A4 paisagem
    assert centro == pytest.approx(largura_pagina / 2, abs=0.5)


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
    titulos = ("Metadados técnicos",) if nome == "aberto" else ("Dados do imóvel", "Dados técnicos")
    for esperado in (*titulos, "Legenda", "Limite do imóvel", "Escala 1:",
                     f"Vértices: {n}", f"{summary.area_ha:.4f} ha", "MAPA DE LOCALIZAÇÃO"):
        assert esperado in texto, esperado
    assert ("Tabela de vértices" in texto) == (moldura.tabela is not None)
    if moldura.tabela and n == 30:
        assert "de 30 vértices. Demais" in texto


@pytest.mark.parametrize("nome", UM_MAPA)
def test_rosa_dos_ventos_presente_nas_molduras(qgis_app, tmp_path, nome):
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture

    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import ROSA_DOS_VENTOS, montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6)))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda=nome))  # noqa: F841

    rosas = [item for item in layout.items() if isinstance(item, QgsLayoutItemPicture)
             and item.picturePath() == str(ROSA_DOS_VENTOS)]
    assert len(rosas) == 1
    rotulos = {item.currentText() for item in layout.items() if isinstance(item, QgsLayoutItemLabel)}
    assert {"N", "S", "L", "O"} <= rotulos


def test_encarte_retrato_atribui_fonte_ibge_e_declara_localizacao_indicativa(qgis_app, tmp_path):
    import pdf_verif
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import export_map_pdf, montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6, {"uf": "DF"})))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda="retrato"))
    from qgis.core import QgsLayoutItemMap

    mapas = [item for item in layout.items() if isinstance(item, QgsLayoutItemMap)]
    assert len(mapas) == 2
    assert projeto.mapLayersByName("Unidades da Federação — IBGE 2025")[0].featureCount() == 27
    assert projeto.mapLayersByName("UF indicada — IBGE 2025")[0].featureCount() == 1
    pdf = export_map_pdf(summary, tmp_path / "retrato.pdf", prancha=Prancha(legenda="retrato"))
    texto = " ".join(pdf_verif.texto(pdf).split())

    assert "IBGE — Malha Municipal Digital 2025" in texto
    assert "CC BY 4.0" in texto
    assert "Localização indicativa — não representa limite cadastral" in texto


def _textos_por_quadro(layout, moldura):
    """Quadro -> rótulos, figuras e barra de escala inteiros dentro dele."""
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemMap, QgsLayoutItemPicture, QgsLayoutItemScaleBar

    nomes = {}
    for q in QUADROS[1:]:
        caixa = getattr(moldura, q)
        if not caixa:
            continue
        x, y, w, h = caixa
        nomes[q] = set()
        for item in layout.items():
            if not isinstance(item, (QgsLayoutItemLabel, QgsLayoutItemMap, QgsLayoutItemPicture, QgsLayoutItemScaleBar)):
                continue
            pos, tam = item.positionWithUnits(), item.sizeWithUnits()
            if x <= pos.x() and y <= pos.y() and pos.x() + tam.width() <= x + w and pos.y() + tam.height() <= y + h:
                nomes[q].add(item.currentText() if isinstance(item, QgsLayoutItemLabel) else
                             {"QgsLayoutItemMap": "<encarte>", "QgsLayoutItemScaleBar": "<barra>"}.get(
                                 type(item).__name__, "<marca>" if item.id() == "Marca GeoLume" else "<rosa>"))
    return nomes


@pytest.mark.parametrize("nome", GUIA)
def test_conteudo_de_cada_modulo_segue_o_guia(qgis_app, fixtures_dir, nome):
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import TEXTO_AUTORIA, TEXTO_FONTE_MOLDURA, montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(fixtures_dir / "gleba_rural_exemplo.geojson"))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda=nome))  # noqa: F841
    q = _textos_por_quadro(layout, MOLDURAS[nome])
    [escala] = [t for textos in q.values() for t in textos if t.startswith("Escala 1:")]
    metadados = {f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}", TEXTO_FONTE_MOLDURA, TEXTO_AUTORIA, "<marca>"}
    if nome == "retrato":
        assert {"Legenda", "Limite do imóvel"} <= q["legenda"]
        assert {"Escala e metadados", escala, "<barra>"} | metadados <= q["tecnico"]
        assert {"Encarte regional", "<encarte>"} <= q["encarte"]
        assert {"<rosa>", "N", "S", "L", "O"} == q["orientacao"]
    elif nome == "quadros":
        assert {"Encarte e norte", "<encarte>", "<rosa>"} <= q["encarte"]
        assert {"Legenda", "Limite do imóvel"} <= q["legenda"]
        assert {"Escala e metadados", escala, "<barra>"} | metadados <= q["tecnico"]
    else:
        assert {"Encarte e norte", "<encarte>", "<rosa>"} <= q["encarte"]
        assert {"Metadados técnicos"} | metadados <= q["tecnico"]
        assert {"Legenda e escala", "Limite do imóvel", escala, "<barra>"} <= q["legenda"]


@pytest.mark.parametrize("nome", GUIA)
def test_faixa_do_titulo_dos_modelos_do_guia_fica_na_margem(qgis_app, fixtures_dir, nome):
    from qgis.core import QgsLayoutItemLabel

    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(fixtures_dir / "gleba_rural_exemplo.geojson"))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda=nome))  # noqa: F841
    [faixa] = [i for i in layout.items() if isinstance(i, QgsLayoutItemLabel) and i.id() == "Faixa do título"]
    pos, tam = faixa.positionWithUnits(), faixa.sizeWithUnits()
    largura, _ = MOLDURAS[nome].pagina
    assert (pos.x(), pos.y(), tam.width(), tam.height()) == (10, 10, largura - 20, 14)


@pytest.mark.parametrize("nome", GUIA)
@pytest.mark.parametrize("uf,lon,lat", (("DF", -47.9, -15.8), ("PA", -49.7, -2.8)))
def test_encarte_destaca_o_imovel_com_retangulo_vermelho(qgis_app, tmp_path, nome, uf, lon, lat):
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    anel = [[lon, lat], [lon + 0.002, lat], [lon + 0.002, lat + 0.002], [lon, lat + 0.002], [lon, lat]]
    origem = tmp_path / "p.geojson"
    origem.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"uf": uf}, "geometry": {"type": "Polygon", "coordinates": [anel]}}]}))
    projeto, layout = montar_mapa(process(load_input(origem)), prancha=Prancha(legenda=nome))  # noqa: F841
    [camada] = projeto.mapLayersByName("Centroide indicativo")
    simbolo = camada.renderer().symbol().symbolLayer(0)
    assert simbolo.shape().name == "Square"
    assert simbolo.color().alpha() == 0  # vazado: o contorno estadual aparece dentro
    assert simbolo.strokeColor().name() == "#bd3231"


@pytest.mark.parametrize("nome", ["quadros", "retrato", "aberto"])
def test_creditos_do_encarte_sao_legiveis_e_cabem_na_caixa(qgis_app, tmp_path, nome):
    """Pelo menos 6 pt (o mínimo da prancha), sem reticências, corte, linha sobreposta ou invasão do mapa do Brasil."""
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemMap

    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6, {"uf": "DF"})))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda=nome))  # noqa: F841
    x, y, largura, altura = MOLDURAS[nome].encarte
    creditos = sorted(
        (i for i in layout.items() if isinstance(i, QgsLayoutItemLabel)
         and i.currentText().startswith(("IBGE — Malha", "CC BY 4.0", "Localização indicativa"))),
        key=lambda i: i.positionWithUnits().y(),
    )
    assert len(creditos) == 3
    mapa = min((i for i in layout.items() if isinstance(i, QgsLayoutItemMap)), key=lambda i: i.sizeWithUnits().width())
    assert mapa.positionWithUnits().y() >= y
    topo = mapa.positionWithUnits().y() + mapa.sizeWithUnits().height()
    for rotulo in creditos:
        pos, tam, texto = rotulo.positionWithUnits(), rotulo.sizeWithUnits(), rotulo.sizeForText()
        assert rotulo.textFormat().size() >= 6
        assert texto.width() <= tam.width() and texto.height() <= tam.height()
        assert pos.x() >= x and pos.x() + tam.width() <= x + largura
        assert pos.y() >= topo
        topo = pos.y() + tam.height()
    assert topo <= y + altura


def test_fonte_e_autoria_no_mapa_alto(qgis_app, tmp_path):
    """Modelo 1 do guia: fonte e autoria ficam na coluna central, com a escala e os metadados."""
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture

    import pdf_verif
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import TEXTO_AUTORIA, export_map_pdf, montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 30)))
    prancha = Prancha(legenda="retrato")
    projeto, layout = montar_mapa(summary, prancha=prancha)  # noqa: F841
    moldura_central = MOLDURAS["retrato"].tecnico
    assert moldura_central is not None
    x, y, largura, altura = moldura_central

    def dentro(item):
        pos, tam = item.positionWithUnits(), item.sizeWithUnits()
        return (x <= pos.x() and y <= pos.y()
                and pos.x() + tam.width() <= x + largura and pos.y() + tam.height() <= y + altura)

    rotulos = {i.currentText(): i for i in layout.items() if isinstance(i, QgsLayoutItemLabel)}
    fonte = rotulos.get("Fonte: GeoJSON fornecido pelo usuário")
    autoria = rotulos.get(TEXTO_AUTORIA)
    marcas = [i for i in layout.items() if isinstance(i, QgsLayoutItemPicture) and i.id() == "Marca GeoLume"]
    assert fonte is not None and dentro(fonte)
    assert autoria is not None and dentro(autoria)
    assert len(marcas) == 1 and dentro(marcas[0])

    pdf = export_map_pdf(summary, tmp_path / "retrato.pdf", prancha=prancha)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.sobrepostas(pdf) == []
    texto = " ".join(pdf_verif.texto(pdf).split())
    assert "Fonte: GeoJSON fornecido pelo usuário" in texto
    assert TEXTO_AUTORIA in texto


def test_retrato_matricula_e_tipo_inteiros_na_legenda_e_escala_no_centro(qgis_app, tmp_path, fixtures_dir):
    """Modelo 1 do guia: o imóvel é identificado na coluna da legenda, sem corte; a escala fica na coluna central."""
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture, QgsLayoutItemScaleBar

    import pdf_verif
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import export_map_pdf, montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(fixtures_dir / "gleba_rural_exemplo.geojson"))
    prancha = Prancha(legenda="retrato")
    projeto, layout = montar_mapa(summary, prancha=prancha)  # noqa: F841
    moldura = MOLDURAS["retrato"]

    def dentro(item, caixa):
        x, y, largura, altura = caixa
        pos, tam = item.positionWithUnits(), item.sizeWithUnits()
        return (x <= pos.x() and y <= pos.y()
                and pos.x() + tam.width() <= x + largura and pos.y() + tam.height() <= y + altura)

    rotulos = {i.currentText(): i for i in layout.items() if isinstance(i, QgsLayoutItemLabel)}
    for texto in ("Matrícula: EXEMPLO-0001", "Tipo: Gleba rural", "Município/UF: Brasília/DF"):
        assert texto in rotulos and dentro(rotulos[texto], moldura.legenda), texto
    textos = [t for t, i in rotulos.items() if dentro(i, moldura.legenda) or dentro(i, moldura.tecnico)]
    assert not [t for t in textos if t.endswith("…")], textos

    [escala] = [i for i in layout.items() if isinstance(i, QgsLayoutItemScaleBar)]
    assert dentro(escala, moldura.tecnico)
    rosas = [i for i in layout.items() if isinstance(i, QgsLayoutItemPicture) and i.id() != "Marca GeoLume"]
    assert rosas and all(dentro(r, moldura.orientacao) for r in rosas)

    pdf = export_map_pdf(summary, tmp_path / "retrato.pdf", prancha=prancha)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.sobrepostas(pdf) == []
    texto = " ".join(pdf_verif.texto(pdf).split())
    assert "Matrícula: EXEMPLO-0001" in texto and "Tipo: Gleba rural" in texto


def _rotulos_da_legenda_retrato(summary):
    from qgis.core import QgsLayoutItemLabel

    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha

    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda="retrato"))  # noqa: F841
    x, y, largura, altura = MOLDURAS["retrato"].legenda
    rotulos = []
    for item in layout.items():
        if isinstance(item, QgsLayoutItemLabel):
            pos, tam = item.positionWithUnits(), item.sizeWithUnits()
            if x <= pos.x() < x + largura and y <= pos.y() < y + altura:
                assert pos.x() + tam.width() <= x + largura and pos.y() + tam.height() <= y + altura, item.currentText()
                rotulos.append((pos.y(), pos.y() + tam.height(), item.currentText()))
    return sorted(rotulos)


def test_retrato_nome_longo_quebra_em_linhas_sem_reticencias(qgis_app, tmp_path, fixtures_dir):
    """Mapa alto: nome longo do imóvel quebra em linhas dentro da coluna da legenda, sem cortar nem sobrepor."""
    import pdf_verif
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import export_map_pdf
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(fixtures_dir / "imovel_alongado.geojson"))
    assert summary.properties["nome_imovel"] == "Faixa Fictícia do Córrego Comprido"
    rotulos = _rotulos_da_legenda_retrato(summary)
    textos = [t for _, _, t in rotulos]
    assert not [t for t in textos if "…" in t], textos
    inicio = next(i for i, t in enumerate(textos) if t.startswith("Imóvel: "))
    fim = textos.index("Proprietário: Proprietário fictício")
    assert fim - inicio >= 2  # o nome ocupou mais de uma linha
    assert " ".join(textos[inicio:fim]) == "Imóvel: Faixa Fictícia do Córrego Comprido"
    for (_, base, _), (topo, _, _) in itertools.pairwise(rotulos):
        assert base <= topo + 0.3  # cada linha começa abaixo da anterior (rótulos de 3,75 mm com passo de 4 mm)
    for texto in ("Matrícula: FICT-0002", "Tipo: Faixa de servidão"):
        assert texto in textos

    pdf = export_map_pdf(summary, tmp_path / "retrato.pdf", prancha=Prancha(legenda="retrato"))
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.sobrepostas(pdf) == []


def test_retrato_nome_exagerado_para_em_tres_linhas_dentro_do_quadro(qgis_app, tmp_path):
    """Sem limite de tamanho no GeoJSON: o nome para em 3 linhas, a última com reticências, sem sair do quadro."""
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.processing import process

    caminho = poligonos.gerar(tmp_path / "p.geojson", 6)
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["features"][0]["properties"]["nome_imovel"] = " ".join(["Fazenda Fictícia Muito Comprida"] * 8)
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    textos = [t for _, _, t in _rotulos_da_legenda_retrato(process(load_input(caminho)))]
    inicio = next(i for i, t in enumerate(textos) if t.startswith("Imóvel: "))
    fim = next(i for i, t in enumerate(textos) if t.startswith("Proprietário: "))
    assert fim - inicio == 3
    assert textos[fim - 1].endswith("…")


def test_retrato_nome_curto_fica_em_uma_linha(qgis_app, fixtures_dir):
    from geolume_worker.input_loader import load_input
    from geolume_worker.processing import process

    textos = [t for _, _, t in _rotulos_da_legenda_retrato(process(load_input(fixtures_dir / "gleba_rural_exemplo.geojson")))]
    assert textos.index("Proprietário: Proprietário de exemplo") == textos.index("Imóvel: Sítio Boa Vista") + 1


def test_escala_numerica_e_a_do_mapa(qgis_app, tmp_path):
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemMap

    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6)))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda="retrato"))  # noqa: F841
    mapas = [i for i in layout.items() if isinstance(i, QgsLayoutItemMap)]
    mapa = next(i for i in mapas if i.sizeWithUnits().width() > 100)
    [rotulo] = [i.currentText() for i in layout.items() if isinstance(i, QgsLayoutItemLabel) and i.currentText().startswith("Escala 1:")]
    medida = mapa.extent().width() / (mapa.sizeWithUnits().width() / 1000)  # metros no terreno por metro no papel
    assert int(rotulo[9:].replace(".", "")) == pytest.approx(medida, rel=0.002)


@pytest.mark.parametrize(("legenda", "n", "exibidos_esperados"), [
    ("moderno", 7, 7), ("moderno", 8, 5), ("moderno", 30, 5),
])
def test_fonte_e_autoria_no_rodape_da_tabela(qgis_app, tmp_path, legenda, n, exibidos_esperados):
    """Moderno: o quadro técnico (28 mm) não comporta fonte e autoria; elas ficam no rodapé do quadro "Tabela de
    vértices", abaixo da tabela e do aviso. Inteira até 7 vértices; acima disso, a prancha mostra 5 linhas e diz
    quantas, e a lista completa fica no memorial."""
    import re

    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture

    import pdf_verif
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import TEXTO_AUTORIA, TEXTO_FONTE_MOLDURA, export_map_pdf, montar_mapa
    from geolume_worker.memorial import export_memorial_pdf
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", n)))
    prancha = Prancha(legenda=legenda)
    projeto, layout = montar_mapa(summary, prancha=prancha)  # noqa: F841
    x, y, largura, altura = MOLDURAS[legenda].tabela

    def caixa(item):
        pos, tam = item.positionWithUnits(), item.sizeWithUnits()
        return pos.x(), pos.y(), pos.x() + tam.width(), pos.y() + tam.height()

    def dentro(item):
        x0, y0, x1, y1 = caixa(item)
        return x <= x0 and y <= y0 and x1 <= x + largura and y1 <= y + altura

    rotulos = [i for i in layout.items() if isinstance(i, QgsLayoutItemLabel)]
    fonte = [r for r in rotulos if r.currentText() == TEXTO_FONTE_MOLDURA]
    autoria = [r for r in rotulos if r.currentText() == TEXTO_AUTORIA]
    marcas = [i for i in layout.items() if isinstance(i, QgsLayoutItemPicture) and i.id() == "Marca GeoLume"]
    assert len(fonte) == 1 and dentro(fonte[0]), [caixa(f) for f in fonte]
    assert len(autoria) == 1 and dentro(autoria[0])
    assert len(marcas) == 1 and dentro(marcas[0])
    # Tabela e aviso ficam acima da fonte; a fonte, acima da marca.
    # "Vértices: n" é do quadro técnico; a tabela começa com "Vértice " ou "Exibidos".
    tabela = [r for r in rotulos if r.currentText().startswith(("Vértice ", "Exibidos"))]
    assert tabela and all(dentro(r) for r in tabela)
    assert max(caixa(r)[3] for r in tabela) <= caixa(fonte[0])[1]
    assert caixa(fonte[0])[3] <= min(caixa(marcas[0])[1], caixa(autoria[0])[1])

    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.sobrepostas(pdf) == []
    assert pdf_verif.fora_da_margem(pdf, 5 * 72 / 25.4) == []
    texto = " ".join(pdf_verif.texto(pdf).split())
    assert TEXTO_FONTE_MOLDURA in texto and TEXTO_AUTORIA in texto
    exibidos = [v.id for v in summary.vertices if re.search(rf"(^| ){v.id} ", texto)]
    aviso = re.search(r"Exibidos (\d+) de (\d+) vértices\. Demais vértices no memorial descritivo\.", texto)
    if exibidos_esperados == n:
        assert aviso is None and len(exibidos) == n
    else:
        assert aviso is not None, exibidos
        assert (int(aviso.group(1)), int(aviso.group(2))) == (exibidos_esperados, n), aviso.group(0)
        assert exibidos == [v.id for v in summary.vertices[:exibidos_esperados]], exibidos

    memorial = " ".join(pdf_verif.texto(export_memorial_pdf(summary, tmp_path / "memorial.pdf")).split())
    assert all(re.search(rf"(^| ){v.id} ", memorial) for v in summary.vertices)  # lista completa no memorial


@pytest.mark.parametrize("n", (6, 30))
@pytest.mark.parametrize(("legenda", "quadro"), [("largo", "imovel"), ("aberto", "tecnico")])
def test_fonte_e_autoria_no_mapa_largo_e_no_compacto(qgis_app, tmp_path, legenda, quadro, n):
    """Com todos os metadados preenchidos, fonte e marca cabem abaixo do conteúdo do quadro, inteiras e sem tocar
    em nada; a tabela do Mapa largo não perde linhas."""
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture

    import pdf_verif
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import TEXTO_AUTORIA, TEXTO_FONTE_MOLDURA, export_map_pdf, montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    metadados = {"nome_imovel": "Sítio Fictício", "proprietario": "Pessoa Fictícia", "municipio": "Brasília",
                 "uf": "DF", "matricula": "FICT-0001", "tipo": "Gleba rural"}
    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", n, metadados)))
    prancha = Prancha(legenda=legenda)
    projeto, layout = montar_mapa(summary, prancha=prancha)  # noqa: F841
    x, y, largura, altura = getattr(MOLDURAS[legenda], quadro)

    def caixa(item):
        pos, tam = item.positionWithUnits(), item.sizeWithUnits()
        return pos.x(), pos.y(), pos.x() + tam.width(), pos.y() + tam.height()

    def no_quadro(item):
        x0, y0, _, _ = caixa(item)
        return x <= x0 < x + largura and y <= y0 < y + altura

    marcas = [i for i in layout.items() if isinstance(i, QgsLayoutItemPicture) and i.id() == "Marca GeoLume"]
    assert len(marcas) == 1 and no_quadro(marcas[0])
    rotulos = sorted((i for i in layout.items() if isinstance(i, QgsLayoutItemLabel) and no_quadro(i)),
                     key=lambda i: caixa(i)[1])
    conteudo = [r for r in rotulos if r.currentText() != TEXTO_AUTORIA]
    assert len(rotulos) == len(conteudo) + 1
    # A fonte fecha o conteúdo do quadro, inteira (pode ocupar duas linhas no quadro estreito).
    assert " ".join(r.currentText() for r in conteudo).endswith(TEXTO_FONTE_MOLDURA)
    for item in (*rotulos, *marcas):
        x0, y0, x1, y1 = caixa(item)
        assert x0 >= x and y0 >= y and x1 <= x + largura and y1 <= y + altura, caixa(item)
    for acima, abaixo in itertools.pairwise(conteudo):
        assert caixa(acima)[3] <= caixa(abaixo)[1] + 0.05, (acima.currentText(), abaixo.currentText())
    assert caixa(conteudo[-1])[3] <= caixa(marcas[0])[1]

    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.sobrepostas(pdf) == []
    assert pdf_verif.fora_da_margem(pdf, 5 * 72 / 25.4) == []
    texto = " ".join(pdf_verif.texto(pdf).split())
    assert TEXTO_AUTORIA in texto
    if legenda == "largo" and n == 30:
        assert "Exibidos 12 de 30 vértices." in texto


# Fonte e autoria: nos modelos do guia, no módulo de metadados; Moderno no rodapé da tabela; Mapa largo em
# "Dados do imóvel". Todo mapa traz a marca.
_FONTE_AUTORIA_ESPERADA = {"retrato": "tecnico", "quadros": "tecnico", "largo": "imovel", "moderno": "tabela", "aberto": "tecnico"}


@pytest.mark.parametrize("nome", UM_MAPA)
def test_escopo_de_fonte_e_autoria_por_moldura(qgis_app, tmp_path, nome):
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture

    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import TEXTO_AUTORIA, montar_mapa
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    assert set(_FONTE_AUTORIA_ESPERADA) == set(UM_MAPA)
    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 30)))
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda=nome))  # noqa: F841
    moldura = MOLDURAS[nome]

    def quadro_de(item):
        pos, tam = item.positionWithUnits(), item.sizeWithUnits()
        for q in ("imovel", "tecnico", "tabela"):
            caixa = getattr(moldura, q)
            if caixa and caixa[0] <= pos.x() and caixa[1] <= pos.y() and pos.x() + tam.width() <= caixa[0] + caixa[2] \
                    and pos.y() + tam.height() <= caixa[1] + caixa[3]:
                return q
        return "fora dos quadros"

    rotulos = [i for i in layout.items() if isinstance(i, QgsLayoutItemLabel)]
    # No quadro estreito do Mapa largo a fonte quebra em duas linhas; a primeira identifica o quadro.
    fonte = [quadro_de(r) for r in rotulos if r.currentText().startswith("Fonte: ")]
    autoria = [quadro_de(r) for r in rotulos if r.currentText() == TEXTO_AUTORIA]
    marca = [quadro_de(i) for i in layout.items() if isinstance(i, QgsLayoutItemPicture) and i.id() == "Marca GeoLume"]
    esperado = _FONTE_AUTORIA_ESPERADA[nome]
    assert (fonte, autoria, marca) == ([esperado],) * 3


@pytest.mark.parametrize("nome", ("nenhuma", "quadros", "largo", "moderno", "retrato", "aberto"))
def test_titulo_longo_com_logo_nao_fica_menor_que_o_responsavel(qgis_app, tmp_path, nome):
    from PIL import Image
    from qgis.core import QgsLayoutItemLabel

    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import montar_mapa
    from geolume_worker.prancha import Prancha, normalizar_logo
    from geolume_worker.processing import process

    buffer = io.BytesIO()
    Image.new("RGB", (400, 100), (20, 90, 160)).save(buffer, "PNG")
    logo = tmp_path / "logo.png"
    normalizar_logo(buffer.getvalue(), logo)
    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 6)))
    for projeto, minimo in (("Mapa de Localização do Sítio Boa Vista", 9), (("Fazenda Santa Maria " * 5).strip(), 6)):
        prancha = Prancha(projeto=projeto, responsavel="Eng. Teste", legenda=nome, logo=True)
        proj, layout = montar_mapa(summary, title=projeto, prancha=prancha, logo=logo)  # noqa: F841
        rotulos = {i.id(): i for i in layout.items() if isinstance(i, QgsLayoutItemLabel)}
        titulo, responsavel = rotulos["Título da prancha"], rotulos["Responsável técnico"]
        assert titulo.textFormat().size() >= minimo
        assert titulo.textFormat().size() >= responsavel.textFormat().size()
        base = titulo.positionWithUnits().y() + titulo.sizeWithUnits().height()
        assert base <= responsavel.positionWithUnits().y()
        if "\n" in titulo.currentText():  # linhas escolhidas pelo código: cabem na caixa sem nova quebra
            texto, caixa = titulo.sizeForText(), titulo.sizeWithUnits()
            assert texto.width() <= caixa.width() and texto.height() <= caixa.height()


@pytest.mark.parametrize("nome", ("nenhuma", "lateral", "inferior", "largo", "moderno"))
def test_colunas_da_tabela_alinhadas_no_pdf(qgis_app, tmp_path, nome):
    """V1 e V10, azimutes de 2 e 3 algarismos: cada coluna numérica termina no mesmo x."""
    import pdf_verif
    import poligonos
    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import export_map_pdf
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 12)))
    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=Prancha(legenda=nome))
    palavras = pdf_verif.palavras(pdf)
    linhas = []
    for v in summary.vertices:
        rotulo = [p for p in palavras if p.texto == v.id]
        if rotulo:
            y = rotulo[0].y0
            linhas.append(sorted((p for p in palavras if abs(p.y0 - y) < 1 and rotulo[0].x0 < p.x0 < rotulo[0].x0 + 230
                                  and p.texto[0].isdigit()), key=lambda p: p.x0)[: 2 if nome == "moderno" else 4])
    assert len(linhas) >= 5
    for coluna in zip(*linhas, strict=True):
        assert max(p.x1 for p in coluna) - min(p.x1 for p in coluna) < 0.5, [p.texto for p in coluna]


def test_linhas_da_tabela_tem_a_mesma_largura_com_qualquer_numero_de_algarismos(qgis_app):
    from types import SimpleNamespace

    from qgis.core import QgsPrintLayout, QgsProject

    from geolume_worker.layout import _linhas_tabela, _linhas_tabela_estreita
    from geolume_worker.medida import medir

    casos = (("V1", 185981.4, 8257079.61, "78°45'28\"", 305.38), ("V10", 185981.4, 8257079.61, "138°28'51\"", 9.87),
             ("V100", 185981.4, 45079.61, "8°28'51\"", 1305.38), ("V1000", 185981.4, 8257079.61, "138°28'51\"", 13050.38))
    summary = SimpleNamespace(vertices=[
        SimpleNamespace(id=i, e=e, n=n, azimute=a, distancia_m=d) for i, e, n, a, d in casos])
    projeto = QgsProject()
    layout = QgsPrintLayout(projeto)
    for linhas in (_linhas_tabela(summary), _linhas_tabela_estreita(summary)):
        larguras = [medir(layout, linha, 7)[0] for linha in linhas]
        assert max(larguras) - min(larguras) < 0.2, larguras


@pytest.mark.parametrize("nome", ("quadros", "retrato", "aberto"))
@pytest.mark.parametrize("uf,lon,lat", (("DF", -47.9, -15.8), ("PA", -49.7, -2.8)))
def test_uf_realcada_aparece_no_encarte(qgis_app, tmp_path, nome, uf, lon, lat):
    """O verde da UF é visto no PDF mesmo no DF, menor que o marcador; o marcador vermelho continua lá."""
    import subprocess

    from PIL import Image

    from geolume_worker.input_loader import load_input
    from geolume_worker.layout import export_map_pdf
    from geolume_worker.prancha import Prancha
    from geolume_worker.processing import process

    anel = [[lon, lat], [lon + 0.002, lat], [lon + 0.002, lat + 0.002], [lon, lat + 0.002], [lon, lat]]
    origem = tmp_path / "p.geojson"
    origem.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"uf": uf}, "geometry": {"type": "Polygon", "coordinates": [anel]}}]}))
    pdf = export_map_pdf(process(load_input(origem)), tmp_path / "m.pdf", prancha=Prancha(legenda=nome))
    subprocess.run(["pdftoppm", "-r", "300", "-png", "-singlefile", str(pdf), str(tmp_path / "m")], check=True)
    x, y, largura, altura = (round(v * 300 / 25.4) for v in MOLDURAS[nome].encarte)
    imagem = Image.open(tmp_path / "m.png").convert("RGB").crop((x, y, x + largura, y + altura))
    pixels = list(imagem.getdata())
    assert sum(g > r + 50 and g > b + 20 for r, g, b in pixels) >= 25  # ~0,2 mm² de verde
    assert sum(r > 150 and g < 90 and b < 90 for r, g, b in pixels) >= 100
