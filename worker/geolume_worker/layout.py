"""Layout de impressão A4 exportado para PDF: os três originais e as molduras de molduras.py."""

import math
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsFeature,
    QgsFillSymbol,
    QgsLayoutExporter,
    QgsLayoutItem,
    QgsLayoutItemLabel,
    QgsLayoutItemMap,
    QgsLayoutItemPage,
    QgsLayoutItemPicture,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsNumericFormatContext,
    QgsPathResolver,
    QgsPrintLayout,
    QgsProject,
    QgsRenderContext,
    QgsSymbolLayerUtils,
    QgsTextFormat,
    QgsTextRenderer,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QColor, QFont

from geolume_worker.camadas import alfa8, estilo_por_id
from geolume_worker.medida import cortar_para_caber, linhas_que_cabem, medir, quebrar_por_largura
from geolume_worker.molduras import MOLDURAS, Caixa, Moldura
from geolume_worker.prancha import Prancha
from geolume_worker.processing import ParcelSummary
from geolume_worker.texto import informado, texto_literal

TITULO_PADRAO = "GeoLume — Mapa de Localização"
_SETA_NORTE = "arrows/NorthArrow_02.svg"
# Cabeçalho: título e responsável à esquerda, logo à direita, tudo acima do mapa (y = 25).
_CABECALHO_LARGURA = 222
_LOGO_POSICAO, _LOGO_TAMANHO = (237, 5), (50, 17)
_FONTE_MINIMA = 6
# Zonas da página (mm). Nada passa da margem de 5 mm: a tabela e o aviso param em LIMITE_INFERIOR.
MARGEM = 5
PAGINA = (297, 210)
LIMITE_INFERIOR = PAGINA[1] - MARGEM
COLUNA_DIREITA = (218, 287)
TABELA_X, TABELA_Y = 10, 160
FAIXA_INFERIOR = (117, 210, 153, 205)  # x0, x1, y0, y1: abaixo do mapa, à direita da tabela
_FONTE_TABELA = 7
_FONTE_PROPRIEDADES = 8
_VERDE, _VERDE_CLARO, _CINZA = "#093D30", "#EEF5F1", "#5C6C65"


def _formatar(label: QgsLayoutItemLabel, tamanho: float, cor: str | None = None) -> None:
    formato = QgsTextFormat()
    formato.setFont(QFont("DejaVu Sans"))
    formato.setSize(tamanho)
    if cor:
        formato.setColor(QColor(cor))
    label.setTextFormat(formato)
    label.adjustSizeToText()


def _label(
    layout: QgsPrintLayout, texto: str, tamanho: float, x: float, y: float, cor: str | None = None
) -> QgsLayoutItemLabel:
    label = QgsLayoutItemLabel(layout)
    label.setText(texto_literal(texto))  # nunca avaliado como expressão QGIS
    _formatar(label, tamanho, cor)
    label.attemptMove(QgsLayoutPoint(x, y))
    layout.addLayoutItem(label)
    return label


def _label_ajustado(
    layout: QgsPrintLayout, texto: str, tamanho: float, x: float, y: float, altura_max: float,
    largura: float = _CABECALHO_LARGURA, cor: str | None = None,
) -> QgsLayoutItemLabel:
    """Rótulo do cabeçalho: diminui a fonte até caber; no limite, quebra nas palavras."""
    label = _label(layout, texto, tamanho, x, y, cor)
    while label.sizeWithUnits().width() > largura and tamanho > _FONTE_MINIMA:
        tamanho -= 1
        _formatar(label, tamanho, cor)
    if label.sizeWithUnits().width() > largura:
        label.attemptResize(QgsLayoutSize(largura, altura_max))
    return label


def _simbolo(prancha: Prancha) -> QgsFillSymbol:
    """Cores da prancha, espessura do estilo e alfa8 no preenchimento (o navegador usa alfa8 / 255)."""
    def rgb(cor: str) -> str:
        return ",".join(str(int(cor[i:i + 2], 16)) for i in (1, 3, 5))

    return QgsFillSymbol.createSimple({
        "color": f"{rgb(prancha.cor_preenchimento)},{alfa8(prancha.alfa_preenchimento)}",
        "outline_color": f"{rgb(prancha.cor_contorno)},255",  # contorno sempre opaco
        "outline_width": str(estilo_por_id(prancha.estilo).espessura_mm),
        "outline_width_unit": "MM",
    })


