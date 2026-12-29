"""Classes do Comparativo de dois anos: nomes, legenda única e cores iguais nos dois quadros (sem QGIS)."""

import json
from pathlib import Path

import pytest

from geolume_worker.cobertura import CLASSES_MAX, CORES_CONHECIDAS, CORES_RESERVA, chave_da_classe, legenda_unificada

FIXTURE = Path(__file__).parent / "fixtures" / "classes_cobertura.json"


@pytest.mark.parametrize("caso", json.loads(FIXTURE.read_text(encoding="utf-8")), ids=lambda c: c["nome"])
def test_legenda_unificada_igual_a_do_navegador(caso):
    assert [list(item) for item in legenda_unificada(caso["inicial"], caso["final"])] == caso["legenda"]


def test_a_mesma_classe_com_outra_grafia_e_uma_so():
    assert chave_da_classe("  FORMAÇÃO   florestal ") == chave_da_classe("Formacao Florestal")


def test_cores_nunca_se_repetem_mesmo_com_o_maximo_de_classes_desconhecidas():
    assert len(CORES_RESERVA) >= CLASSES_MAX
    todas = [*CORES_CONHECIDAS.values(), *CORES_RESERVA]
    assert len(set(todas)) == len(todas)
    cores = [cor for _, cor in legenda_unificada([f"Classe {i}" for i in range(CLASSES_MAX)], [])]
    assert len(set(cores)) == CLASSES_MAX


def test_classes_demais_somando_os_dois_anos_sao_recusadas():
    from geolume_worker.errors import InvalidInputError

    metade = CLASSES_MAX // 2 + 1
    with pytest.raises(InvalidInputError) as exc:
        legenda_unificada([f"A{i}" for i in range(metade)], [f"B{i}" for i in range(metade)])
    assert exc.value.codigo == "excesso_de_classes"
