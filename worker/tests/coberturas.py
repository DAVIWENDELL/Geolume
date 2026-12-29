"""Cobertura sintética de dois anos para o Comparativo: grade de quadrados classificados em volta do lote de poligonos.py."""

import json
from pathlib import Path

from poligonos import CENTRO, RAIO_GRAUS

FLORESTA, SAVANA, ALAGAVEL, CAMPO, PASTO = (
    "Formação Florestal", "Formação Savânica", "Floresta Alagável", "Campo Alagado", "Pastagem")
# Linhas de norte a sul; o ano final troca floresta e savana por pastagem.
INICIAL = [[FLORESTA, FLORESTA, SAVANA], [FLORESTA, ALAGAVEL, SAVANA], [CAMPO, ALAGAVEL, SAVANA]]
FINAL = [[FLORESTA, PASTO, PASTO], [PASTO, ALAGAVEL, SAVANA], [CAMPO, ALAGAVEL, PASTO]]


def quadrado(lon: float, lat: float, lado: float) -> list[list[float]]:
    return [[lon, lat], [lon + lado, lat], [lon + lado, lat + lado], [lon, lat + lado], [lon, lat]]


def feicao(classe, aneis, chave: str = "classe") -> dict:
    return {"type": "Feature", "properties": {chave: classe}, "geometry": {"type": "Polygon", "coordinates": aneis}}


def colecao(*feicoes: dict, **extra) -> dict:
    return {"type": "FeatureCollection", "features": list(feicoes), **extra}


def grade(classes: list[list[str]], centro=CENTRO, raio: float = RAIO_GRAUS) -> dict:
    lado = raio * 3 / len(classes)
    return colecao(*(
        feicao(nome, [quadrado(centro[0] - raio * 1.5 + c * lado, centro[1] + raio * 1.5 - (linha + 1) * lado, lado)])
        for linha, nomes in enumerate(classes) for c, nome in enumerate(nomes)
    ))


def gravar(destino: Path, dados: dict) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return destino
