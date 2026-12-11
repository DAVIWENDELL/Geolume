"""Layout de impressão A4 exportado para PDF: os três originais e as molduras de molduras.py."""

import math
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsBasicNumericFormat,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsExpression,
    QgsFeature,
    QgsFillSymbol,
    QgsLayoutExporter,
    QgsLayoutItem,
    QgsLayoutItemLabel,
    QgsLayoutItemMap,
    QgsLayoutItemMapGrid,
    QgsLayoutItemPage,
    QgsLayoutItemPicture,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsNumericFormatContext,
    QgsPathResolver,
    QgsPointXY,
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
from geolume_worker.geometry import denominador_legivel, format_gms, formatar_escala, fuso_utm, intervalo_grade
from geolume_worker.medida import cortar_para_caber, linhas_que_cabem, medir, quebrar_por_largura
from geolume_worker.molduras import MOLDURAS, Caixa, Moldura
from geolume_worker.prancha import Prancha
from geolume_worker.processing import ParcelSummary
from geolume_worker.texto import informado, texto_literal

TITULO_PADRAO = "GeoLume — Mapa de Localização"
# Seta de norte das molduras (molduras.py): SVG que já vem com o QGIS.
_SETA_NORTE = "arrows/NorthArrow_02.svg"
# Rosa dos ventos (só nos três layouts originais): SVG próprio versionado no pacote (sem rede). Fica na coluna direita, entre o logo e o resumo.
ROSA_DOS_VENTOS = Path(__file__).parent / "assets" / "rosa_dos_ventos.svg"
_ROSA_X, _ROSA_Y, _ROSA_LADO = 238.5, 30, 28
_FONTE_ROSA = 9
# Autoria do sistema (não é selo técnico): marca oficial já versionada para a tela, no rodapé da coluna direita.
MARCA_GEOLUME = Path(__file__).resolve().parent.parent / "web" / "assets" / "geolume-marca-transparente.png"
TEXTO_AUTORIA = "Gerado pelo GeoLume"
_MARCA_LADO = 8
_FONTE_AUTORIA = 7
# Cabeçalho: título e responsável à esquerda, logo à direita, tudo acima do mapa (y = 25).
_CABECALHO_LARGURA = 222
_LOGO_POSICAO, _LOGO_TAMANHO = (237, 5), (50, 17)
_FONTE_MINIMA = 6
# Zonas da página (mm). Nada passa da margem de 5 mm: a tabela e o aviso param em LIMITE_INFERIOR.
MARGEM = 5
PAGINA = (297, 210)
# Moldura cartográfica dupla na faixa entre a borda e a margem: (recuo da borda, espessura), em mm.
_MOLDURAS = (("Moldura externa", 3, 0.5), ("Moldura interna", 4, 0.15))
LIMITE_INFERIOR = PAGINA[1] - MARGEM
COLUNA_DIREITA = (218, 287)
TABELA_X, TABELA_Y = 10, 160
FAIXA_INFERIOR = (117, 210, 153, 205)  # x0, x1, y0, y1: abaixo do mapa, à direita da tabela
QUADRO_X = FAIXA_INFERIOR[0] + 3  # quadro de coordenadas: alinhado com a legenda inferior
QUADRO_BASE = LIMITE_INFERIOR - 3  # folga de 3 mm acima do limite inferior
_FONTE_TABELA = 7
_FONTE_PROPRIEDADES = 8
_VERDE, _VERDE_CLARO, _CINZA = "#093D30", "#EEF5F1", "#5C6C65"
_FONTE_QUADRO = 8
_FONTE_ESCALA = 9
_FONTE_GRADE = 7
# Mapa: 3 mm mais baixo que a faixa até y = 150 para os rótulos da grade caberem antes de "Tabela de vértices".
MAPA_X, MAPA_Y, MAPA_LARGURA, MAPA_ALTURA = 10, 25, 200, 122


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


def _formato_numerico_pt() -> QgsBasicNumericFormat:
    """Rótulos da escala gráfica em português: vírgula decimal e ponto de milhar."""
    formato = QgsBasicNumericFormat()
    formato.setDecimalSeparator(",")
    formato.setThousandsSeparator(".")
    formato.setShowThousandsSeparator(True)
    formato.setShowTrailingZeros(False)
    return formato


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