def _amostra(layout: QgsPrintLayout, prancha: Prancha, x: float, y: float) -> None:
    amostra = QgsLayoutItemShape(layout)
    amostra.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    amostra.setSymbol(_simbolo(prancha))
    amostra.attemptMove(QgsLayoutPoint(x, y))
    amostra.attemptResize(QgsLayoutSize(8, 5))
    layout.addLayoutItem(amostra)
    _label(layout, "Limite do imóvel", 8, x + 11, y)


def _legenda(layout: QgsPrintLayout, prancha: Prancha, x: float, y: float) -> None:
    _label(layout, "Legenda", 9, x, y)
    _amostra(layout, prancha, x, y + 7)


def _logo(layout: QgsPrintLayout, logo: Path, posicao: tuple[float, float] = _LOGO_POSICAO) -> None:
    figura = QgsLayoutItemPicture(layout)
    figura.setPicturePath(str(logo), Qgis.PictureFormat.Raster)
    figura.setResizeMode(QgsLayoutItemPicture.ResizeMode.Zoom)  # cabe no quadro sem distorcer
    figura.setPictureAnchor(QgsLayoutItem.ReferencePoint.UpperRight)
    figura.attemptMove(QgsLayoutPoint(*posicao))
    figura.attemptResize(QgsLayoutSize(*_LOGO_TAMANHO))
    layout.addLayoutItem(figura)


def _metadata_lines(properties: dict[str, object]) -> list[str]:
    labels = {
        "nome_imovel": "Imóvel",
        "proprietario": "Proprietário",
        "municipio": "Município",
        "uf": "UF",
        "matricula": "Matrícula",
        "tipo": "Tipo",
    }
    linhas = []
    for chave, rotulo in labels.items():
        valor = informado(properties.get(chave))
        if valor:
            linhas.append(f"{rotulo}: {valor}")
    return linhas


_CABECALHO_TABELA = [
    "Vértice        E (m)          N (m)        Azimute       Dist. (m)",
    "────────────────────────────────────────────────────────────────────",
]


def _linhas_tabela(summary: ParcelSummary) -> list[str]:
    return [
        f"{vertice.id:<8} {vertice.e:>12.2f} {vertice.n:>12.2f} "
        f"{vertice.azimute:>14} {vertice.distancia_m:>10.2f}"
        for vertice in summary.vertices
    ]


def _aviso_tabela(exibidas: int, total: int) -> str:
    return f"Exibidos {exibidas} de {total} vértices. Demais vértices no memorial descritivo."


def _tabela_vertices(layout: QgsPrintLayout, summary: ParcelSummary) -> None:
    """Só as linhas que cabem até LIMITE_INFERIOR; as demais ficam no memorial, com aviso."""
    linhas = _linhas_tabela(summary)
    altura = LIMITE_INFERIOR - TABELA_Y
    exibidas = linhas_que_cabem(layout, _CABECALHO_TABELA, linhas, _FONTE_TABELA, altura)
    aviso = None
    if exibidas < len(linhas):
        # O próprio aviso ocupa espaço: recalcula descontando a altura dele.
        altura -= medir(layout, _aviso_tabela(len(linhas), len(linhas)), _FONTE_TABELA)[1] + 1
        exibidas = linhas_que_cabem(layout, _CABECALHO_TABELA, linhas, _FONTE_TABELA, altura)
        aviso = _aviso_tabela(exibidas, len(linhas))
    tabela = _label(layout, "\n".join(_CABECALHO_TABELA + linhas[:exibidas]), _FONTE_TABELA, TABELA_X, TABELA_Y)
    if aviso:
        fim = tabela.positionWithUnits().y() + tabela.sizeWithUnits().height()
        _label(layout, aviso, _FONTE_TABELA, TABELA_X, fim + 1)


def _norte(layout: QgsPrintLayout, mapa: QgsLayoutItemMap, caixa: Caixa, cor: str | None = None) -> None:
    seta = QgsLayoutItemPicture(layout)
    seta.setPicturePath(QgsSymbolLayerUtils.svgSymbolNameToPath(_SETA_NORTE, QgsPathResolver()))
    seta.setLinkedMap(mapa)
    if cor:
        seta.setSvgFillColor(QColor(cor))  # sem cor, o "N" sai branco sobre branco
    seta.attemptMove(QgsLayoutPoint(*caixa[:2]))
    seta.attemptResize(QgsLayoutSize(*caixa[2:]))
    layout.addLayoutItem(seta)


