"""Funções geométricas puras (sem QGIS)."""

import math
from dataclasses import dataclass

from geolume_worker.errors import InvalidInputError

# SIRGAS 2000 / UTM: sul 31978..31985 (fusos 18..25), norte 31972..31977 (fusos 17..22).
_FUSOS_SUL = range(18, 26)
_FUSOS_NORTE = range(17, 23)


_COBERTURA = "cobertura SIRGAS 2000 / UTM aceita: fusos 17N a 22N e 18S a 25S"


def _graus(valor: float) -> str:
    """Até 6 casas, sem ruído do float nem zeros à direita: 10.004999999999999 → 10.005."""
    return f"{valor:.6f}".rstrip("0").rstrip(".")


def _epsg_coberto(lon: float, lat: float) -> int | None:
    fuso = int(math.floor((lon + 180.0) / 6.0)) + 1
    if lat < 0 and fuso in _FUSOS_SUL:
        return 31960 + fuso
    if lat >= 0 and fuso in _FUSOS_NORTE:
        return 31955 + fuso
    return None


def utm_epsg_for(lon: float, lat: float) -> int:
    epsg = _epsg_coberto(lon, lat)
    if epsg is None:
        raise InvalidInputError(
            "fora_da_cobertura",
            f"O centro do polígono (longitude {_graus(lon)}°, latitude {_graus(lat)}°) está fora da {_COBERTURA}.",
        )
    return epsg


def validar_coordenadas(anel: list[tuple[float, float]]) -> None:
    """Vértices (lon, lat) geográficos: primeiro os limites da Terra, depois a cobertura UTM, um a um."""
    for i, (lon, lat) in enumerate(anel, start=1):
        if not -90.0 <= lat <= 90.0:
            raise InvalidInputError(
                "coordenada_invalida",
                f"Latitude {_graus(lat)}° no vértice {i} fora do intervalo de -90° a 90°. "
                "Confira se as coordenadas estão na ordem longitude, latitude.",
            )
        if not -180.0 <= lon <= 180.0:
            raise InvalidInputError(
                "coordenada_invalida", f"Longitude {_graus(lon)}° no vértice {i} fora do intervalo de -180° a 180°."
            )
    for i, (lon, lat) in enumerate(anel, start=1):
        if _epsg_coberto(lon, lat) is None:
            raise InvalidInputError(
                "fora_da_cobertura",
                f"O vértice {i} (longitude {_graus(lon)}°, latitude {_graus(lat)}°) está fora da {_COBERTURA}.",
            )


def arredondar(valor: float, casas: int = 0) -> float:
    """Arredonda a `casas` decimais com metade para cima (afastando do zero), como no texto escrito.

    O `round()` do Python vai ao par (2,5 → 2) e os PDFs do projeto arredondam metade para cima.
    O round(…, 6) tira o ruído do float antes do floor: 2,675 (guardado como 2,67499…) vira 2,68.
    """
    escala = 10 ** casas
    unidades = math.floor(round(abs(valor) * escala, 6) + 0.5)
    return math.copysign(unidades / escala, valor)


def grid_azimuth_deg(e1: float, n1: float, e2: float, n2: float) -> float:
    return math.degrees(math.atan2(e2 - e1, n2 - n1)) % 360.0


def format_dms(deg: float) -> str:
    total_s = int(arredondar(deg * 3600)) % (360 * 3600)
    graus, resto = divmod(total_s, 3600)
    minutos, segundos = divmod(resto, 60)
    return f"{graus}°{minutos:02d}'{segundos:02d}\""


_HEMISFERIOS = {"lat": ("S", "N"), "lon": ("O", "L")}