def _amostra(layout: QgsPrintLayout, prancha: Prancha, x: float, y: float) -> list[QgsLayoutItem]:
    amostra = QgsLayoutItemShape(layout)
    amostra.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    amostra.setSymbol(_simbolo(prancha))
    amostra.attemptMove(QgsLayoutPoint(x, y))
    amostra.attemptResize(QgsLayoutSize(8, 5))
    layout.addLayoutItem(amostra)
    return [amostra, _label(layout, "Limite do imóvel", 8, x + 11, y)]


def _legenda(layout: QgsPrintLayout, prancha: Prancha, x: float, y: float) -> list[QgsLayoutItem]:
    return [_label(layout, "Legenda", 9, x, y), *_amostra(layout, prancha, x, y + 7)]


# Bordas dos quadros dos três layouts originais: só contorno, a 1,5 mm do conteúdo. O id começa com
# "Moldura" porque, como a moldura dupla, é enfeite: não conta como elemento que ocupa a folha.
_FOLGA_QUADRO = 1.5
_COLUNA_QUADROS = (COLUNA_DIREITA[0] - 3, COLUNA_DIREITA[1] + 3)  # quadros da coluna direita com a mesma largura
_BASE_QUADROS = LIMITE_INFERIOR - 0.5  # base comum da tabela e do quadro de coordenadas


def _borda(
    layout: QgsPrintLayout, nome: str, itens: list[QgsLayoutItem], *,
    x0: float | None = None, x1: float | None = None, y1: float | None = None,
) -> None:
    """Contorno em volta dos itens; x0, x1 e y1 fixam um lado (colunas alinhadas, base comum)."""
    caixas = [(i.positionWithUnits().x(), i.positionWithUnits().y(),
               i.positionWithUnits().x() + i.sizeWithUnits().width(),
               i.positionWithUnits().y() + i.sizeWithUnits().height()) for i in itens]
    esquerda = x0 if x0 is not None else min(c[0] for c in caixas) - _FOLGA_QUADRO
    direita = x1 if x1 is not None else max(c[2] for c in caixas) + _FOLGA_QUADRO
    topo = min(c[1] for c in caixas) - _FOLGA_QUADRO
    base = y1 if y1 is not None else max(c[3] for c in caixas) + _FOLGA_QUADRO
    forma = QgsLayoutItemShape(layout)
    forma.setId(f"Moldura do quadro: {nome}")
    forma.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    forma.setSymbol(QgsFillSymbol.createSimple({
        "color": "0,0,0,0", "outline_color": "0,0,0,255", "outline_width": "0.25", "outline_width_unit": "MM",
        "joinstyle": "miter",
    }))
    forma.attemptMove(QgsLayoutPoint(esquerda, topo))
    forma.attemptResize(QgsLayoutSize(direita - esquerda, base - topo))
    layout.addLayoutItem(forma)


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


def _tabela_vertices(layout: QgsPrintLayout, summary: ParcelSummary) -> list[QgsLayoutItem]:
    """Só as linhas que cabem até a borda do quadro (dentro de LIMITE_INFERIOR); as demais ficam no memorial."""
    linhas = _linhas_tabela(summary)
    altura = _BASE_QUADROS - _FOLGA_QUADRO - TABELA_Y
    exibidas = linhas_que_cabem(layout, _CABECALHO_TABELA, linhas, _FONTE_TABELA, altura)
    aviso = None
    if exibidas < len(linhas):
        # O próprio aviso ocupa espaço: recalcula descontando a altura dele.
        altura -= medir(layout, _aviso_tabela(len(linhas), len(linhas)), _FONTE_TABELA)[1] + 1
        exibidas = linhas_que_cabem(layout, _CABECALHO_TABELA, linhas, _FONTE_TABELA, altura)
        aviso = _aviso_tabela(exibidas, len(linhas))
    tabela = _label(layout, "\n".join(_CABECALHO_TABELA + linhas[:exibidas]), _FONTE_TABELA, TABELA_X, TABELA_Y)
    itens = [tabela]
    if aviso:
        fim = tabela.positionWithUnits().y() + tabela.sizeWithUnits().height()
        itens.append(_label(layout, aviso, _FONTE_TABELA, TABELA_X, fim + 1))
    return itens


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
    escala.setNumericFormat(_formato_numerico_pt())
    # FitWidth depois do tamanho padrão: mantém a barra legível de lotes de 1 m² a 100 000 ha.
    escala.setNumberOfSegmentsLeft(0)
    escala.setSegmentSizeMode(Qgis.ScaleBarSegmentSizeMode.FitWidth)

    def ajustar(tentativas: range) -> None:
        for tentativa in tentativas:
            escala.setNumberOfSegments(tentativa)
            # O QGIS só recalcula o segmento do FitWidth quando as larguras são definidas.
            escala.setMinimumBarWidth(larguras[0])
            escala.setMaximumBarWidth(larguras[1])
            escala.update()
            if _numeros_da_escala_cabem(escala, tentativa):
                break

    # Em metros, rótulos de 4+ dígitos se fundem ("1.2001.600" em 1:32.000): a partir de 1 000 m de barra, km.
    ajustar(range(segmentos, segmentos - 1, -1))
    if escala.unitsPerSegment() * escala.numberOfSegments() >= 1000:
        escala.setUnits(Qgis.DistanceUnit.Kilometers)
        escala.setUnitLabel("km")
    # Menos segmentos quando os números não cabem entre as marcas (ex.: "0 100200300400 m").
    ajustar(range(segmentos, 1, -1))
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