def _barra_de_escala(
    layout: QgsPrintLayout, mapa: QgsLayoutItemMap, x: float, y: float, larguras: tuple[float, float],
    segmentos: int = 4, fonte: float | None = None,
) -> QgsLayoutItemScaleBar:
    escala = QgsLayoutItemScaleBar(layout)
    escala.setStyle("Single Box")
    escala.setLinkedMap(mapa)
    escala.applyDefaultSize()
    if fonte:
        formato = QgsTextFormat()
        formato.setFont(QFont("DejaVu Sans"))
        formato.setSize(fonte)
        escala.setTextFormat(formato)
        escala.setHeight(2)
    # FitWidth depois do tamanho padrão: mantém a barra legível de lotes de 1 m² a 100 000 ha.
    escala.setNumberOfSegmentsLeft(0)
    escala.setSegmentSizeMode(Qgis.ScaleBarSegmentSizeMode.FitWidth)
    # Menos segmentos quando os números não cabem entre as marcas (ex.: "0 100200300400 m").
    for tentativa in range(segmentos, 1, -1):
        escala.setNumberOfSegments(tentativa)
        # O QGIS só recalcula o segmento do FitWidth quando as larguras são definidas.
        escala.setMinimumBarWidth(larguras[0])
        escala.setMaximumBarWidth(larguras[1])
        escala.update()
        if _numeros_da_escala_cabem(escala, tentativa):
            break
    escala.attemptMove(QgsLayoutPoint(x, y))
    layout.addLayoutItem(escala)
    return escala


_FOLGA_ESCALA_MM = 1.5  # espaço em branco mínimo entre dois números vizinhos da barra


def _numeros_da_escala_cabem(escala: QgsLayoutItemScaleBar, segmentos: int) -> bool:
    """Cada número fica centrado na sua marca: o maior deles mais a folga cabe em um segmento."""
    contexto = QgsRenderContext()
    contexto.setScaleFactor(1)  # unidades do pintor = mm
    contexto_numerico = QgsNumericFormatContext()
    formato = escala.numericFormat()
    textos = [formato.formatDouble(i * escala.unitsPerSegment(), contexto_numerico) for i in range(segmentos + 1)]
    maior = max(QgsTextRenderer.textWidth(contexto, escala.textFormat(), [t]) for t in textos)
    # Mapa em UTM (metros): 1 mm do papel vale escala/1000 metros.
    metros_por_mm = escala.linkedMap().scale() / 1000
    segmento_mm = escala.unitsPerSegment() * escala.mapUnitsPerScaleBarUnit() / metros_por_mm
    return segmento_mm >= maior + _FOLGA_ESCALA_MM


def _retangulo(layout: QgsPrintLayout, caixa: Caixa, fundo: str, contorno: str | None) -> None:
    forma = QgsLayoutItemShape(layout)
    forma.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    forma.setSymbol(QgsFillSymbol.createSimple({
        "color": fundo, "outline_color": contorno or fundo, "outline_width": "0.25", "outline_width_unit": "MM",
        "outline_style": "solid" if contorno else "no",
    }))
    forma.attemptMove(QgsLayoutPoint(*caixa[:2]))
    forma.attemptResize(QgsLayoutSize(*caixa[2:]))
    layout.addLayoutItem(forma)


def _quadro(layout: QgsPrintLayout, moldura: Moldura, caixa: Caixa, titulo: str) -> Caixa:
    """Desenha o quadro com o título e devolve a área livre dentro dele."""
    x, y, largura, altura = caixa
    _retangulo(layout, caixa, _VERDE_CLARO if moldura.moderna else "#FFFFFF", None if moldura.moderna else "#000000")
    _label(layout, titulo, 9, x + 2, y + 1.5, _VERDE if moldura.moderna else None)
    return x + 2, y + 7.5, largura - 4, altura - 9


def _linhas_no_quadro(layout: QgsPrintLayout, area: Caixa, linhas: list[str]) -> None:
    for indice, linha in enumerate(linhas):
        _label(layout, cortar_para_caber(layout, linha, _FONTE_PROPRIEDADES, area[2]), _FONTE_PROPRIEDADES,
               area[0], area[1] + indice * 4.5)


