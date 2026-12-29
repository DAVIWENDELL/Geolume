"""Leitura do GeoJSON classificado de um período do Comparativo: várias feições, cada uma com a sua classe."""

import json

import pytest

pytest.importorskip("qgis.core")

import coberturas as cob
from geolume_worker import periodo as modulo
from geolume_worker.errors import InvalidInputError
from geolume_worker.periodo import carregar_periodo

Q = cob.quadrado(-47.9, -15.8, 0.001)


def ler(tmp_path, dados, rotulo="Ano inicial"):
    return carregar_periodo(cob.gravar(tmp_path / "p.geojson", dados), rotulo)


def test_le_varias_feicoes_com_classe(qgis_app, tmp_path):
    periodo = ler(tmp_path, cob.grade(cob.INICIAL))
    assert [f.classe for f in periodo.feicoes] == [c for linha in cob.INICIAL for c in linha]
    assert periodo.crs == "EPSG:4326"
    assert all(f.geometria.isGeosValid() for f in periodo.feicoes)


def test_aceita_multipoligono_furo_e_sirgas(qgis_app, tmp_path):
    furo = cob.quadrado(-47.8997, -15.7997, 0.0002)
    multi = {"type": "Feature", "properties": {"Classe": " Pastagem "}, "geometry": {
        "type": "MultiPolygon", "coordinates": [[Q, furo], [cob.quadrado(-47.89, -15.8, 0.001)]]}}
    periodo = ler(tmp_path, cob.colecao(multi, crs={"type": "name", "properties": {"name": "EPSG:4674"}}))
    [feicao] = periodo.feicoes
    assert (feicao.classe, periodo.crs) == ("Pastagem", "EPSG:4674")
    partes = feicao.geometria.asMultiPolygon()
    assert [len(p) for p in partes] == [2, 1]


LACO = [[-47.9, -15.8], [-47.899, -15.799], [-47.899, -15.8], [-47.9, -15.799], [-47.9, -15.8]]


@pytest.mark.parametrize("dados, codigo", [
    (cob.colecao(), "sem_feicoes"),
    ([], "json_invalido"),
    ({"type": "Topology"}, "json_invalido"),
    (cob.colecao(cob.feicao("A", [Q], chave="tipo")), "classe_ausente"),
    (cob.colecao({"type": "Feature", "properties": None, "geometry": None}), "classe_ausente"),
    (cob.colecao(cob.feicao("  ", [Q])), "classe_ausente"),
    (cob.colecao(cob.feicao(3, [Q])), "classe_invalida"),
    (cob.colecao(cob.feicao("a\nb", [Q])), "classe_invalida"),
    (cob.colecao(cob.feicao("x" * 61, [Q])), "classe_invalida"),
    (cob.colecao({"type": "Feature", "properties": {"classe": "A"}, "geometry": None}), "geometria_nao_poligonal"),
    (cob.colecao({"type": "Feature", "properties": {"classe": "A"},
                  "geometry": {"type": "Point", "coordinates": [-47.9, -15.8]}}), "geometria_nao_poligonal"),
    (cob.colecao(cob.feicao("A", [LACO])), "geometria_invalida"),
    (cob.colecao(cob.feicao("A", [Q[:-1]])), "geometria_invalida"),
    (cob.colecao(cob.feicao("A", [])), "geometria_invalida"),
    (cob.colecao(cob.feicao("A", "x")), "geometria_invalida"),
    (cob.colecao(cob.feicao("A", [[["a", 1], [2, 3], [4, 5], ["a", 1]]])), "coordenada_invalida"),
    (cob.colecao(cob.feicao("A", [[[float("nan"), 1], [2, 3], [4, 5], [2, 1]]])), "coordenada_invalida"),
    (cob.colecao(cob.feicao("A", [cob.quadrado(10, 50, 0.001)])), "fora_da_cobertura"),
    (cob.colecao(cob.feicao("A", [Q]), crs={"type": "name", "properties": {"name": "EPSG:31983"}}), "crs_nao_suportado"),
])
def test_recusa_com_codigo_e_diz_qual_periodo(qgis_app, tmp_path, dados, codigo):
    with pytest.raises(InvalidInputError) as exc:
        ler(tmp_path, dados, "Ano final")
    assert exc.value.codigo == codigo
    assert str(exc.value).startswith(f"{codigo}: Ano final")


def test_diz_qual_feicao_falhou(qgis_app, tmp_path):
    with pytest.raises(InvalidInputError, match="Ano inicial, feição 2: "):
        ler(tmp_path, cob.colecao(cob.feicao("A", [Q]), cob.feicao("B", [LACO])))


def test_arquivo_ausente_e_json_quebrado(qgis_app, tmp_path):
    with pytest.raises(InvalidInputError) as exc:
        carregar_periodo(tmp_path / "id-secreto-inicial.geojson", "Ano inicial")
    assert exc.value.codigo == "periodo_ausente" and "secreto" not in str(exc.value)
    ruim = tmp_path / "r.geojson"
    ruim.write_text("{", encoding="utf-8")
    with pytest.raises(InvalidInputError, match="^json_invalido: Ano inicial: "):
        carregar_periodo(ruim, "Ano inicial")


def test_limites_de_feicoes_e_vertices(qgis_app, tmp_path, monkeypatch):
    dados = cob.colecao(cob.feicao("A", [Q]), cob.feicao("B", [Q]))
    monkeypatch.setattr(modulo, "MAX_FEICOES", 1)
    with pytest.raises(InvalidInputError) as exc:
        ler(tmp_path, dados)
    assert exc.value.codigo == "excesso_de_feicoes"
    monkeypatch.setattr(modulo, "MAX_FEICOES", 2)
    monkeypatch.setattr(modulo, "MAX_VERTICES", 8)
    assert len(ler(tmp_path, dados).feicoes) == 2
    monkeypatch.setattr(modulo, "MAX_VERTICES", 7)
    with pytest.raises(InvalidInputError) as exc:
        ler(tmp_path, dados)
    assert exc.value.codigo == "excesso_de_vertices"


def test_json_muito_aninhado_e_recusado_sem_derrubar(qgis_app, tmp_path):
    fundo = tmp_path / "f.geojson"
    fundo.write_text("[" * 200_000, encoding="utf-8")
    with pytest.raises(InvalidInputError) as exc:
        carregar_periodo(fundo, "Ano inicial")
    assert exc.value.codigo == "json_invalido"
