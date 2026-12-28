"""Grade de coordenadas na moldura do mapa: geográfica (EPSG:4674), rótulos GMS em português, sem rede."""

import json
import re

import pytest

pytest.importorskip("qgis.core")

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsLayoutItemLabel,
    QgsLayoutItemMap,
    QgsLayoutItemMapGrid,
    QgsLayoutItemScaleBar,
    QgsNetworkAccessManager,
    QgsPointXY,
    QgsProject,
)

import pdf_verif
from geolume_worker.geometry import INTERVALOS_GRADE_S
from geolume_worker.input_loader import load_input
from geolume_worker.layout import export_map_pdf, montar_mapa
from geolume_worker.prancha import Prancha
from geolume_worker.processing import process

MM = pdf_verif.MM
MARGEM_PT = 5 * MM
GMS = re.compile(r"^(\d{1,3})°(\d{2})'(\d{2})(?:\.(\d{1,2}))?\"$")
LEGENDAS = ("nenhuma", "lateral", "inferior")


def _quadrado(destino, lado, centro=(-45.0, -15.0)):
    x0, y0 = centro[0] - lado / 2, centro[1] - lado / 2
    anel = [[x0, y0], [x0 + lado, y0], [x0 + lado, y0 + lado], [x0, y0 + lado], [x0, y0]]
    destino.write_text(json.dumps({"type": "FeatureCollection", "features": [{
        "type": "Feature", "properties": {},
        "geometry": {"type": "Polygon", "coordinates": [anel]}}]}), encoding="utf-8")
    return destino


def _summary(fixtures_dir, tmp_path, caso):
    if caso == "grande":
        return process(load_input(_quadrado(tmp_path / "g.geojson", 2.0)))
    return process(load_input(fixtures_dir / f"{caso}.geojson"))


def _itens(layout, tipo):
    return [item for item in layout.items() if isinstance(item, tipo)]


def _caixa(item):
    pos, tam = item.positionWithUnits(), item.sizeWithUnits()
    return pos.x(), pos.y(), pos.x() + tam.width(), pos.y() + tam.height()


