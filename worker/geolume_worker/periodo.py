"""GeoJSON de um período do Comparativo de dois anos: várias feições poligonais, cada uma com a propriedade `classe`.

Só este modelo aceita mais de uma feição. O limite do imóvel continua no arquivo principal (input_loader.py).
"""

import math
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry, QgsPointXY, QgsProject

from geolume_worker.cobertura import CLASSE_TEXTO_MAX, chave_da_classe, legenda_unificada
from geolume_worker.errors import InvalidInputError
from geolume_worker.geometry import validar_coordenadas
from geolume_worker.input_loader import conferir_crs_declarado, ler_geojson
from geolume_worker.processing import ParcelSummary

MAX_FEICOES = 2000
MAX_VERTICES = 50_000


@dataclass(frozen=True)
class Feicao:
    classe: str
    geometria: QgsGeometry


@dataclass(frozen=True)
class Periodo:
    feicoes: list[Feicao]
    crs: str


def _classe(propriedades: object) -> str:
    propriedades = propriedades if isinstance(propriedades, dict) else {}
    valor = next((v for k, v in propriedades.items() if k.strip().lower() == "classe"), None)
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise InvalidInputError("classe_ausente", 'informe a classe na propriedade "classe".')
    if not isinstance(valor, str):
        raise InvalidInputError("classe_invalida", "a classe deve ser texto.")
    valor = valor.strip()
    if len(valor) > CLASSE_TEXTO_MAX or any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in valor):
        raise InvalidInputError(
            "classe_invalida",
            f"a classe deve ter até {CLASSE_TEXTO_MAX} caracteres, sem quebras de linha nem caracteres de controle.")
    return valor


def _numero(valor: object) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def _anel(pontos: object) -> list[tuple[float, float]]:
    if not isinstance(pontos, list) or len(pontos) < 4:
        raise InvalidInputError("geometria_invalida", "o polígono é inválido (ex.: anel aberto ou autointerseção).")
    for ponto in pontos:
        if not isinstance(ponto, list) or len(ponto) < 2 or not all(map(_numero, ponto[:2])):
            raise InvalidInputError("coordenada_invalida", "as coordenadas precisam ser números (longitude, latitude).")
    anel = [(float(p[0]), float(p[1])) for p in pontos]
    if anel[0] != anel[-1]:
        raise InvalidInputError("geometria_invalida", "o polígono é inválido (ex.: anel aberto ou autointerseção).")
    validar_coordenadas(anel[:-1])
    return anel


def _geometria(dados: object) -> tuple[QgsGeometry, int]:
    """Polígono ou multipolígono, com furos permitidos, e a quantidade de vértices (sem os de fechamento)."""
    tipo = dados.get("type") if isinstance(dados, dict) else None
    if tipo not in ("Polygon", "MultiPolygon"):
        raise InvalidInputError("geometria_nao_poligonal", "a geometria precisa ser um polígono.")
    partes = [dados.get("coordinates")] if tipo == "Polygon" else dados.get("coordinates")
    if not isinstance(partes, list) or not partes or not all(isinstance(p, list) and p for p in partes):
        raise InvalidInputError("geometria_invalida", "o polígono não tem coordenadas.")
    aneis = [[_anel(anel) for anel in parte] for parte in partes]
    geometria = QgsGeometry.fromMultiPolygonXY([[[QgsPointXY(*p) for p in anel] for anel in parte] for parte in aneis])
    if not geometria.isGeosValid():
        raise InvalidInputError("geometria_invalida", "o polígono é inválido (ex.: anel aberto ou autointerseção).")
    return geometria, sum(len(anel) - 1 for parte in aneis for anel in parte)


def carregar_periodo(path: Path, rotulo: str) -> Periodo:
    """Lê e valida o arquivo; toda mensagem começa pelo rótulo do período ("Ano inicial"), nunca pelo nome do arquivo."""
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise InvalidInputError("periodo_ausente", f"{rotulo}: arquivo não encontrado.")
    onde = rotulo
    try:
        dados = ler_geojson(path)
        if not isinstance(dados, dict) or dados.get("type") != "FeatureCollection":
            raise InvalidInputError("json_invalido", "o arquivo precisa ser um GeoJSON do tipo FeatureCollection.")
        itens = dados.get("features")
        if not isinstance(itens, list) or not itens:
            raise InvalidInputError("sem_feicoes", "O GeoJSON não contém feições.")
        if len(itens) > MAX_FEICOES:
            raise InvalidInputError("excesso_de_feicoes", f"o arquivo tem mais de {MAX_FEICOES} feições.")
        crs = conferir_crs_declarado(dados)
        feicoes, vertices = [], 0
        for numero, item in enumerate(itens, start=1):
            onde = f"{rotulo}, feição {numero}"
            item = item if isinstance(item, dict) else {}
            classe = _classe(item.get("properties"))
            geometria, quantidade = _geometria(item.get("geometry"))
            vertices += quantidade
            if vertices > MAX_VERTICES:
                onde = rotulo
                raise InvalidInputError("excesso_de_vertices", f"o arquivo excede {MAX_VERTICES} vértices.")
            feicoes.append(Feicao(classe, geometria))
    except InvalidInputError as exc:
        raise InvalidInputError(exc.codigo, f"{onde}: {exc.mensagem}") from exc
    return Periodo(feicoes, crs)


@dataclass(frozen=True)
class Comparativo:
    """O que os dois quadros desenham: classes (nome, cor) comuns e, por ano, (índice da classe, geometria em UTM)."""

    classes: list[tuple[str, str]]
    inicial: list[tuple[int, QgsGeometry]]
    final: list[tuple[int, QgsGeometry]]


def comparar_periodos(inicial: Periodo, final: Periodo, summary: ParcelSummary) -> Comparativo:
    """Junta as classes dos dois anos e leva as coberturas para a projeção do imóvel. Só visual: nada é medido."""
    classes = legenda_unificada((f.classe for f in inicial.feicoes), (f.classe for f in final.feicoes))
    indices = {chave_da_classe(nome): i for i, (nome, _) in enumerate(classes)}
    quadros = []
    for rotulo, periodo in (("Ano inicial", inicial), ("Ano final", final)):
        para_utm = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(periodo.crs), QgsCoordinateReferenceSystem(f"EPSG:{summary.epsg}"),
            QgsProject.instance().transformContext())
        quadro = []
        for feicao in periodo.feicoes:
            geometria = QgsGeometry(feicao.geometria)
            geometria.transform(para_utm)
            quadro.append((indices[chave_da_classe(feicao.classe)], geometria))
        if not any(geometria.intersects(summary.geometry_utm) for _, geometria in quadro):
            raise InvalidInputError("periodo_fora_do_imovel", f"{rotulo}: a cobertura não alcança o imóvel.")
        quadros.append(quadro)
    return Comparativo(classes, *quadros)
