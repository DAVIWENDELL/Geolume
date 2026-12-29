"""Modelo 3 do guia (Comparativo de dois anos): dois quadros idênticos, legenda única e barra lateral no mapa.pdf."""

import io
import itertools

import pytest

pytest.importorskip("qgis.core")

import coberturas as cob
import pdf_verif
import poligonos
from geolume_worker.cobertura import CLASSES_MAX, legenda_unificada
from geolume_worker.errors import InvalidInputError
from geolume_worker.input_loader import load_input
from geolume_worker.layout import ROSA_DOS_VENTOS, TEXTO_AUTORIA, export_map_pdf, montar_mapa
from geolume_worker.molduras import MOLDURAS
from geolume_worker.periodo import carregar_periodo, comparar_periodos
from geolume_worker.prancha import Prancha, normalizar_logo
from geolume_worker.processing import process

M = MOLDURAS["comparativo"]
PROPRIEDADES = {"nome_imovel": "Sítio Boa Vista", "proprietario": "Pessoa Fictícia", "municipio": "Brasília",
                "uf": "DF", "matricula": "FICT-0001", "tipo": "Gleba rural"}


def dados(tmp_path, inicial=None, final=None, propriedades=PROPRIEDADES, n=6):
    summary = process(load_input(poligonos.gerar(tmp_path / "p.geojson", n, propriedades)))
    periodos = [carregar_periodo(cob.gravar(tmp_path / f"{nome}.geojson", d), rotulo) for nome, rotulo, d in (
        ("i", "Ano inicial", inicial or cob.grade(cob.INICIAL)), ("f", "Ano final", final or cob.grade(cob.FINAL)))]
    return summary, comparar_periodos(*periodos, summary)


def opcoes(**extra):
    return Prancha(**{"projeto": "Sítio Boa Vista", "responsavel": "Eng. Ana Souza", "legenda": "comparativo",
                      "ano_inicial": 1985, "ano_final": 2024, **extra})


def itens(layout, tipo):
    return [i for i in layout.items() if isinstance(i, tipo)]


def caixa(item):
    pos, tam = item.positionWithUnits(), item.sizeWithUnits()
    return pos.x(), pos.y(), pos.x() + tam.width(), pos.y() + tam.height()


def dentro(item, area):
    x0, y0, x1, y1 = caixa(item)
    x, y, w, h = area
    return x <= x0 and y <= y0 and x1 <= x + w + 1e-6 and y1 <= y + h + 1e-6


def quadros_do_mapa(layout):
    from qgis.core import QgsLayoutItemMap

    return [next(i for i in itens(layout, QgsLayoutItemMap) if caixa(i)[:2] == area[:2]) for area in (M.mapa, M.mapa_final)]


def test_moldura_segue_o_modelo_3_do_guia():
    util = M.pagina[0] - 20
    assert M.mapa[2:] == M.mapa_final[2:] and M.mapa[1] == M.mapa_final[1]
    assert M.mapa[2] / util == pytest.approx(0.35, abs=0.01)
    assert M.encarte[0] > M.mapa_final[0] + M.mapa_final[2]
    coluna = [M.encarte, M.legenda, M.tecnico]
    assert {b[1] - a[1] - a[3] for a, b in itertools.pairwise(coluna)} == {3}
    for mapa, ano, rodape in zip((M.mapa, M.mapa_final), M.anos, M.rodapes):
        assert (ano[0], ano[2]) == (rodape[0], rodape[2]) == (mapa[0], mapa[2])
        assert ano[1] + ano[3] == mapa[1] and mapa[1] + mapa[3] == rodape[1]
    assert M.rodapes[0][1] + M.rodapes[0][3] == M.tecnico[1] + M.tecnico[3] == M.pagina[1] - 10


def test_os_dois_quadros_tem_a_mesma_escala_e_o_mesmo_enquadramento(qgis_app, tmp_path):
    summary, comparativo = dados(tmp_path)
    projeto, layout = montar_mapa(summary, prancha=opcoes(), comparativo=comparativo)  # noqa: F841
    a, b = quadros_do_mapa(layout)
    assert a.scale() == b.scale() > 0
    assert a.extent() == b.extent() and a.extent().contains(summary.geometry_utm.boundingBox())
    assert [m.grids().size() for m in (a, b)] == [1, 1]


def test_cada_quadro_mostra_a_cobertura_do_seu_ano_com_as_mesmas_cores(qgis_app, tmp_path):
    summary, comparativo = dados(tmp_path)
    projeto, layout = montar_mapa(summary, prancha=opcoes(), comparativo=comparativo)  # noqa: F841
    esperado = dict(legenda_unificada([c for l in cob.INICIAL for c in l], [c for l in cob.FINAL for c in l]))
    assert dict(comparativo.classes) == esperado
    for quadro, grade in zip(quadros_do_mapa(layout), (cob.INICIAL, cob.FINAL)):
        lote, cobertura = quadro.layers()
        assert lote.name() == "Lote"
        cores = {c.label(): c.symbol().color().name().upper() for c in cobertura.renderer().categories()}
        assert cores == esperado
        nomes = [comparativo.classes[f["classe"]][0] for f in cobertura.getFeatures()]
        assert nomes == [c for linha in grade for c in linha]
    [simbolo] = quadros_do_mapa(layout)[0].layers()[0].renderer().symbol().symbolLayers()
    assert simbolo.fillColor().alpha() == 0  # só o contorno do imóvel: a cobertura aparece dentro dele