def _intersectam(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def _extensao_geografica(mapa):
    """lon/lat mín./máx. dos cantos do mapa (UTM) levados a SIRGAS 2000 geográficas — cálculo independente."""
    para_geo = QgsCoordinateTransform(mapa.crs(), QgsCoordinateReferenceSystem("EPSG:4674"), QgsProject.instance())
    e = mapa.extent()
    cantos = [para_geo.transform(QgsPointXY(x, y)) for x in (e.xMinimum(), e.xMaximum())
              for y in (e.yMinimum(), e.yMaximum())]
    return (min(p.x() for p in cantos), max(p.x() for p in cantos),
            min(p.y() for p in cantos), max(p.y() for p in cantos))


def _graus(palavra, hemisferio):
    g, m, s, fracao = GMS.match(palavra).groups()
    assert int(m) < 60 and int(s) < 60, palavra  # nunca 60' nem 60"
    valor = int(g) + int(m) / 60 + float(f"{s}.{fracao or 0}") / 3600
    return -valor if hemisferio in ("S", "O") else valor


def _rotulos_da_grade(pdf, caixa_mapa, latitude_dentro=False, longitude_no_topo=False):
    """Pares (palavra GMS, hemisfério) na faixa abaixo do mapa (longitude) e à esquerda dele (latitude).

    latitude_dentro: a latitude fica na faixa de 8 mm por dentro da borda esquerda da moldura (molduras).
    longitude_no_topo: a longitude fica na faixa de 8 mm por dentro da borda de cima (Quadros à direita).
    """
    x0, y0, x1, y1 = (v * MM for v in caixa_mapa)
    palavras = pdf_verif.palavras(pdf)
    if longitude_no_topo:
        faixa_lon = (p for p in palavras if y0 <= p.y0 and p.y1 <= y0 + 8 * MM and x0 <= p.x0 and p.x1 <= x1
                     and p.y1 - p.y0 < 4 * MM)  # uma linha de texto: o número vertical da latitude é mais alto
    else:
        faixa_lon = (p for p in palavras if y1 <= p.y0 and p.y1 <= y1 + 6 * MM and x0 - MM <= p.x0 <= x1)
    abaixo = sorted(faixa_lon, key=lambda p: p.x0)
    if latitude_dentro:
        faixa = (p for p in palavras if x0 <= p.x0 and p.x1 <= x0 + 8 * MM and y0 <= p.y0 and p.y1 <= y1)
    else:
        faixa = (p for p in palavras if p.x1 <= x0 and y0 - 15 * MM <= p.y0 <= y1 + 15 * MM)
    esquerda = sorted(faixa, key=lambda p: -p.y1)  # texto vertical lido de baixo para cima
    lon = [(a, b) for a, b in zip(abaixo, abaixo[1:]) if GMS.match(a.texto) and b.texto in ("L", "O")]
    lat = [(a, b) for a, b in zip(esquerda, esquerda[1:]) if GMS.match(a.texto) and b.texto in ("N", "S")]
    return lon, lat, abaixo + esquerda


@pytest.fixture
def sem_rede(monkeypatch):
    import socket

    requisicoes = []
    gerenciador = QgsNetworkAccessManager.instance()
    gerenciador.requestAboutToBeCreated.connect(requisicoes.append)

    def bloqueia(*args, **kwargs):
        raise AssertionError("o PDF tentou acessar a rede")

    monkeypatch.setattr(socket.socket, "connect", bloqueia)
    monkeypatch.setattr(socket.socket, "connect_ex", bloqueia)
    monkeypatch.setattr(socket, "create_connection", bloqueia)
    yield
    gerenciador.requestAboutToBeCreated.disconnect(requisicoes.append)
    assert requisicoes == []


# ---- Configuração da grade no QGIS -------------------------------------------------


def test_grade_geografica_habilitada_na_moldura(qgis_app, fixtures_dir, tmp_path):
    summary = _summary(fixtures_dir, tmp_path, "gleba_rural_exemplo")
    _, layout = montar_mapa(summary)
    [mapa] = _itens(layout, QgsLayoutItemMap)
    assert mapa.crs().authid() == f"EPSG:{summary.epsg}"  # o mapa continua em UTM
    assert mapa.grids().size() == 1
    grade = mapa.grid()
    Lado, Modo = QgsLayoutItemMapGrid.BorderSide, QgsLayoutItemMapGrid.DisplayMode
    assert grade.enabled()
    assert grade.crs().authid() == "EPSG:4674"
    assert grade.style() == QgsLayoutItemMapGrid.GridStyle.Cross  # cruzetas discretas, não linhas cheias
    assert grade.annotationEnabled()
    assert grade.annotationFormat() == QgsLayoutItemMapGrid.AnnotationFormat.CustomFormat
    for lado in (Lado.Left, Lado.Bottom):
        assert grade.annotationPosition(lado) == QgsLayoutItemMapGrid.AnnotationPosition.OutsideMapFrame
    assert grade.annotationDisplay(Lado.Left) == Modo.LatitudeOnly
    assert grade.annotationDisplay(Lado.Bottom) == Modo.LongitudeOnly
    assert grade.annotationDisplay(Lado.Top) == Modo.HideAll and grade.annotationDisplay(Lado.Right) == Modo.HideAll
    assert grade.intervalX() == grade.intervalY()
    assert grade.intervalX() * 3600 == pytest.approx(min(INTERVALOS_GRADE_S, key=lambda i: abs(i - grade.intervalX()
                                                                                                * 3600)))
    assert grade.annotationTextFormat().size() >= 7


# ---- Rótulos GMS no PDF --------------------------------------------------------------


@pytest.mark.parametrize(
    "caso, hemisferio_lat",
    [("gleba_rural_exemplo", "S"), ("lote_boa_vista", "N"), ("lote_minusculo", "S"), ("grande", "S")],
)
def test_rotulos_gms_reais_dentro_da_extensao_do_mapa(qgis_app, fixtures_dir, tmp_path, caso, hemisferio_lat):
    summary = _summary(fixtures_dir, tmp_path, caso)
    projeto, layout = montar_mapa(summary)
    [mapa] = _itens(layout, QgsLayoutItemMap)
    caixa_mapa = _caixa(mapa)
    intervalo = mapa.grid().intervalX()
    lon_min, lon_max, lat_min, lat_max = _extensao_geografica(mapa)
    del layout, projeto

    pdf = export_map_pdf(summary, tmp_path / "m.pdf")
    lon, lat, _ = _rotulos_da_grade(pdf, caixa_mapa)
    assert len(lon) >= 2 and len(lat) >= 1, (lon, lat)
    assert {h.texto for _, h in lon} == {"O"}
    assert {h.texto for _, h in lat} == {hemisferio_lat}
    for rotulos, minimo, maximo in ((lon, lon_min, lon_max), (lat, lat_min, lat_max)):
        valores = [_graus(p.texto, h.texto) for p, h in rotulos]
        assert len(set(valores)) == len(valores)
        for valor in valores:
            assert minimo <= valor <= maximo, (valor, minimo, maximo)  # coordenada real do mapa, não inventada
            assert valor / intervalo == pytest.approx(round(valor / intervalo), abs=1e-6)  # múltiplo do intervalo
    # Longitudes crescem para a direita; latitudes crescem para cima.
    assert [_graus(p.texto, h.texto) for p, h in lon] == sorted(_graus(p.texto, h.texto) for p, h in lon)


def test_intervalo_pequeno_e_grande(qgis_app, fixtures_dir, tmp_path):
    def intervalo_s(caso):
        projeto, layout = montar_mapa(_summary(fixtures_dir, tmp_path, caso))
        valor = _itens(layout, QgsLayoutItemMap)[0].grid().intervalX() * 3600
        del layout, projeto
        return valor

    minusculo, gleba, grande = (intervalo_s(c) for c in ("lote_minusculo", "gleba_rural_exemplo", "grande"))
    assert minusculo < 1  # frações de segundo num lote de 1 m²
    assert 1 <= gleba <= 30
    assert grande >= 1800  # 30' ou mais em ~2°
    assert minusculo < gleba < grande


# ---- Página: legendas, sobreposição, margem, escala ----------------------------------


@pytest.mark.parametrize("caso", ["gleba_rural_exemplo", "lote_boa_vista", "grande"])
@pytest.mark.parametrize("legenda", LEGENDAS)
def test_grade_sem_sobrepor_nada_nos_tres_layouts(qgis_app, fixtures_dir, tmp_path, legenda, caso):
    summary = _summary(fixtures_dir, tmp_path, caso)
    prancha = Prancha(projeto="Loteamento Sol", responsavel="Eng. Ana Souza", legenda=legenda)
    projeto, layout = montar_mapa(summary, prancha=prancha)
    [mapa] = _itens(layout, QgsLayoutItemMap)
    caixa_mapa = _caixa(mapa)
    outros = [_caixa(i) for i in layout.items()
              if hasattr(i, "positionWithUnits") and i is not mapa and type(i).__name__ != "QgsLayoutItemPage"
              and not i.id().startswith("Moldura")]
    assert any(r.currentText().startswith("Escala numérica") for r in _itens(layout, QgsLayoutItemLabel))
    assert len(_itens(layout, QgsLayoutItemScaleBar)) == 1
    del layout, projeto

    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.fora_da_margem(pdf, MARGEM_PT) == []
    assert pdf_verif.sobrepostas(pdf) == []
    lon, lat, _ = _rotulos_da_grade(pdf, caixa_mapa)
    assert lon and lat
    for numero, hemisferio in lon + lat:
        for palavra in (numero, hemisferio):
            caixa = (palavra.x0 / MM, palavra.y0 / MM, palavra.x1 / MM, palavra.y1 / MM)
            assert not _intersectam(caixa, caixa_mapa), (palavra.texto, caixa)  # fora da moldura
            for outra in outros:  # título, tabela, escalas, quadro, legenda, seta…
                assert not _intersectam(caixa, outra), (palavra.texto, caixa, outra)
    texto = pdf_verif.texto(pdf)
    assert "Escala numérica: 1:" in texto and "Tabela de vértices" in texto and "Fonte da geometria" in texto


def test_grade_gerada_sem_rede(qgis_app, fixtures_dir, tmp_path, sem_rede):
    for caso in ("gleba_rural_exemplo", "lote_boa_vista"):
        summary = _summary(fixtures_dir, tmp_path, caso)  # process() e a grade transformam para EPSG:4674 aqui
        pdf = export_map_pdf(summary, tmp_path / f"{caso}.pdf")
        projeto, layout = montar_mapa(summary)
        caixa = _caixa(_itens(layout, QgsLayoutItemMap)[0])
        del layout, projeto
        lon, lat, _ = _rotulos_da_grade(pdf, caixa)
        assert lon and lat


# ---- Mapa alto (moldura em pé): latitude por dentro da moldura, longitude por fora ----------


def _mapa_principal(layout):
    """O mapa do imóvel; o outro QgsLayoutItemMap do Mapa alto é o encarte regional."""
    return max(_itens(layout, QgsLayoutItemMap), key=lambda m: m.sizeWithUnits().width())


@pytest.mark.parametrize(
    "caso, hemisferio_lat", [("gleba_rural_exemplo", "S"), ("lote_boa_vista", "N"), ("grande", "S")],
)
def test_grade_no_mapa_alto_sem_corte_nem_sobreposicao(qgis_app, fixtures_dir, tmp_path, caso, hemisferio_lat):
    from geolume_worker.molduras import MOLDURAS

    summary = _summary(fixtures_dir, tmp_path, caso)
    prancha = Prancha(legenda="retrato")
    projeto, layout = montar_mapa(summary, prancha=prancha)
    mapa = _mapa_principal(layout)
    caixa_mapa = _caixa(mapa)
    assert mapa.grids().size() == 1
    grade = mapa.grid()
    Lado, Modo, Posicao = (QgsLayoutItemMapGrid.BorderSide, QgsLayoutItemMapGrid.DisplayMode,
                           QgsLayoutItemMapGrid.AnnotationPosition)
    assert grade.crs().authid() == "EPSG:4674"
    assert grade.style() == QgsLayoutItemMapGrid.GridStyle.Cross
    # Por fora, a latitude passaria da margem de 5 mm (mapa em x = 8 mm); por dentro, não.
    assert grade.annotationPosition(Lado.Left) == Posicao.InsideMapFrame
    assert grade.annotationPosition(Lado.Bottom) == Posicao.OutsideMapFrame
    assert grade.annotationDisplay(Lado.Left) == Modo.LatitudeOnly
    assert grade.annotationDisplay(Lado.Bottom) == Modo.LongitudeOnly
    intervalo = grade.intervalX()
    lon_min, lon_max, lat_min, lat_max = _extensao_geografica(mapa)
    del layout, projeto

    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.fora_da_margem(pdf, MARGEM_PT) == []
    assert pdf_verif.sobrepostas(pdf) == []
    lon, lat, _ = _rotulos_da_grade(pdf, caixa_mapa, latitude_dentro=True)
    assert len(lon) >= 2 and len(lat) >= 1, (lon, lat)
    assert {h.texto for _, h in lon} == {"O"}
    assert {h.texto for _, h in lat} == {hemisferio_lat}
    for rotulos, minimo, maximo in ((lon, lon_min, lon_max), (lat, lat_min, lat_max)):
        for p, h in rotulos:
            valor = _graus(p.texto, h.texto)
            assert minimo <= valor <= maximo, (valor, minimo, maximo)
            assert valor / intervalo == pytest.approx(round(valor / intervalo), abs=1e-6)
    moldura = MOLDURAS["retrato"]
    quadros = [(x, y, x + w, y + h) for caixa in
               (moldura.imovel, moldura.tecnico, moldura.legenda, moldura.orientacao, moldura.encarte)
               if caixa is not None for x, y, w, h in (caixa,)]
    for numero, hemisferio in lon + lat:
        for palavra in (numero, hemisferio):
            caixa = (palavra.x0 / MM, palavra.y0 / MM, palavra.x1 / MM, palavra.y1 / MM)
            for quadro in quadros:
                assert not _intersectam(caixa, quadro), (palavra.texto, caixa, quadro)
    for numero, hemisferio in lon:
        assert numero.y1 / MM < moldura.imovel[1], numero  # abaixo do mapa e acima do rodapé
    texto = " ".join(pdf_verif.texto(pdf).split())
    assert "Fonte: GeoJSON fornecido pelo usuário" in texto and "Gerado pelo GeoLume" in texto


def test_rotulos_usam_o_tamanho_real_do_mapa(qgis_app, fixtures_dir, tmp_path):
    """Uma latitude a pouco mais de meio rótulo do topo cabe no Mapa alto (178 mm de altura).

    Medida com a altura do mapa dos layouts originais (122 mm), a mesma posição relativa ficaria a menos de meio
    rótulo do topo e o rótulo seria descartado.
    """
    from qgis.core import QgsRectangle

    from geolume_worker.geometry import format_gms
    from geolume_worker.layout import _FONTE_GRADE, _rotulos_grade
    from geolume_worker.medida import medir

    summary = _summary(fixtures_dir, tmp_path, "gleba_rural_exemplo")
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda="retrato"))
    mapa = _mapa_principal(layout)
    altura_mm = mapa.sizeWithUnits().height()
    assert altura_mm > 170
    intervalo = 1 / 60  # 1': rótulos sem casas decimais nos segundos
    contexto = QgsProject.instance()
    para_geo = QgsCoordinateTransform(mapa.crs(), QgsCoordinateReferenceSystem("EPSG:4674"), contexto)
    para_mapa = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4674"), mapa.crs(), contexto)
    e = mapa.extent()
    centro = para_geo.transform(e.center())
    latitude = round(centro.y() / intervalo) * intervalo
    meio = medir(layout, format_gms(latitude, "lat", 0), _FONTE_GRADE)[0] / 2 + 1
    distancia_do_topo = meio * 1.2  # cabe com 178 mm; com 122 mm viraria meio * 1.2 * 122/178 < meio
    y_linha = para_mapa.transform(QgsPointXY(centro.x(), latitude)).y()
    topo = y_linha + e.height() * distancia_do_topo / altura_mm
    mapa.setExtent(QgsRectangle(e.xMinimum(), topo - e.height(), e.xMaximum(), topo))

    rotulos = _rotulos_grade(layout, mapa, intervalo)
    assert any(eixo == "y" and valor == pytest.approx(latitude, abs=1e-9) for eixo, valor, _ in rotulos), rotulos
    del layout, projeto


