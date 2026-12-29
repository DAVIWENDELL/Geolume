"""Comparativo de dois anos do envio ao job: campos e arquivos, armazenamento, limpeza, leitura e run_job."""

import json
from datetime import datetime, timedelta, timezone

import pytest

import coberturas as cob
import poligonos
from test_api_prancha import (  # noqa: F401 — fixtures
    ADMIN, ANA, BIA, GEOJSON, OUTRO_TENANT, _corpo, _erro, api, arquivos_em, jobs, multipart, png, saida_vazia,
)
from test_api_upload_limit import chamar
from test_celery_app import celery_module  # noqa: F401 — fixture

CAMPOS = {"legenda": "comparativo", "ano_inicial": "1985", "ano_final": "2024"}
I, F = json.dumps(cob.grade(cob.INICIAL)).encode(), json.dumps(cob.grade(cob.FINAL)).encode()


def enviar(api, campos=CAMPOS, inicial=("mapa 85.geojson", I), final=("x.GEOJSON", F), logo=None):  # noqa: F811
    arquivos = {"file": ("lote.geojson", GEOJSON), "periodo_inicial": inicial, "periodo_final": final, "logo": logo}
    return chamar(api, "/jobs/async", *multipart(campos, {k: v for k, v in arquivos.items() if v}))


# ---- Envio ----------------------------------------------------------------------------


def test_envio_guarda_os_dois_periodos_com_nome_do_job_e_os_anos_na_prancha(api):  # noqa: F811
    status, corpo, _ = enviar(api)
    assert status == 202, corpo
    job = corpo["job_id"]
    assert arquivos_em(api, "periodos") == [f"{job}-final.geojson", f"{job}-inicial.geojson"]
    pasta = api.efeitos.saida / "periodos"
    assert (pasta / f"{job}-inicial.geojson").read_bytes() == I
    assert (pasta / f"{job}-final.geojson").read_bytes() == F
    gravada = api.efeitos.jobs[0][1]["prancha"]
    assert (gravada["legenda"], gravada["ano_inicial"], gravada["ano_final"]) == ("comparativo", 1985, 2024)
    assert api.efeitos.filas[0][2] == gravada


@pytest.mark.parametrize("falta", ("inicial", "final"))
@pytest.mark.parametrize("como", (None, ("", b"")), ids=["sem-campo", "campo-vazio"])
def test_envio_sem_um_dos_periodos_e_recusado_sem_sobras(api, falta, como):  # noqa: F811
    status, corpo, _ = enviar(api, logo=("logo.png", png()), **{falta: como})
    assert status == 422
    assert corpo["detail"] == "periodo_ausente: Envie o GeoJSON do ano inicial e o do ano final."
    saida_vazia(api)


@pytest.mark.parametrize("campos", [{"ano_inicial": ""}, {"ano_final": "24"}, {"ano_inicial": "2024"}])
def test_envio_com_ano_invalido_e_recusado(api, campos):  # noqa: F811
    status, corpo, _ = enviar(api, {**CAMPOS, **campos})
    assert status == 422 and corpo["detail"].startswith("ano_invalido: ")
    saida_vazia(api)


def test_periodo_com_outra_extensao_e_recusado(api):  # noqa: F811
    status, corpo, _ = enviar(api, final=("x.zip", F))
    assert (status, corpo) == (400, {"detail": "Os arquivos dos dois anos precisam ser .geojson"})
    saida_vazia(api)


def test_periodo_acima_de_10_mb_nao_deixa_sobras(api):  # noqa: F811
    status, corpo, _ = enviar(api, final=("x.geojson", b" " * (10 * 1024 * 1024 + 1)), logo=("logo.png", png()))
    assert (status, corpo) == (413, {"detail": "Arquivo maior que 10 MB."})
    saida_vazia(api)