def format_gms(valor: float, eixo: str, casas: int = 2) -> str:
    """Latitude ("lat") ou longitude ("lon") em GMS com hemisfério S/N ou O/L; segundos com `casas` decimais."""
    if eixo not in _HEMISFERIOS:
        raise ValueError(f"eixo inválido: {eixo}")
    # Arredonda em frações de segundo inteiras (metade para cima): 59,995" vira o minuto seguinte, nunca 60".
    # O round(…, 6) tira o ruído do float antes do floor.
    por_segundo = 10 ** casas
    unidades = math.floor(round(abs(valor) * 3600 * por_segundo, 6) + 0.5)
    graus, resto = divmod(unidades, 3600 * por_segundo)
    minutos, resto = divmod(resto, 60 * por_segundo)
    segundos, fracao = divmod(resto, por_segundo)
    hemisferio = _HEMISFERIOS[eixo][0 if valor < 0 and unidades else 1]  # zero arredondado é N/L
    decimais = f".{fracao:0{casas}d}" if casas else ""
    return f"{graus}°{minutos:02d}'{segundos:02d}{decimais}\" {hemisferio}"


# Intervalos "redondos" da grade de coordenadas, em segundos: de 0,01" a 10°.
INTERVALOS_GRADE_S = (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600,
                      7200, 18000, 36000)


def intervalo_grade(extensao_graus: float, max_intervalos: int = 6) -> float:
    """Menor intervalo redondo (em graus) que divide a extensão em no máximo `max_intervalos` partes."""
    if not math.isfinite(extensao_graus) or extensao_graus <= 0:
        raise ValueError(f"extensão inválida: {extensao_graus}")
    extensao_s = extensao_graus * 3600
    for intervalo in INTERVALOS_GRADE_S:
        if extensao_s / intervalo <= max_intervalos:
            return intervalo / 3600
    return INTERVALOS_GRADE_S[-1] / 3600


def fuso_utm(epsg: int) -> tuple[int, str]:
    """Fuso e hemisfério de um EPSG SIRGAS 2000 / UTM suportado (inverso de utm_epsg_for)."""
    if epsg - 31960 in _FUSOS_SUL:
        return epsg - 31960, "Sul"
    if epsg - 31955 in _FUSOS_NORTE:
        return epsg - 31955, "Norte"
    raise ValueError(f"EPSG fora dos fusos SIRGAS 2000 / UTM suportados: {epsg}")


def denominador_legivel(calculado: float) -> int:
    """Denominador da escala arredondado para cima com 2 dígitos significativos (173 412 → 180 000).

    Para cima: o mapa só se afasta, e o polígono continua cabendo.
    """
    if not math.isfinite(calculado) or calculado <= 0:
        raise ValueError(f"escala inválida: {calculado}")
    calculado = max(round(calculado, 6), 1)  # tira o ruído do float antes do ceil
    passo = 10 ** max(int(math.floor(math.log10(calculado))) - 1, 0)
    return math.ceil(calculado / passo) * passo


def formatar_escala(denominador: int) -> str:
    """1:180.000 — ponto como separador de milhar."""
    return f"1:{denominador:,}".replace(",", ".")


@dataclass(frozen=True)
class Vertex:
    id: str
    e: float
    n: float
    azimute: str
    distancia_m: float


def _mesmo_ponto(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return arredondar(a[0], 3) == arredondar(b[0], 3) and arredondar(a[1], 3) == arredondar(b[1], 3)


def vertex_table(ring: list[tuple[float, float]]) -> list[Vertex]:
    """Tabela V1..Vn; aceita anel com ponto de fechamento e remove duplicados consecutivos."""
    pontos: list[tuple[float, float]] = []
    for p in ring:
        if not pontos or not _mesmo_ponto(p, pontos[-1]):
            pontos.append((p[0], p[1]))
    if len(pontos) > 1 and _mesmo_ponto(pontos[0], pontos[-1]):
        pontos.pop()

    vertices = []
    for i, (e, n) in enumerate(pontos):
        e2, n2 = pontos[(i + 1) % len(pontos)]
        vertices.append(
            Vertex(
                id=f"V{i + 1}",
                e=arredondar(e, 2),
                n=arredondar(n, 2),
                azimute=format_dms(grid_azimuth_deg(e, n, e2, n2)),
                distancia_m=arredondar(math.hypot(e2 - e, n2 - n), 2),
            )
        )
    return vertices
