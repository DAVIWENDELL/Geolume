"""Classes de cobertura do Comparativo de dois anos: nomes, cores e legenda única dos dois quadros. Sem QGIS.

O navegador usa as mesmas regras (web/js/cobertura.js); tests/fixtures/classes_cobertura.json confere os dois lados.
"""

import unicodedata
from collections.abc import Iterable

from geolume_worker.errors import InvalidInputError

CLASSES_MAX = 10  # o que cabe na legenda da prancha, somando os dois anos
CLASSE_TEXTO_MAX = 60

# Cores próximas das usadas pelo MapBiomas para as classes de mesmo nome; não é a paleta oficial.
CORES_CONHECIDAS = {
    "formacao florestal": "#1F8D49",
    "formacao savanica": "#7DC975",
    "floresta alagavel": "#007785",
    "campo alagado": "#519799",
    "formacao campestre": "#D6BC74",
    "pastagem": "#EDDE8E",
    "agricultura": "#E974ED",
    "silvicultura": "#7A5900",
    "area urbanizada": "#D4271E",
    "agua": "#2532E4",
}
# Classes com outros nomes: na ordem em que aparecem.
CORES_RESERVA = (
    "#8C6BB1", "#F28E2B", "#4E79A7", "#9C755F", "#FF9DA7", "#BAB0AC", "#B6992D", "#D37295", "#79706E", "#A0CBE8",
)


def chave_da_classe(nome: str) -> str:
    """Maiúsculas, acentos e espaços repetidos não criam outra classe."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", nome) if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split())


def legenda_unificada(inicial: Iterable[str], final: Iterable[str]) -> list[tuple[str, str]]:
    """(nome, cor) das classes dos dois anos, sem repetir, na ordem em que aparecem; vale a primeira grafia."""
    nomes: dict[str, str] = {}
    for nome in (*inicial, *final):
        nomes.setdefault(chave_da_classe(nome), nome)
    if len(nomes) > CLASSES_MAX:
        raise InvalidInputError(
            "excesso_de_classes",
            f"Os dois anos somam {len(nomes)} classes; o comparativo aceita até {CLASSES_MAX}.",
        )
    reserva = iter(CORES_RESERVA)
    return [(nome, CORES_CONHECIDAS.get(chave) or next(reserva)) for chave, nome in nomes.items()]