# ---- Quadros à direita: latitude por dentro à esquerda, longitude por dentro no topo ---------
# Embaixo não cabe: por fora passaria da margem de 5 mm; por dentro cruzaria a tabela abaixo do mapa.


@pytest.mark.parametrize(
    "caso, hemisferio_lat",
    [("gleba_rural_exemplo", "S"), ("lote_boa_vista", "N"), ("grande", "S"), ("30_vertices", "S")],
)
@pytest.mark.parametrize("legenda", ["quadros", "largo", "moderno"])
def test_grade_com_longitude_no_topo_sem_corte_nem_sobreposicao(
    qgis_app, fixtures_dir, tmp_path, caso, hemisferio_lat, legenda,
):
    """Quadros à direita, Mapa largo e Moderno: embaixo, a longitude por fora passaria da margem ou cruzaria os
    quadros (em Quadros, por dentro cruzaria a tabela abaixo do mapa); vai por dentro do topo, e a latitude por dentro da esquerda."""
    from geolume_worker.molduras import MOLDURAS

    if caso == "30_vertices":
        import poligonos

        summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 30)))
        longo = ("Fazenda Santa Maria " * 10)[:100]
        prancha = Prancha(projeto=longo, responsavel=longo, legenda=legenda)
    else:
        summary = _summary(fixtures_dir, tmp_path, caso)
        prancha = Prancha(legenda=legenda)
    projeto, layout = montar_mapa(summary, prancha=prancha)
    mapa = _mapa_principal(layout)
    caixa_mapa = _caixa(mapa)
    assert mapa.grids().size() == 1
    grade = mapa.grid()
    Lado, Modo, Posicao = (QgsLayoutItemMapGrid.BorderSide, QgsLayoutItemMapGrid.DisplayMode,
                           QgsLayoutItemMapGrid.AnnotationPosition)
    assert grade.crs().authid() == "EPSG:4674"
    assert grade.annotationPosition(Lado.Left) == Posicao.InsideMapFrame
    assert grade.annotationPosition(Lado.Top) == Posicao.InsideMapFrame
    assert grade.annotationDisplay(Lado.Left) == Modo.LatitudeOnly
    assert grade.annotationDisplay(Lado.Top) == Modo.LongitudeOnly
    assert grade.annotationDisplay(Lado.Bottom) == Modo.HideAll
    assert grade.annotationDisplay(Lado.Right) == Modo.HideAll
    intervalo = grade.intervalX()
    lon_min, lon_max, lat_min, lat_max = _extensao_geografica(mapa)
    del layout, projeto

    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.fora_da_margem(pdf, MARGEM_PT) == []
    assert pdf_verif.sobrepostas(pdf) == []
    lon, lat, _ = _rotulos_da_grade(pdf, caixa_mapa, latitude_dentro=True, longitude_no_topo=True)
    assert len(lon) >= 2 and len(lat) >= 1, (lon, lat)
    assert {h.texto for _, h in lon} == {"O"}
    assert {h.texto for _, h in lat} == {hemisferio_lat}
    for rotulos, minimo, maximo in ((lon, lon_min, lon_max), (lat, lat_min, lat_max)):
        for p, h in rotulos:
            valor = _graus(p.texto, h.texto)
            assert minimo <= valor <= maximo, (valor, minimo, maximo)
            assert valor / intervalo == pytest.approx(round(valor / intervalo), abs=1e-6)
    moldura = MOLDURAS[legenda]
    caixas = (moldura.imovel, moldura.tecnico, moldura.legenda, moldura.orientacao, moldura.tabela, moldura.encarte)
    quadros = [(x, y, x + w, y + h) for x, y, w, h in (c for c in caixas if c)]  # Mapa largo não tem encarte
    for numero, hemisferio in lon + lat:
        for palavra in (numero, hemisferio):
            caixa = (palavra.x0 / MM, palavra.y0 / MM, palavra.x1 / MM, palavra.y1 / MM)
            for quadro in quadros:
                assert not _intersectam(caixa, quadro), (palavra.texto, caixa, quadro)