def test_outro_modelo_nao_guarda_periodos(api):  # noqa: F811
    status, corpo, _ = enviar(api, {"legenda": "quadros", "ano_inicial": "1985"})
    assert status == 202, corpo
    assert arquivos_em(api, "periodos") == []
    assert "ano_inicial" not in api.efeitos.jobs[0][1]["prancha"]


def test_falha_ao_enfileirar_apaga_os_periodos(api, monkeypatch):  # noqa: F811
    def cai(*args):
        raise ConnectionError("redis fora")

    monkeypatch.setattr(api.process_job, "delay", cai)
    status, _, _ = enviar(api)
    assert status == 503
    saida_vazia(api)


@pytest.mark.parametrize("codigo", ("periodo_ausente", "periodo_fora_do_imovel", "ano_invalido", "classe_ausente",
                                    "classe_invalida", "excesso_de_classes", "excesso_de_feicoes"))
def test_erro_de_periodo_chega_ao_cliente(api, codigo):  # noqa: F811
    assert api._erro_publico(f"{codigo}: Ano final: x") == f"{codigo}: Ano final: x"


# ---- Leitura (prévia do histórico e nova versão) -----------------------------------------


@pytest.fixture
def comparado(api, jobs):  # noqa: F811
    jobs.novo("t-comp", {**CAMPOS, "ano_inicial": 1985, "ano_final": 2024, "logo": False}, logo=False)
    pasta = api.efeitos.saida / "periodos"
    pasta.mkdir()
    (pasta / "job-t-comp-inicial.geojson").write_bytes(I)
    (pasta / "job-t-comp-final.geojson").write_bytes(F)
    return pasta


def test_dono_e_admin_leem_os_dois_periodos(api, comparado):  # noqa: F811
    for user in (ANA, ADMIN):
        for qual, conteudo in (("inicial", I), ("final", F)):
            resposta = api.job_periodo("t-comp", qual, user)
            assert resposta.media_type == "application/geo+json"
            assert resposta.headers["cache-control"] == "private, no-store"
            assert _corpo(resposta) == conteudo
    assert (api.job_status("t-comp", ANA)["prancha"]["ano_inicial"]) == 1985


def test_periodo_alheio_desconhecido_ou_ausente_responde_404(api, jobs, comparado, tmp_path):  # noqa: F811
    for user in (BIA, OUTRO_TENANT):
        assert _erro(lambda: api.job_periodo("t-comp", "inicial", user)) == (404, "Job não encontrado")
    indisponivel = (404, "Período não disponível")
    for task, qual in (("t-comp", "meio"), ("t-comp", "../inicial"), ("t-logo", "inicial"), ("t-antigo", "final")):
        assert _erro(lambda: api.job_periodo(task, qual, ANA)) == indisponivel
    alvo = comparado / "job-t-comp-inicial.geojson"
    alvo.unlink()
    assert _erro(lambda: api.job_periodo("t-comp", "inicial", ANA)) == indisponivel
    segredo = tmp_path / "segredo.geojson"
    segredo.write_bytes(I)
    alvo.symlink_to(segredo)
    assert _erro(lambda: api.job_periodo("t-comp", "inicial", ANA)) == indisponivel


def test_rota_do_periodo_exige_usuario(api):  # noqa: F811
    rota = next(r for r in api.app.routes if getattr(r, "path", "") == "/jobs/{task_id}/periodos/{qual}")
    assert api.current_user in {dep.call for dep in rota.dependant.dependencies}


# ---- Task, recuperação e retenção ---------------------------------------------------------


def _periodos(saida, job_id):
    return [cob.gravar(saida / "periodos" / f"{job_id}-{q}.geojson", d)
            for q, d in (("inicial", cob.grade(cob.INICIAL)), ("final", cob.grade(cob.FINAL)))]