def test_cada_quadro_tem_ano_escala_e_rosa_proprios(qgis_app, tmp_path):
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture, QgsLayoutItemScaleBar

    summary, comparativo = dados(tmp_path)
    projeto, layout = montar_mapa(summary, prancha=opcoes(), comparativo=comparativo)  # noqa: F841
    for quadro, area_ano, rodape, texto in zip(
            quadros_do_mapa(layout), M.anos, M.rodapes, ("Ano inicial: 1985", "Ano final: 2024")):
        assert [i.currentText() for i in itens(layout, QgsLayoutItemLabel) if dentro(i, area_ano)] == [texto]
        [barra] = [i for i in itens(layout, QgsLayoutItemScaleBar) if dentro(i, rodape)]
        assert barra.linkedMap() == quadro
        [rosa] = [i for i in itens(layout, QgsLayoutItemPicture) if dentro(i, rodape)]
        assert rosa.picturePath() == str(ROSA_DOS_VENTOS) and rosa.linkedMap() == quadro
        textos = {i.currentText() for i in itens(layout, QgsLayoutItemLabel) if dentro(i, rodape)}
        assert {"N", "S", "L", "O"} < textos and any(t.startswith("Escala 1:") for t in textos)


def test_barra_lateral_tem_encarte_legenda_unica_e_metadados(qgis_app, tmp_path):
    from qgis.core import QgsLayoutItemLabel

    summary, comparativo = dados(tmp_path)
    projeto, layout = montar_mapa(summary, prancha=opcoes(), comparativo=comparativo)  # noqa: F841

    def textos(area):
        achados = [i for i in itens(layout, QgsLayoutItemLabel) if dentro(i, area)]
        return [i.currentText() for i in sorted(achados, key=lambda i: caixa(i)[1])]

    assert "Encarte de localização" in textos(M.encarte)
    legenda = textos(M.legenda)
    assert legenda == ["Legenda dos dois anos", "Limite do imóvel", *(nome for nome, _ in comparativo.classes)]
    tecnico = textos(M.tecnico)
    assert {"Metadados técnicos", f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}", "Imóvel: Sítio Boa Vista",
            "Períodos: 1985 e 2024", "Fonte: arquivos fornecidos pelo usuário", TEXTO_AUTORIA} <= set(tecnico)
    assert "MapBiomas" not in " ".join(tecnico)  # a origem dos arquivos não é conhecida


@pytest.mark.parametrize("cheio", (False, True))
def test_pdf_do_comparativo_sem_colisao_nem_texto_fora_dos_quadros(qgis_app, tmp_path, cheio):
    from PIL import Image
    from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPicture, QgsLayoutItemScaleBar

    longo = ("Fazenda Santa Maria " * 10)[:100]
    extra, logo, inicial, final, props = {}, None, None, None, PROPRIEDADES
    if cheio:
        nomes = [f"{i} Classe {'W' * 60}"[:60] for i in range(CLASSES_MAX)]
        inicial = cob.grade([nomes[0:3], nomes[3:6], nomes[6:9]])
        final = cob.grade([nomes[7:10], nomes[0:3], nomes[3:6]])
        buffer = io.BytesIO()
        Image.new("RGB", (400, 100), (20, 90, 160)).save(buffer, "PNG")
        logo = tmp_path / "logo.png"
        normalizar_logo(buffer.getvalue(), logo)
        extra = {"projeto": longo, "responsavel": longo, "logo": True}
        props = {k: "W" * 300 for k in PROPRIEDADES}
    summary, comparativo = dados(tmp_path, inicial, final, props, n=30 if cheio else 6)
    prancha = opcoes(**extra)
    projeto, layout = montar_mapa(summary, prancha=prancha, logo=logo, comparativo=comparativo)  # noqa: F841
    areas = [M.encarte, M.legenda, M.tecnico, *M.anos, *M.rodapes]
    for item in layout.items():
        if isinstance(item, (QgsLayoutItemLabel, QgsLayoutItemPicture, QgsLayoutItemScaleBar)) and caixa(item)[1] >= 24:
            assert any(dentro(item, a) for a in areas), (getattr(item, "currentText", str)(), caixa(item))
    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=prancha, logo=logo, comparativo=comparativo)
    assert pdf_verif.paginas(pdf) == 1
    assert pdf_verif.sobrepostas(pdf) == []
    assert pdf_verif.fora_da_margem(pdf, 10 * pdf_verif.MM) == []
    texto = " ".join(pdf_verif.texto(pdf).split())
    assert texto.count("Escala 1:") == 2
    assert "1985" in texto and "2024" in texto and f"{summary.area_ha:.4f} ha" in texto


def test_nome_de_classe_nunca_e_avaliado_como_expressao(qgis_app, tmp_path):
    nome = "[% 1+1 %] <b>x</b>"
    summary, comparativo = dados(tmp_path, cob.grade([[nome]]), cob.grade([[nome]]))
    pdf = export_map_pdf(summary, tmp_path / "m.pdf", prancha=opcoes(), comparativo=comparativo)
    assert nome in " ".join(pdf_verif.texto(pdf).split())


def test_cobertura_fora_do_imovel_e_recusada_e_diz_o_periodo(qgis_app, tmp_path):
    longe = cob.grade(cob.FINAL, centro=(-47.0, -15.0))
    with pytest.raises(InvalidInputError, match="^periodo_fora_do_imovel: Ano final: "):
        dados(tmp_path, final=longe)


def test_comparativo_sem_os_periodos_nao_gera_mapa(qgis_app, tmp_path):
    summary, _ = dados(tmp_path)
    with pytest.raises(ValueError):
        montar_mapa(summary, prancha=opcoes())