def _desloca_para(mapa, dx=0.0, dy=0.0):
    from qgis.core import QgsRectangle

    e = mapa.extent()
    mapa.setExtent(QgsRectangle(e.xMinimum() + dx, e.yMinimum() + dy, e.xMaximum() + dx, e.yMaximum() + dy))


def _meridiano_e_paralelo(mapa, intervalo):
    """Meridiano e paralelo múltiplos do intervalo, perto do centro, e as transformações do mapa."""
    contexto = QgsProject.instance()
    geo = QgsCoordinateReferenceSystem("EPSG:4674")
    para_geo = QgsCoordinateTransform(mapa.crs(), geo, contexto)
    para_mapa = QgsCoordinateTransform(geo, mapa.crs(), contexto)
    centro = para_geo.transform(mapa.extent().center())
    return round(centro.x() / intervalo) * intervalo, round(centro.y() / intervalo) * intervalo, para_geo, para_mapa


def test_longitude_no_topo_medida_na_borda_de_cima(qgis_app, fixtures_dir, tmp_path):
    """Em UTM o meridiano é inclinado (~0,8° em Brasília, ~2,5 mm em 177 mm de mapa): a posição do rótulo no topo
    tem de ser medida na borda de cima. Aqui o meridiano cabe no topo e, medido na base, cairia fora do limite."""
    from geolume_worker.geometry import format_gms
    from geolume_worker.layout import _FONTE_GRADE, _rotulos_grade
    from geolume_worker.medida import medir

    summary = _summary(fixtures_dir, tmp_path, "gleba_rural_exemplo")
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda="quadros"))
    mapa = _mapa_principal(layout)
    largura_mm = mapa.sizeWithUnits().width()
    intervalo = 1 / 60
    lon, _, para_geo, para_mapa = _meridiano_e_paralelo(mapa, intervalo)
    e = mapa.extent()
    lat_topo = para_geo.transform(QgsPointXY(e.center().x(), e.yMaximum())).y()
    lat_base = para_geo.transform(QgsPointXY(e.center().x(), e.yMinimum())).y()
    x_topo = para_mapa.transform(QgsPointXY(lon, lat_topo)).x()
    x_base = para_mapa.transform(QgsPointXY(lon, lat_base)).x()
    inclinacao_mm = (x_base - x_topo) / e.width() * largura_mm
    meio = medir(layout, format_gms(lon, "lon", 0), _FONTE_GRADE)[0] / 2 + 1
    assert abs(inclinacao_mm) > 1, inclinacao_mm
    folga_mm = min(abs(inclinacao_mm) / 2, 1)
    if inclinacao_mm < 0:  # na base o meridiano está mais à esquerda: encosta-o na borda esquerda
        alvo_mm = meio + folga_mm
    else:  # mais à direita na base: encosta-o na borda direita
        alvo_mm = largura_mm - meio - folga_mm
    _desloca_para(mapa, dx=x_topo - (e.xMinimum() + alvo_mm / largura_mm * e.width()))

    no_topo = _rotulos_grade(layout, mapa, intervalo, longitude_no_topo=True)
    na_base = _rotulos_grade(layout, mapa, intervalo)
    assert any(eixo == "x" and valor == pytest.approx(lon) for eixo, valor, _ in no_topo), no_topo
    assert not any(eixo == "x" and valor == pytest.approx(lon) for eixo, valor, _ in na_base), na_base
    del layout, projeto