def _quadro_coordenadas(layout: QgsPrintLayout, summary: ParcelSummary) -> QgsLayoutItemLabel:
    """SRC completo, centroide em GMS e UTM e a fonte da geometria, na base da faixa inferior."""
    fuso, hemisferio = fuso_utm(summary.epsg)
    lon, lat = summary.centroide_geo
    centro = summary.geometry_utm.centroid().asPoint()
    texto = "\n".join([
        f"SRC: SIRGAS 2000 / UTM fuso {fuso} {hemisferio} — EPSG:{summary.epsg}",
        "Latitude/longitude: SIRGAS 2000 geográficas — EPSG:4674",
        f"Lat {format_gms(lat, 'lat')}   Long {format_gms(lon, 'lon')}",
        f"UTM: E {centro.x():.2f} m   N {centro.y():.2f} m",
        # Quebrada em duas linhas: inteira, em 8 pt, passaria da largura da faixa (x ≤ 210).
        "Coordenadas apresentadas correspondem",
        "ao centroide da geometria.",
        # Só a origem real: o GeoJSON do usuário não é fonte oficial nem cadastral.
        "Fonte da geometria: GeoJSON fornecido pelo usuário.",
    ])
    quadro = _label(layout, texto, _FONTE_QUADRO, QUADRO_X, FAIXA_INFERIOR[2])
    quadro.attemptMove(QgsLayoutPoint(QUADRO_X, QUADRO_BASE - quadro.sizeWithUnits().height()))
    return quadro


def _rotulos_grade(layout: QgsPrintLayout, mapa: QgsLayoutItemMap, intervalo: float) -> list[tuple[str, float, str]]:
    """(eixo da grade, valor em graus, texto GMS) das linhas que cruzam a moldura com o rótulo inteiro dentro dela.

    Longitude no lado inferior, latitude no esquerdo; rótulo que passaria do canto é omitido (a cruzeta fica).
    """
    geo = QgsCoordinateReferenceSystem("EPSG:4674")
    contexto = QgsProject.instance().transformContext()
    para_geo = QgsCoordinateTransform(mapa.crs(), geo, contexto)
    para_mapa = QgsCoordinateTransform(geo, mapa.crs(), contexto)
    e = mapa.extent()
    cantos = [para_geo.transform(QgsPointXY(x, y)) for x in (e.xMinimum(), e.xMaximum())
              for y in (e.yMinimum(), e.yMaximum())]
    lat_inferior = para_geo.transform(QgsPointXY(e.center().x(), e.yMinimum())).y()
    lon_esquerda = para_geo.transform(QgsPointXY(e.xMinimum(), e.center().y())).x()
    passo_s = intervalo * 3600
    casas = 0 if passo_s >= 1 else 1 if passo_s >= 0.1 else 2
    rotulos = []
    for eixo, valores in (("lon", [c.x() for c in cantos]), ("lat", [c.y() for c in cantos])):
        primeiro = math.ceil(min(valores) / intervalo - 1e-9)
        ultimo = math.floor(max(valores) / intervalo + 1e-9)
        for k in range(primeiro, ultimo + 1):
            valor = k * passo_s / 3600  # múltiplo exato do intervalo, sem acumular erro
            texto = format_gms(valor, eixo, casas)
            if eixo == "lon":
                ponto = para_mapa.transform(QgsPointXY(valor, lat_inferior))
                posicao, lado = (ponto.x() - e.xMinimum()) / e.width() * MAPA_LARGURA, MAPA_LARGURA
            else:
                ponto = para_mapa.transform(QgsPointXY(lon_esquerda, valor))
                posicao, lado = (ponto.y() - e.yMinimum()) / e.height() * MAPA_ALTURA, MAPA_ALTURA
            meio = medir(layout, texto, _FONTE_GRADE)[0] / 2 + 1
            if meio <= posicao <= lado - meio:
                rotulos.append(("x" if eixo == "lon" else "y", valor, texto))
    return rotulos