def _tabela_no_quadro(layout: QgsPrintLayout, area: Caixa, summary: ParcelSummary) -> None:
    """Tabela completa se couber na largura; em coluna estreita, só as coordenadas. O resto fica no memorial."""
    x, y, largura, altura = area
    cabecalho, linhas = _CABECALHO_TABELA, _linhas_tabela(summary)
    if medir(layout, "\n".join(cabecalho + linhas), _FONTE_TABELA)[0] > largura:
        cabecalho = ["Vértice        E (m)              N (m)"]
        linhas = [f"{v.id:<8} {v.e:>12.2f} {v.n:>14.2f}" for v in summary.vertices]
    exibidas = linhas_que_cabem(layout, cabecalho, linhas, _FONTE_TABELA, altura)
    aviso = ""
    if exibidas < len(linhas):
        def quebrado(k: int) -> str:
            return "\n".join(quebrar_por_largura(layout, _aviso_tabela(k, len(linhas)), _FONTE_TABELA, largura))

        altura -= medir(layout, quebrado(len(linhas)), _FONTE_TABELA)[1] + 1
        exibidas = linhas_que_cabem(layout, cabecalho, linhas, _FONTE_TABELA, altura)
        aviso = quebrado(exibidas)
    tabela = _label(layout, "\n".join(cabecalho + linhas[:exibidas]), _FONTE_TABELA, x, y)
    if aviso:
        _label(layout, aviso, _FONTE_TABELA, x, y + tabela.sizeWithUnits().height() + 1, _CINZA)


def _orientacao_no_quadro(layout: QgsPrintLayout, area: Caixa, mapa: QgsLayoutItemMap) -> None:
    x, y, largura, altura = area
    texto = f"Escala 1:{mapa.scale():,.0f}".replace(",", ".")
    if altura >= 40:  # quadro alto: norte em cima, escala embaixo
        _norte(layout, mapa, (x + largura / 2 - 8, y, 16, 20), "#000000")
        _label(layout, texto, _FONTE_PROPRIEDADES, x, y + 23)
        x_barra, y_barra = x, y + 29
    else:
        _norte(layout, mapa, (x, y + 1, 14, 17), "#000000")
        _label(layout, texto, _FONTE_PROPRIEDADES, x + 17, y)
        x_barra, y_barra = x + 17, y + 6
    maxima = x + largura - x_barra - 10  # folga do último número, centrado no fim da barra
    _barra_de_escala(layout, mapa, x_barra, y_barra, (maxima * 0.45, maxima), segmentos=2, fonte=7)


def _montar_moldura(
    layout: QgsPrintLayout, mapa: QgsLayoutItemMap, moldura: Moldura, summary: ParcelSummary, title: str,
    prancha: Prancha, logo: Path | None,
) -> None:
    direita = moldura.pagina[0] - 8
    largura = direita - 8 - (_LOGO_TAMANHO[0] + 4 if logo else 0)
    recuo, cor = 0, None
    if moldura.moderna:
        _retangulo(layout, (8, 6, largura, 18), _VERDE, None)
        recuo, cor = 4, "#FFFFFF"
    _label_ajustado(layout, title, 16, 8 + recuo, 8, 8.5, largura - 2 * recuo, cor)
    if prancha.responsavel:
        _label_ajustado(layout, f"Responsável técnico: {prancha.responsavel}", 9, 8 + recuo, 17, 6.5, largura - 2 * recuo, cor)
    if logo is not None:
        _logo(layout, logo, (direita - _LOGO_TAMANHO[0], 6))

    _linhas_no_quadro(layout, _quadro(layout, moldura, moldura.imovel, "Dados do imóvel"),
                      _metadata_lines(summary.properties) or ["Não informados no arquivo."])
    vertices = f"Vértices: {len(summary.vertices)}" + ("" if moldura.tabela else " (lista no memorial)")
    _linhas_no_quadro(layout, _quadro(layout, moldura, moldura.tecnico, "Dados técnicos"), [
        f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}", f"Área: {summary.area_ha:.4f} ha",
        f"Perímetro: {summary.perimetro_m:.2f} m", vertices,
    ])
    area = _quadro(layout, moldura, moldura.legenda, "Legenda")
    _retangulo(layout, (area[0], area[1], 8, 5), "#FFFFFF", None)  # mesma cor do mapa, também em quadro colorido
    _amostra(layout, prancha, area[0], area[1])
    _orientacao_no_quadro(layout, _quadro(layout, moldura, moldura.orientacao, "Norte e escala"), mapa)
    if moldura.tabela:
        _tabela_no_quadro(layout, _quadro(layout, moldura, moldura.tabela, "Tabela de vértices"), summary)