def test_canto_superior_esquerdo_reserva_a_faixa_do_outro_eixo(qgis_app, fixtures_dir, tmp_path):
    """Com latitude e longitude por dentro, o canto de cima à esquerda é das duas faixas: a longitude não começa na
    faixa da latitude e a latitude não termina na faixa da longitude."""
    from geolume_worker.geometry import format_gms
    from geolume_worker.layout import _FONTE_GRADE, _rotulos_grade
    from geolume_worker.medida import medir

    summary = _summary(fixtures_dir, tmp_path, "gleba_rural_exemplo")
    projeto, layout = montar_mapa(summary, prancha=Prancha(legenda="quadros"))
    mapa = _mapa_principal(layout)
    largura_mm, altura_mm = mapa.sizeWithUnits().width(), mapa.sizeWithUnits().height()
    intervalo, canto = 1 / 60, 4.0
    lon, lat, para_geo, para_mapa = _meridiano_e_paralelo(mapa, intervalo)

    # Meridiano: o rótulo começa 2 mm depois da borda esquerda, dentro da faixa de 4 mm da latitude.
    e = mapa.extent()
    lat_topo = para_geo.transform(QgsPointXY(e.center().x(), e.yMaximum())).y()
    x_topo = para_mapa.transform(QgsPointXY(lon, lat_topo)).x()
    meio_lon = medir(layout, format_gms(lon, "lon", 0), _FONTE_GRADE)[0] / 2 + 1
    _desloca_para(mapa, dx=x_topo - (e.xMinimum() + (meio_lon + canto / 2) / largura_mm * e.width()))
    sem_reserva = _rotulos_grade(layout, mapa, intervalo, longitude_no_topo=True)
    com_reserva = _rotulos_grade(layout, mapa, intervalo, longitude_no_topo=True, canto=canto)
    assert any(eixo == "x" and valor == pytest.approx(lon) for eixo, valor, _ in sem_reserva)
    assert not any(eixo == "x" and valor == pytest.approx(lon) for eixo, valor, _ in com_reserva)

    # Paralelo: o rótulo termina 2 mm antes da borda de cima, dentro da faixa de 4 mm da longitude.
    e = mapa.extent()
    lon_esquerda = para_geo.transform(QgsPointXY(e.xMinimum(), e.center().y())).x()
    y_linha = para_mapa.transform(QgsPointXY(lon_esquerda, lat)).y()
    meio_lat = medir(layout, format_gms(lat, "lat", 0), _FONTE_GRADE)[0] / 2 + 1
    _desloca_para(mapa, dy=y_linha - (e.yMinimum() + (altura_mm - meio_lat - canto / 2) / altura_mm * e.height()))
    sem_reserva = _rotulos_grade(layout, mapa, intervalo, longitude_no_topo=True)
    com_reserva = _rotulos_grade(layout, mapa, intervalo, longitude_no_topo=True, canto=canto)
    assert any(eixo == "y" and valor == pytest.approx(lat) for eixo, valor, _ in sem_reserva)
    assert not any(eixo == "y" and valor == pytest.approx(lat) for eixo, valor, _ in com_reserva)
    del layout, projeto