def _grade_gms(layout: QgsPrintLayout, mapa: QgsLayoutItemMap) -> None:
    """Grade geográfica SIRGAS 2000 (EPSG:4674) sobre o mapa em UTM: cruzetas discretas e rótulos GMS na moldura.

    Os formatos GMS nativos do QGIS usam E/W; os rótulos vêm de format_gms (L/O) por uma expressão gerada aqui,
    só com textos calculados — nada do usuário entra nela.
    """
    e = mapa.extent()
    para_geo = QgsCoordinateTransform(mapa.crs(), QgsCoordinateReferenceSystem("EPSG:4674"),
                                      QgsProject.instance().transformContext())
    cantos = [para_geo.transform(QgsPointXY(x, y)) for x in (e.xMinimum(), e.xMaximum())
              for y in (e.yMinimum(), e.yMaximum())]
    extensao = max(max(c.x() for c in cantos) - min(c.x() for c in cantos),
                   max(c.y() for c in cantos) - min(c.y() for c in cantos))
    intervalo = intervalo_grade(extensao)
    casos = " ".join(
        f"WHEN @grid_axis = '{eixo}' AND abs(@grid_number - ({valor!r})) < {intervalo / 1000!r} "
        f"THEN {QgsExpression.quotedString(texto)}"
        for eixo, valor, texto in _rotulos_grade(layout, mapa, intervalo)
    )

    grade = QgsLayoutItemMapGrid("Coordenadas geográficas", mapa)
    grade.setCrs(QgsCoordinateReferenceSystem("EPSG:4674"))
    grade.setIntervalX(intervalo)
    grade.setIntervalY(intervalo)
    grade.setStyle(QgsLayoutItemMapGrid.GridStyle.Cross)
    grade.setCrossLength(1.5)
    grade.setGridLineWidth(0.15)
    grade.setGridLineColor(QColor(90, 90, 90))
    # Marcas curtas por dentro da moldura indicam onde cada linha da grade chega à borda.
    grade.setFrameStyle(QgsLayoutItemMapGrid.FrameStyle.InteriorTicks)
    grade.setFrameWidth(1.5)
    grade.setFramePenSize(0.15)
    grade.setFramePenColor(QColor(90, 90, 90))
    grade.setAnnotationEnabled(True)
    grade.setAnnotationFormat(QgsLayoutItemMapGrid.AnnotationFormat.CustomFormat)
    grade.setAnnotationExpression(f"CASE {casos} ELSE '' END" if casos else "''")
    formato = QgsTextFormat()
    formato.setFont(QFont("DejaVu Sans"))
    formato.setSize(_FONTE_GRADE)
    grade.setAnnotationTextFormat(formato)
    grade.setAnnotationFrameDistance(1)
    lado, modo = QgsLayoutItemMapGrid.BorderSide, QgsLayoutItemMapGrid.DisplayMode
    for borda, exibir in ((lado.Left, modo.LatitudeOnly), (lado.Bottom, modo.LongitudeOnly),
                          (lado.Top, modo.HideAll), (lado.Right, modo.HideAll)):
        grade.setAnnotationDisplay(exibir, borda)
        grade.setAnnotationPosition(QgsLayoutItemMapGrid.AnnotationPosition.OutsideMapFrame, borda)
    grade.setAnnotationDirection(QgsLayoutItemMapGrid.AnnotationDirection.Vertical, lado.Left)
    grade.setAnnotationDirection(QgsLayoutItemMapGrid.AnnotationDirection.Horizontal, lado.Bottom)
    mapa.grids().addGrid(grade)
    mapa.updateBoundingRect()