@pytest.mark.parametrize("comecou", (True, False))
def test_task_que_falha_trata_os_periodos_como_o_geojson(celery_module, monkeypatch, tmp_path, comecou):  # noqa: F811
    """Começou: ficam para diagnóstico (retenção). Nem começou: saem com o GeoJSON."""
    def falha(*args, **kwargs):
        raise RuntimeError("x")

    monkeypatch.setattr(celery_module, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(celery_module, "run_job" if comecou else "iniciar_job", falha)
    entrada = tmp_path / "e.geojson"
    entrada.write_text("{}")
    periodos, vizinho = _periodos(tmp_path, "job-a"), _periodos(tmp_path, "job-b")
    with pytest.raises(RuntimeError):
        celery_module.process_job.run(str(entrada), "job-a", dict(CAMPOS))
    assert [p.exists() for p in periodos] == [comecou] * 2 and entrada.exists() == comecou
    assert all(p.exists() for p in vizinho)


def test_recuperacao_limpa_os_periodos_do_proprio_job(tmp_path):
    pytest.importorskip("psycopg2")
    import recuperacao

    periodos, vizinho = _periodos(tmp_path, "j1"), _periodos(tmp_path, "j1x")
    recuperacao._limpar_uploads({"id": "j1", "input_path": None}, tmp_path, logo=False)
    assert not any(p.exists() for p in periodos) and all(p.exists() for p in vizinho)


def test_retencao_inclui_os_periodos(tmp_path):
    pytest.importorskip("psycopg2")
    import retencao

    agora = datetime(2026, 10, 8, tzinfo=timezone.utc)
    _periodos(tmp_path, "j1")
    job = {"id": "j1", "status": "failed", "tenant_id": "demo", "input_filename": "l.geojson", "input_path": None,
           "completed_at": agora - timedelta(days=31)}
    plano = retencao.planejar_job(job, agora, tmp_path)
    assert plano["arquivos_candidatos"] == ["periodo_inicial", "periodo_final"]
    job.update(status="completed", completed_at=agora - timedelta(days=1))
    recente = retencao.planejar_job(job, agora, tmp_path)["arquivos"]["periodo_final"]
    assert recente == {"presente": True, "acao": "manter", "motivo": "entrada_do_historico"}


# ---- run_job --------------------------------------------------------------------------------


@pytest.fixture
def entrada(tmp_path):
    return poligonos.gerar(tmp_path / "lote.geojson", 6)


def test_run_job_gera_os_tres_artefatos_e_o_memorial_nao_muda(qgis_app, tmp_path, entrada):
    import pdf_verif
    from geolume_worker.job import run_job

    saida = tmp_path / "saida"
    _periodos(saida, "j1")
    comparado = run_job(entrada, saida, "j1", dict(CAMPOS))
    comum = run_job(entrada, saida, "j2", {"legenda": "quadros"})
    mapa = pdf_verif.texto(comparado.pdf_path)
    assert "1985" in mapa and "2024" in mapa and "Pastagem" in mapa
    assert pdf_verif.texto(comparado.memorial_path) == pdf_verif.texto(comum.memorial_path)
    a, b = (json.loads(r.json_path.read_text(encoding="utf-8")) for r in (comparado, comum))
    assert {k: a[k] for k in a if k not in ("job_id", "metricas")} == {k: b[k] for k in b if k not in ("job_id", "metricas")}


def test_run_job_recusa_periodo_ausente_ou_invalido_sem_deixar_pasta(qgis_app, tmp_path, entrada):
    from geolume_worker.errors import InvalidInputError
    from geolume_worker.job import run_job

    saida = tmp_path / "saida"
    with pytest.raises(InvalidInputError, match="^periodo_ausente: Ano inicial: "):
        run_job(entrada, saida, "j1", dict(CAMPOS))
    _periodos(saida, "j1")
    cob.gravar(saida / "periodos" / "j1-final.geojson", cob.grade(cob.FINAL, centro=(-47.0, -15.0)))
    with pytest.raises(InvalidInputError, match="^periodo_fora_do_imovel: Ano final: "):
        run_job(entrada, saida, "j1", dict(CAMPOS))
    assert not (saida / "j1").exists()