# Palavras das 3 linhas de fonte e limitação, abaixo do mapa do Brasil no encarte.
_ATRIBUICAO = {
    "IBGE", "Malha", "Municipal", "Digital", "2025", "CC", "BY", "4.0", "·", "geometria", "simplificada", "para",
    "encarte", "Localização", "indicativa", "—", "não", "representa", "limite", "cadastral",
}


@pytest.mark.parametrize("caso", ["gleba_rural_exemplo", "lote_boa_vista", "grande", "30_vertices"])
def test_grade_nao_encosta_no_texto_de_atribuicao_do_encarte(qgis_app, fixtures_dir, tmp_path, caso):
    """Nada do mapa principal (grade, contorno do imóvel) encosta nas letras de fonte e limitação do encarte.

    Em volta (0,5 mm) de cada palavra de atribuição, todo pixel escuro pertence a uma palavra. O critério é sobre as
    letras, não sobre a caixa inteira: o QGIS grava o fundo do encarte ~0,1 mm aquém da borda (ver PROJECT_MEMORY).
    """
    import subprocess

    from PIL import Image

    from geolume_worker.molduras import MOLDURAS

    if caso == "30_vertices":
        import poligonos

        summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", 30)))
    else:
        summary = _summary(fixtures_dir, tmp_path, caso)
    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=Prancha(legenda="quadros"))

    dpi, raio, folga = 300, 0.5, 0.3  # raio em volta das letras; folga da caixa da palavra (acentos, descendentes)
    px = dpi / 25.4  # pixels por mm
    x, y, largura, altura = MOLDURAS["quadros"].encarte
    todas = [(p.x0 / MM, p.y0 / MM, p.x1 / MM, p.y1 / MM, p.texto) for p in pdf_verif.palavras(pdf)]
    atribuicao = [w for w in todas if w[4] in _ATRIBUICAO and x <= w[0] and w[2] <= x + largura
                  and y + altura - 12 <= w[1] <= y + altura]
    assert len(atribuicao) >= 15, atribuicao  # as 3 linhas estão lá
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", str(pdf), str(tmp_path / "pagina")], check=True)
    imagem = Image.open(tmp_path / "pagina.png").convert("L")
    intrusos = set()
    for a, b, c, d, _ in atribuicao:
        for linha in range(int((b - raio) * px), int((d + raio) * px) + 1):
            for coluna in range(int((a - raio) * px), int((c + raio) * px) + 1):
                if imagem.getpixel((coluna, linha)) > 200:
                    continue
                xm, ym = coluna / px, linha / px
                if not any(p0 - folga <= xm <= p2 + folga and p1 - folga <= ym <= p3 + folga for p0, p1, p2, p3, _ in todas):
                    intrusos.add((round(xm, 1), round(ym, 1)))
    assert sorted(intrusos) == [], sorted(intrusos)[:10]