def _autoria(layout: QgsPrintLayout) -> None:
    """Marca do GeoLume e "Gerado pelo GeoLume" na faixa do quadro de fontes, alinhadas à base dele.

    Independente da logo do cliente (canto superior direito); abaixo da legenda lateral, que termina em y ≈ 186.
    """
    y = QUADRO_BASE - _MARCA_LADO
    marca = QgsLayoutItemPicture(layout)
    marca.setId("Marca GeoLume")
    marca.setPicturePath(str(MARCA_GEOLUME), Qgis.PictureFormat.Raster)
    marca.setResizeMode(QgsLayoutItemPicture.ResizeMode.Zoom)
    marca.attemptMove(QgsLayoutPoint(COLUNA_DIREITA[0], y))
    marca.attemptResize(QgsLayoutSize(_MARCA_LADO, _MARCA_LADO))
    layout.addLayoutItem(marca)
    texto = _label(layout, TEXTO_AUTORIA, _FONTE_AUTORIA, 0, 0)
    texto.attemptMove(QgsLayoutPoint(COLUNA_DIREITA[0] + _MARCA_LADO + 1.5,
                                     y + (_MARCA_LADO - texto.sizeWithUnits().height()) / 2))


def _moldura_cartografica(layout: QgsPrintLayout) -> None:
    """Linha externa forte e interna fina em volta da área útil; só contorno, nada fica coberto."""
    for nome, recuo, espessura in _MOLDURAS:
        moldura = QgsLayoutItemShape(layout)
        moldura.setId(nome)
        moldura.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
        moldura.setSymbol(QgsFillSymbol.createSimple({
            "color": "0,0,0,0",
            "outline_color": "0,0,0,255",
            "outline_width": str(espessura),
            "outline_width_unit": "MM",
            "joinstyle": "miter",
        }))
        moldura.attemptMove(QgsLayoutPoint(recuo, recuo))
        moldura.attemptResize(QgsLayoutSize(PAGINA[0] - 2 * recuo, PAGINA[1] - 2 * recuo))
        layout.addLayoutItem(moldura)