def montar_mapa(
    summary: ParcelSummary,
    title: str = TITULO_PADRAO,
    *,
    prancha: Prancha | None = None,
    logo: Path | None = None,
) -> tuple[QgsProject, QgsPrintLayout]:
    """Monta a prancha; o chamador guarda o projeto enquanto usar o layout."""
    prancha = prancha or Prancha()
    if prancha.projeto:
        title = f"{prancha.projeto} — Mapa de Localização"
    # Projeto próprio por chamada: nenhum estado compartilhado entre jobs via QgsProject.instance().
    project = QgsProject()
    layer = QgsVectorLayer(f"Polygon?crs=EPSG:{summary.epsg}", "Lote", "memory")
    feature = QgsFeature()
    feature.setGeometry(summary.geometry_utm)
    layer.dataProvider().addFeatures([feature])
    layer.updateExtents()
    layer.renderer().setSymbol(_simbolo(prancha))
    project.addMapLayer(layer)
    project.setCrs(layer.crs())

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    moldura = MOLDURAS.get(prancha.legenda)
    retrato = moldura is not None and moldura.pagina[0] < moldura.pagina[1]
    orientacao = QgsLayoutItemPage.Orientation
    layout.pageCollection().page(0).setPageSize("A4", orientacao.Portrait if retrato else orientacao.Landscape)

    mapa = QgsLayoutItemMap(layout)
    x, y, largura, altura = moldura.mapa if moldura else (10, 25, 200, 125)
    mapa.attemptMove(QgsLayoutPoint(x, y))
    mapa.attemptResize(QgsLayoutSize(largura, altura))
    mapa.setCrs(layer.crs())
    mapa.setLayers([layer])
    extent = summary.geometry_utm.boundingBox()
    extent.scale(1.2)
    mapa.zoomToExtent(extent)
    mapa.setFrameEnabled(True)
    layout.addLayoutItem(mapa)
    if moldura:
        # Escala redonda (dois algarismos), sempre para cima: o polígono continua inteiro no quadro.
        passo = 10 ** max(0, math.floor(math.log10(mapa.scale())) - 1)
        mapa.setScale(math.ceil(mapa.scale() / passo) * passo)
        _montar_moldura(layout, mapa, moldura, summary, title, prancha, logo)
        return project, layout

    _label_ajustado(layout, title, 18, 10, 8, altura_max=8.5)
    if prancha.responsavel:
        _label_ajustado(layout, f"Responsável técnico: {prancha.responsavel}", 9, 10, 17, altura_max=7)
    if logo is not None:
        _logo(layout, logo)
    largura_coluna = COLUNA_DIREITA[1] - COLUNA_DIREITA[0]
    for indice, texto in enumerate(_metadata_lines(summary.properties)):
        # Valor longo do GeoJSON é cortado só aqui; inteiro no memorial e no resultado.json.
        texto = cortar_para_caber(layout, texto, _FONTE_PROPRIEDADES, largura_coluna)
        _label(layout, texto, _FONTE_PROPRIEDADES, COLUNA_DIREITA[0], 68 + indice * 8)
    _label(
        layout,
        f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}\n"
        f"Área: {summary.area_ha:.4f} ha\n"
        f"Perímetro: {summary.perimetro_m:.2f} m\n"
        f"Vértices: {len(summary.vertices)}",
        10,
        218,
        120,
    )

    _norte(layout, mapa, (240, 25, 20, 25))
    escala = _barra_de_escala(layout, mapa, 218, 155, (30, 60))

    _label(layout, "Tabela de vértices", 9, 10, 153)
    _tabela_vertices(layout, summary)
    if prancha.legenda == "lateral":
        _legenda(layout, prancha, COLUNA_DIREITA[0], escala.positionWithUnits().y() + escala.sizeWithUnits().height() + 5)
    elif prancha.legenda == "inferior":
        # Faixa abaixo do mapa, à direita da tabela (que nunca passa de x = 112).
        _legenda(layout, prancha, FAIXA_INFERIOR[0] + 3, FAIXA_INFERIOR[2] + 2)
    return project, layout


def export_map_pdf(
    summary: ParcelSummary,
    output_path: Path,
    title: str = TITULO_PADRAO,
    *,
    prancha: Prancha | None = None,
    logo: Path | None = None,
) -> Path:
    project, layout = montar_mapa(summary, title, prancha=prancha, logo=logo)  # noqa: F841 — mantém o layout vivo
    settings = QgsLayoutExporter.PdfExportSettings()
    settings.dpi = 300
    # Texto como texto (não curvas): PDF pesquisável e verificável com pdftotext.
    settings.textRenderFormat = Qgis.TextRenderFormat.AlwaysText
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    resultado = QgsLayoutExporter(layout).exportToPdf(str(output_path), settings)
    if resultado != QgsLayoutExporter.ExportResult.Success:
        raise RuntimeError(f"Falha ao exportar PDF: {resultado}")
    return output_path
