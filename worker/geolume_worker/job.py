"""Contrato de execução de um job: usado pela CLI hoje e por uma task Celery no futuro.

Não inicializa o QGIS: quem chama mantém uma `qgis_session()` aberta (1 por processo).
"""

import json
import os
import shutil
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from geolume_worker.input_loader import load_input
from geolume_worker.layout import export_map_pdf
from geolume_worker.memorial import export_memorial_pdf
from geolume_worker.metrics import PhaseTimer, current_rss_mb, peak_rss_mb
from geolume_worker.periodo import carregar_periodo, comparar_periodos
from geolume_worker.prancha import COMPARATIVO, caminho_logo, caminhos_periodos, conferir_logo_normalizada, validar_prancha
from geolume_worker.processing import process
from geolume_worker.qgis_session import is_qgis_initialized

VERSAO_ESQUEMA = 1
FASES = ("carregar", "processar", "renderizar_pdf", "total_job")


@dataclass
class JobResult:
    job_id: str
    pdf_path: Path
    json_path: Path
    memorial_path: Path
    phases_ms: dict[str, float]
    peak_rss_mb: float
    rss_before_mb: float
    rss_after_mb: float


def run_job(
    input_path: Path, output_dir: Path, job_id: str | None = None, prancha: dict | None = None
) -> JobResult:
    """`prancha` só muda o mapa.pdf; sem ela (jobs antigos) a prancha é a padrão. No Comparativo, os dois períodos
    vêm de caminho_periodo(); área, vértices e memorial continuam sendo os do limite do imóvel."""
    if not is_qgis_initialized():
        raise RuntimeError("sessao QGIS nao inicializada")
    input_path = Path(input_path)
    job_id = job_id or uuid.uuid4().hex
    opcoes = validar_prancha(prancha)  # revalida: a fila não é confiável
    logo = None
    if opcoes.logo:
        logo = caminho_logo(output_dir, job_id)
        conferir_logo_normalizada(logo)
    job_dir = Path(output_dir) / job_id
    pdf_path = job_dir / "mapa.pdf"
    json_path = job_dir / "resultado.json"
    memorial_path = job_dir / "memorial.pdf"

    rss_before = current_rss_mb()
    timer = PhaseTimer()
    pasta_criada = False
    try:
        with timer.phase("total_job"):
            with timer.phase("carregar"):
                loaded = load_input(input_path)
                periodos = [
                    carregar_periodo(caminho, rotulo)
                    for caminho, rotulo in zip(caminhos_periodos(output_dir, job_id), ("Ano inicial", "Ano final"))
                ] if opcoes.legenda == COMPARATIVO else None
            with timer.phase("processar"):
                summary = process(loaded)
                comparativo = comparar_periodos(*periodos, summary) if periodos else None
            job_dir.mkdir(parents=True, exist_ok=True)
            pasta_criada = True
            with timer.phase("renderizar_pdf"):
                export_map_pdf(summary, pdf_path, prancha=opcoes, logo=logo, comparativo=comparativo)
                export_memorial_pdf(summary, memorial_path)
        phases_ms = {fase: timer.phases_ms[fase] for fase in FASES}

        result = JobResult(
            job_id=job_id,
            pdf_path=pdf_path,
            json_path=json_path,
            memorial_path=memorial_path,
            phases_ms=phases_ms,
            peak_rss_mb=round(peak_rss_mb(), 1),
            rss_before_mb=round(rss_before, 1),
            rss_after_mb=round(current_rss_mb(), 1),
        )
        resultado = {
            "versao_esquema": VERSAO_ESQUEMA,
            "job_id": job_id,
            "entrada": input_path.name,
            "propriedades": summary.properties,
            "pdf_memorial": str(memorial_path.name),
            "crs_saida": f"EPSG:{summary.epsg}",
            "area_ha": summary.area_ha,
            "perimetro_m": summary.perimetro_m,
            "vertices": [asdict(v) for v in summary.vertices],
            "metricas": {
                "fases_ms": phases_ms,
                "pico_rss_mb": result.peak_rss_mb,
                "rss_antes_mb": result.rss_before_mb,
                "rss_depois_mb": result.rss_after_mb,
            },
        }
        _gravar_duravel(json_path, json.dumps(resultado, ensure_ascii=False, indent=2))
        # Os 3 artefatos e as entradas das pastas no disco antes de o chamador gravar completed no banco.
        for caminho in (pdf_path, memorial_path, job_dir, job_dir.parent):
            _sincronizar(caminho)
    except Exception:
        # Só o que veio depois do mkdir: nenhum mapa.pdf, memorial.pdf ou resultado.json parcial.
        if pasta_criada:
            shutil.rmtree(job_dir, ignore_errors=True)
        raise
    return result


def _sincronizar(caminho: Path) -> None:
    """fsync de um arquivo ou pasta já gravados (a pasta persiste as entradas criadas nela)."""
    fd = os.open(caminho, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _gravar_duravel(destino: Path, texto: str) -> None:
    """Temporário na mesma pasta + fsync + os.replace: quem lê o nome final nunca vê um arquivo pela metade."""
    temporario = destino.with_name(f".{destino.name}.tmp")
    with temporario.open("w", encoding="utf-8") as arquivo:
        arquivo.write(texto)
        arquivo.flush()
        os.fsync(arquivo.fileno())
    os.replace(temporario, destino)