def _rosa_dos_ventos(layout: QgsPrintLayout, mapa: QgsLayoutItemMap) -> list[QgsLayoutItem]:
    """Rosa dos ventos vinculada ao mapa, com N (negrito), S, L e O em volta.

    O mapa é sempre norte para cima, então as letras (rótulos fixos) ficam coerentes com o giro da figura.
    """
    rosa = QgsLayoutItemPicture(layout)
    rosa.setPicturePath(str(ROSA_DOS_VENTOS), Qgis.PictureFormat.SVG)
    rosa.setLinkedMap(mapa)
    rosa.attemptMove(QgsLayoutPoint(_ROSA_X, _ROSA_Y))
    rosa.attemptResize(QgsLayoutSize(_ROSA_LADO, _ROSA_LADO))
    layout.addLayoutItem(rosa)
    cx, cy = _ROSA_X + _ROSA_LADO / 2, _ROSA_Y + _ROSA_LADO / 2
    itens = [rosa]
    for letra in ("N", "S", "L", "O"):
        rotulo = _label(layout, letra, _FONTE_ROSA, 0, 0)
        if letra == "N":
            formato = rotulo.textFormat()
            fonte = formato.font()
            fonte.setBold(True)
            formato.setFont(fonte)
            rotulo.setTextFormat(formato)
            rotulo.adjustSizeToText()
        largura, altura = rotulo.sizeWithUnits().width(), rotulo.sizeWithUnits().height()
        x, y = {
            "N": (cx - largura / 2, _ROSA_Y - altura),
            "S": (cx - largura / 2, _ROSA_Y + _ROSA_LADO),
            "L": (_ROSA_X + _ROSA_LADO, cy - altura / 2),
            "O": (_ROSA_X - largura, cy - altura / 2),
        }[letra]
        rotulo.attemptMove(QgsLayoutPoint(x, y))
        itens.append(rotulo)
    return itens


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
    # Molduras: o quadro do mapa vem de molduras.py. Originais: área do Davi, 3 mm mais baixa para a grade.
    x, y, largura, altura = moldura.mapa if moldura else (MAPA_X, MAPA_Y, MAPA_LARGURA, MAPA_ALTURA)
    mapa.attemptMove(QgsLayoutPoint(x, y))
    mapa.attemptResize(QgsLayoutSize(largura, altura))
    mapa.setCrs(layer.crs())
    mapa.setLayers([layer])
    extent = summary.geometry_utm.boundingBox()
    extent.scale(1.2)
    mapa.zoomToExtent(extent)
    # Escala legível aplicada ao próprio mapa: o texto e a barra gráfica mostram a escala real.
    mapa.setScale(denominador_legivel(mapa.scale()))
    mapa.setFrameEnabled(True)
    layout.addLayoutItem(mapa)
    if moldura:
        _montar_moldura(layout, mapa, moldura, summary, title, prancha, logo)
        return project, layout
    _grade_gms(layout, mapa)

    _label_ajustado(layout, title, 18, 10, 8, altura_max=8.5)
    if prancha.responsavel:
        _label_ajustado(layout, f"Responsável técnico: {prancha.responsavel}", 9, 10, 17, altura_max=7)
    if logo is not None:
        _logo(layout, logo)
    largura_coluna = COLUNA_DIREITA[1] - COLUNA_DIREITA[0]
    dados = []
    for indice, texto in enumerate(_metadata_lines(summary.properties)):
        # Valor longo do GeoJSON é cortado só aqui; inteiro no memorial e no resultado.json.
        texto = cortar_para_caber(layout, texto, _FONTE_PROPRIEDADES, largura_coluna)
        dados.append(_label(layout, texto, _FONTE_PROPRIEDADES, COLUNA_DIREITA[0], 68 + indice * 8))
    dados.append(_label(
        layout,
        f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}\n"
        f"Área: {summary.area_ha:.4f} ha\n"
        f"Perímetro: {summary.perimetro_m:.2f} m\n"
        f"Vértices: {len(summary.vertices)}",
        10,
        218,
        120,
    ))

    norte = _rosa_dos_ventos(layout, mapa)

    # Barra em m ou km e com os números separados (ver _barra_de_escala).
    escala = _barra_de_escala(layout, mapa, 218, 155, (25, 50))  # até 50 mm: a unidade ("m", "km") cabe no quadro
    # Logo acima da barra, no vão entre o resumo (termina em y ≈ 137) e a escala gráfica.
    numerica = _label(layout, f"Escala numérica: {formatar_escala(round(mapa.scale()))}", _FONTE_ESCALA,
                      COLUNA_DIREITA[0], 0)
    numerica.attemptMove(QgsLayoutPoint(COLUNA_DIREITA[0], 153 - numerica.sizeWithUnits().height()))

    tabela = [_label(layout, "Tabela de vértices", 9, 10, 153), *_tabela_vertices(layout, summary)]
    coordenadas = _quadro_coordenadas(layout, summary)
    legenda = []
    if prancha.legenda == "lateral":
        legenda = _legenda(layout, prancha, COLUNA_DIREITA[0],
                           escala.positionWithUnits().y() + escala.sizeWithUnits().height() + 5)
    elif prancha.legenda == "inferior":
        # Faixa abaixo do mapa, à direita da tabela (que nunca passa de x = 112).
        legenda = _legenda(layout, prancha, FAIXA_INFERIOR[0] + 3, FAIXA_INFERIOR[2] + 2)
    _autoria(layout)

    # Cada bloco no seu quadro. Coluna direita: todos com a mesma largura. Faixa de baixo: base comum.
    coluna = dict(x0=_COLUNA_QUADROS[0], x1=_COLUNA_QUADROS[1])
    _borda(layout, "Norte", norte, **coluna)
    _borda(layout, "Dados do imóvel", dados, **coluna)
    _borda(layout, "Escala", [numerica, escala], **coluna)
    _borda(layout, "Tabela de vértices", tabela, y1=_BASE_QUADROS)
    faixa = coordenadas.positionWithUnits().x() + coordenadas.sizeWithUnits().width() + _FOLGA_QUADRO
    _borda(layout, "Coordenadas", [coordenadas], x1=faixa, y1=_BASE_QUADROS)
    if prancha.legenda == "lateral":
        _borda(layout, "Legenda", legenda, **coluna)
    elif prancha.legenda == "inferior":
        _borda(layout, "Legenda", legenda, x1=faixa)
    _moldura_cartografica(layout)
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
