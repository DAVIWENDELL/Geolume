"""Layout de impressão A4 exportado para PDF: os três originais e as molduras de molduras.py."""

import dataclasses
import itertools
import math
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsBasicNumericFormat,
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsExpression,
    QgsFeature,
    QgsFillSymbol,
    QgsGeometry,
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
    QgsMarkerSymbol,
    QgsNumericFormatContext,
    QgsPointXY,
    QgsPrintLayout,
    QgsProject,
    QgsRectangle,
    QgsRenderContext,
    QgsRendererCategory,
    QgsSingleSymbolRenderer,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsTextRenderer,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

from geolume_worker.camadas import alfa8, estilo_por_id
from geolume_worker.geometry import denominador_legivel, format_gms, formatar_escala, fuso_utm, intervalo_grade
from geolume_worker.medida import (
    coordenadas_do_vertice,
    cortar_para_caber,
    linha_do_vertice,
    linhas_que_cabem,
    medir,
    quebrar_por_largura,
)
from geolume_worker.molduras import MOLDURAS, Caixa, Moldura
from geolume_worker.periodo import Comparativo
from geolume_worker.prancha import COMPARATIVO, Prancha
from geolume_worker.processing import ParcelSummary
from geolume_worker.texto import informado, texto_literal

TITULO_PADRAO = "GeoLume — Mapa de Localização"
# Rosa dos ventos: SVG próprio versionado no pacote (sem rede). Nos layouts originais fica na coluna direita;
# nas molduras novas, é dimensionada dentro do quadro de orientação.
ROSA_DOS_VENTOS = Path(__file__).parent / "assets" / "rosa_dos_ventos.svg"
_ROSA_X, _ROSA_Y, _ROSA_LADO = 238.5, 30, 28
_FONTE_ROSA = 9
# Autoria do sistema (não é selo técnico): marca oficial já versionada para a tela, no rodapé da coluna direita.
MARCA_GEOLUME = Path(__file__).resolve().parent.parent / "web" / "assets" / "geolume-marca-transparente.png"
TEXTO_AUTORIA = "Gerado pelo GeoLume"
_MARCA_LADO = 8
_MARCA_MOLDURA = 5  # marca menor no rodapé do quadro "Dados técnicos" das molduras
_LINHAS_NOME = 3  # modelos do guia: linhas do nome do imóvel no quadro da legenda (4 mm cada)
_FONTE_AUTORIA = 7
_MARCADOR_ENCARTE = 2.4  # mm: lado do retângulo que destaca o imóvel no encarte regional
# Fonte da geometria nas molduras: versão curta da frase do quadro de coordenadas, para caber no quadro técnico.
TEXTO_FONTE_MOLDURA = "Fonte: GeoJSON fornecido pelo usuário"
# Fonte e autoria no rodapé da tabela, porque o quadro técnico não as comporta. A tabela perde linhas: inteira até 7
# vértices e senão 5.
_FONTE_NA_TABELA = frozenset({"moderno"})
# Mapa largo: no rodapé de "Dados do imóvel", que tem altura livre; assim a tabela não perde linhas.
_FONTE_NO_IMOVEL = frozenset({"largo"})
# Cabeçalho: título centralizado e responsável abaixo, com logo alinhada à direita, acima do mapa (y = 25).
_CABECALHO_LARGURA = 222
_LOGO_POSICAO, _LOGO_TAMANHO = (237, 5), (50, 17)
# Modelos do guia do cliente: margem de 10 mm e faixa do título com 5% da altura do A4 em pé.
_MARGEM_GUIA, _FAIXA_GUIA = 10, 14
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
# Molduras com grade de coordenadas e onde ficam os rótulos (medido em PDF real, sem corte nem colisão).
_MOLDURAS_COM_GRADE = {
    # Modelos do guia: rótulos por dentro; as caixas sobre o mapa ficam a 6 mm da borda e não os cobrem.
    "retrato": {"latitude_dentro": True, "longitude_no_topo": True, "contorno": True},
    "quadros": {"latitude_dentro": True, "longitude_no_topo": True, "contorno": True},
    "aberto": {"latitude_dentro": True, "longitude_no_topo": True, "contorno": True},
    "comparativo": {"latitude_dentro": True, "longitude_no_topo": True, "contorno": True},
    # largo: por fora, a latitude passaria da margem e a longitude cruzaria os quadros logo abaixo do mapa.
    "largo": {"latitude_dentro": True, "longitude_no_topo": True},
    # moderno: por fora, a longitude passaria da margem e a latitude ficaria a 0,7 mm da coluna de quadros.
    "moderno": {"latitude_dentro": True, "longitude_no_topo": True},
}
# Mapa: 3 mm mais baixo que a faixa até y = 150 para os rótulos da grade caberem antes de "Tabela de vértices".
MAPA_X, MAPA_Y, MAPA_LARGURA, MAPA_ALTURA = 10, 25, 200, 122


def _titulo_formatado(layout: QgsPrintLayout, texto: str, caixa: Caixa, cor: str) -> QgsLayoutItemLabel:
    x, y, largura, altura = caixa
    label = _label(layout, texto, 15, x, y, cor)

    def ajustar(linhas: str) -> float:
        """Maior fonte (até 15) com que as linhas cabem na caixa; no mínimo, o próprio rótulo quebra o que sobrar."""
        label.setText(texto_literal(linhas))
        tamanho = 15
        _formatar(label, tamanho, cor, negrito=True)
        while tamanho > _FONTE_MINIMA and (
            label.sizeWithUnits().width() > largura - 8 or label.sizeWithUnits().height() > altura
        ):
            tamanho -= 1
            _formatar(label, tamanho, cor, negrito=True)
        return tamanho

    # Título longo: em duas linhas equilibradas, se assim a fonte ficar maior que numa linha só.
    palavras = texto.split()
    cortes = [(" ".join(palavras[:i]), " ".join(palavras[i:])) for i in range(1, len(palavras))]
    duas = "\n".join(min(cortes, key=lambda c: max(map(len, c)))) if cortes else texto
    uma_linha = ajustar(texto)
    if ajustar(duas) <= uma_linha:
        ajustar(texto)
    label.attemptResize(QgsLayoutSize(largura - 8, altura))
    label.setHAlign(Qt.AlignHCenter)
    label.setVAlign(Qt.AlignVCenter)
    label.setId("Título da prancha")
    label.attemptMove(QgsLayoutPoint(x + 4, y))
    return label


def _titulo_normalizado(texto: str) -> str:
    nome = " ".join(str(texto or "").split())
    base = nome or TITULO_PADRAO
    sufixo = " — Mapa de Localização"
    if base.casefold().endswith(sufixo.casefold()):
        base = base[:-len(sufixo)].strip()
    if base.casefold() == "mapa de localização":
        return "MAPA DE LOCALIZAÇÃO"
    return f"{base or 'GeoLume'}{sufixo}".upper()


def _faixa_titulo(
    layout: QgsPrintLayout, texto: str, prancha: Prancha, logo: Path | None, moderna: bool, guia: bool = False,
) -> None:
    largura_pagina = layout.pageCollection().page(0).sizeWithUnits().width()
    margem = _MARGEM_GUIA if guia else 8
    esquerda, direita = margem, largura_pagina - margem
    # (topo, altura) da faixa, do título e do responsável.
    faixa_y, titulo_y, responsavel_y = ((10, _FAIXA_GUIA), (10.25, 9), (19.25, 4.5)) if guia else ((6, 18), (7, 9), (17, 5))
    fundo = _VERDE if moderna else "#E8F1EC"
    cor = "#FFFFFF" if moderna else "#17352B"
    faixa = _label(layout, " ", 1, esquerda, faixa_y[0], cor)
    faixa.attemptResize(QgsLayoutSize(direita - esquerda, faixa_y[1]))
    faixa.setBackgroundEnabled(True)
    faixa.setBackgroundColor(QColor(fundo))
    faixa.setId("Faixa do título")
    reserva_logo = _LOGO_TAMANHO[0] + 4 if logo else 0
    centro = largura_pagina / 2
    meia_largura = min(centro - esquerda, direita - reserva_logo - centro)
    caixa_titulo = (centro - meia_largura, titulo_y[0], meia_largura * 2, titulo_y[1])
    titulo = _titulo_formatado(layout, _titulo_normalizado(texto), caixa_titulo, cor)
    if prancha.responsavel:
        # Nunca maior que o título, que pode ter encolhido para caber ao lado da logo.
        responsavel = _label_ajustado(layout, f"Responsável técnico: {prancha.responsavel}",
                                       min(8, titulo.textFormat().size()),
                                       caixa_titulo[0], *responsavel_y, caixa_titulo[2], cor)
        responsavel.setHAlign(Qt.AlignHCenter)
        # O rótulo nasce do tamanho do texto; só na largura do título o alinhamento central tem efeito.
        responsavel.attemptResize(QgsLayoutSize(caixa_titulo[2], responsavel.sizeWithUnits().height()))
        responsavel.setId("Responsável técnico")
    if logo is not None:
        _logo(layout, logo, (direita - 2 - _LOGO_TAMANHO[0], faixa_y[0] + (1 if guia else 0)),
              (_LOGO_TAMANHO[0], _FAIXA_GUIA - 2) if guia else _LOGO_TAMANHO)


def _formatar(label: QgsLayoutItemLabel, tamanho: float, cor: str | None = None, negrito: bool = False) -> None:
    formato = QgsTextFormat()
    fonte = QFont("DejaVu Sans")
    fonte.setBold(negrito)
    formato.setFont(fonte)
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


def _logo(
    layout: QgsPrintLayout, logo: Path, posicao: tuple[float, float] = _LOGO_POSICAO,
    tamanho: tuple[float, float] = _LOGO_TAMANHO,
) -> None:
    figura = QgsLayoutItemPicture(layout)
    figura.setPicturePath(str(logo), Qgis.PictureFormat.Raster)
    figura.setResizeMode(QgsLayoutItemPicture.ResizeMode.Zoom)  # cabe no quadro sem distorcer
    figura.setPictureAnchor(QgsLayoutItem.ReferencePoint.UpperRight)
    figura.attemptMove(QgsLayoutPoint(*posicao))
    figura.attemptResize(QgsLayoutSize(*tamanho))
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
    return [linha_do_vertice(vertice, 3, 1) for vertice in summary.vertices]


def _linhas_tabela_estreita(summary: ParcelSummary) -> list[str]:
    return [coordenadas_do_vertice(vertice, 5) for vertice in summary.vertices]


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


def _linhas_no_quadro(layout: QgsPrintLayout, area: Caixa, linhas: list[str], passo: float = 4.5) -> None:
    for indice, linha in enumerate(linhas):
        _label(layout, cortar_para_caber(layout, linha, _FONTE_PROPRIEDADES, area[2]), _FONTE_PROPRIEDADES,
               area[0], area[1] + indice * passo)


def _tabela_no_quadro(layout: QgsPrintLayout, area: Caixa, summary: ParcelSummary) -> None:
    """Tabela completa se couber na largura; em coluna estreita, só as coordenadas. O resto fica no memorial."""
    x, y, largura, altura = area
    cabecalho, linhas = _CABECALHO_TABELA, _linhas_tabela(summary)
    if medir(layout, "\n".join(cabecalho + linhas), _FONTE_TABELA)[0] > largura:
        cabecalho = ["Vértice        E (m)              N (m)"]
        linhas = _linhas_tabela_estreita(summary)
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
        lado = min(16, largura * 0.45)
        _rosa_dos_ventos(layout, mapa, x + (largura - lado) / 2, y + 2, lado, 7)
        _label_ajustado(layout, texto, _FONTE_PROPRIEDADES, x, y + 24, 5, largura)
        x_barra, y_barra = x + 4, y + 30
        maxima = largura - 15  # sobra para os rótulos externos da barra dentro do quadro
    else:
        lado = min(12, altura - 8)
        rosa_x = x + 3
        _rosa_dos_ventos(layout, mapa, rosa_x, y + (altura - lado) / 2, lado, 7)
        x_barra = rosa_x + lado + 6
        maxima = x + largura - x_barra - 12  # reserva os rótulos externos da barra no quadro
        _label_ajustado(layout, texto, _FONTE_PROPRIEDADES, x_barra, y + 1, 5, maxima)
        y_barra = y + 8
    _barra_de_escala(layout, mapa, x_barra, y_barra, (maxima * 0.45, maxima), segmentos=2, fonte=7)


def _rodape_fonte_autoria(layout: QgsPrintLayout, area: Caixa) -> float:
    """Fonte da geometria (em mais de uma linha, se a largura pedir) e marca na base da área; devolve o topo delas."""
    x, y, largura, altura = area
    base = y + altura
    linhas = quebrar_por_largura(layout, TEXTO_FONTE_MOLDURA, _FONTE_PROPRIEDADES, largura)
    altura_linha = medir(layout, TEXTO_FONTE_MOLDURA, _FONTE_PROPRIEDADES)[1]
    topo = base - _MARCA_MOLDURA - 1 - altura_linha - (len(linhas) - 1) * 4
    _linhas_no_quadro(layout, (x, topo, largura, base - topo), linhas, passo=4)
    _autoria(layout, x, base, _MARCA_MOLDURA)
    return topo


def _dados_do_imovel(layout: QgsPrintLayout, props: dict[str, object], largura: float, linhas_nome: int) -> list[str]:
    """Identificação do imóvel. Nome longo quebra em até linhas_nome; além disso, _linhas_no_quadro põe reticências."""
    nome = quebrar_por_largura(
        layout, f"Imóvel: {informado(props.get('nome_imovel')) or 'Não informado'}", _FONTE_PROPRIEDADES, largura)
    if len(nome) > linhas_nome:
        nome = nome[:linhas_nome - 1] + [" ".join(nome[linhas_nome - 1:])]
    return [
        *nome,
        f"Proprietário: {informado(props.get('proprietario')) or 'Não informado'}",
        f"Município/UF: {informado(props.get('municipio')) or '—'}/{informado(props.get('uf')) or '—'}",
        f"Matrícula: {informado(props.get('matricula')) or '—'}",
        f"Tipo: {informado(props.get('tipo')) or '—'}",
    ]


def _escala_no_quadro(layout: QgsPrintLayout, mapa: QgsLayoutItemMap, x: float, y: float, largura: float) -> None:
    """Escala numérica e, abaixo, a gráfica; ocupam 14 mm de altura (o item da barra tem mais 2,4 mm de margem vazia)."""
    _label_ajustado(layout, f"Escala 1:{mapa.scale():,.0f}".replace(",", "."), _FONTE_PROPRIEDADES, x, y, 5, largura)
    maxima = largura - 15  # sobra para os rótulos externos da barra dentro do quadro
    _barra_de_escala(layout, mapa, x + 2, y + 3.2, (maxima * 0.45, maxima), segmentos=2, fonte=7)


def _montar_moldura_guia(
    project: QgsProject, layout: QgsPrintLayout, mapa: QgsLayoutItemMap, moldura: Moldura, summary: ParcelSummary,
    prancha: Prancha,
) -> None:
    """Módulos dos modelos 1, 2 e 4 do guia de layout do cliente."""
    assert moldura.encarte and moldura.legenda and moldura.tecnico
    compacto = moldura.guia == 4
    tecnicas = [f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}", f"Área: {summary.area_ha:.4f} ha",
                f"Perímetro: {summary.perimetro_m:.2f} m", f"Vértices: {len(summary.vertices)} (lista no memorial)"]
    if moldura.guia == 2:  # bloco de coordenadas do módulo inferior
        lon, lat = summary.centroide_geo
        tecnicas.insert(1, f"Centroide: {format_gms(lat, 'lat')}  {format_gms(lon, 'lon')}")

    # Encarte regional, com o norte ao lado quando ele não fica sobre o mapa.
    area = _quadro(layout, moldura, moldura.encarte, "Encarte regional" if moldura.orientacao else "Encarte e norte")
    faixa_norte = 0 if moldura.orientacao else 22
    _encarte_regional(project, layout, summary, area, area[2] - faixa_norte)
    if moldura.orientacao:
        x, y, largura, altura = moldura.orientacao
        _retangulo(layout, moldura.orientacao, "#FFFFFF", "#000000")
        _rosa_dos_ventos(layout, mapa, x + (largura - 13) / 2, y + (altura - 13) / 2, 13, 7)
    else:
        x, y, largura, altura = area
        _rosa_dos_ventos(layout, mapa, x + largura - 17, y + (altura - 9 - 13) / 2, 13, 7)

    # Legenda: com a escala no Compacto; nos outros, com a identificação do imóvel que a amostra representa.
    x, y, largura, altura = _quadro(layout, moldura, moldura.legenda, "Legenda e escala" if compacto else "Legenda")
    _amostra(layout, prancha, x, y)
    if compacto:
        _escala_no_quadro(layout, mapa, x, y + 8, largura)
    else:
        _label(layout, "Dados do imóvel", _FONTE_PROPRIEDADES, x, y + 8)
        _linhas_no_quadro(layout, (x, y + 13, largura, altura - 13),
                          _dados_do_imovel(layout, summary.properties, largura, _LINHAS_NOME), passo=4)

    # Metadados, fonte e autoria; a escala vem antes deles nos modelos 1 e 2.
    area = _quadro(layout, moldura, moldura.tecnico, "Metadados técnicos" if compacto else "Escala e metadados")
    x, y, largura, altura = area
    if compacto:
        linhas, topo = [*_dados_do_imovel(layout, summary.properties, largura, 1), *tecnicas], y
        # Área e perímetro na mesma linha: dez linhas de 4 mm não deixariam espaço para a marca.
        linhas[6:8] = [" · ".join(linhas[6:8])]
    else:
        _escala_no_quadro(layout, mapa, x, y, largura)
        _label(layout, "Dados técnicos", _FONTE_PROPRIEDADES, x, y + 15)
        linhas, topo = tecnicas, y + 19.5
    _linhas_no_quadro(layout, (x, topo, largura, altura), [*linhas, TEXTO_FONTE_MOLDURA], passo=4)
    _autoria(layout, x, y + altura, _MARCA_MOLDURA)


def _camada_de_cobertura(
    nome: str, epsg: int, classes: list[tuple[str, str]], feicoes: list[tuple[int, QgsGeometry]],
) -> QgsVectorLayer:
    """Polígonos de um ano com a cor da classe; o atributo é o índice dela, e o nome do usuário fica só no rótulo."""
    camada = QgsVectorLayer(f"MultiPolygon?crs=EPSG:{epsg}&field=classe:integer", nome, "memory")
    lote = []
    for indice, geometria in feicoes:
        feicao = QgsFeature(camada.fields())
        feicao.setAttributes([indice])
        feicao.setGeometry(geometria)
        lote.append(feicao)
    camada.dataProvider().addFeatures(lote)
    camada.updateExtents()
    camada.setRenderer(QgsCategorizedSymbolRenderer("classe", [
        QgsRendererCategory(indice, _simbolo_da_classe(cor), classe) for indice, (classe, cor) in enumerate(classes)]))
    return camada


def _simbolo_da_classe(cor: str) -> QgsFillSymbol:
    # Contorno fino da própria cor: sem ele, uma linha branca apareceria entre polígonos vizinhos.
    return QgsFillSymbol.createSimple({"color": cor, "outline_color": cor, "outline_width": "0.05",
                                       "outline_width_unit": "MM"})


def _montar_comparativo(
    project: QgsProject, layout: QgsPrintLayout, mapas: tuple[QgsLayoutItemMap, QgsLayoutItemMap], moldura: Moldura,
    summary: ParcelSummary, prancha: Prancha, classes: list[tuple[str, str]],
) -> None:
    """Modelo 3 do guia: ano, escala e rosa em cada quadro; encarte, legenda única e metadados na barra lateral."""
    assert moldura.anos and moldura.rodapes and moldura.encarte and moldura.legenda and moldura.tecnico
    anos = (f"Ano inicial: {prancha.ano_inicial}", f"Ano final: {prancha.ano_final}")
    for mapa, texto, caixa, rodape in zip(mapas, anos, moldura.anos, moldura.rodapes):
        _retangulo(layout, caixa, "#E8F1EC", "#000000")
        rotulo = _label(layout, texto, 10, caixa[0], caixa[1])
        _formatar(rotulo, 10, "#17352B", negrito=True)
        rotulo.attemptResize(QgsLayoutSize(*caixa[2:]))
        rotulo.setHAlign(Qt.AlignHCenter)
        rotulo.setVAlign(Qt.AlignVCenter)
        x, y, largura, altura = rodape
        _retangulo(layout, rodape, "#FFFFFF", "#000000")
        _escala_no_quadro(layout, mapa, x + 2, y + 1.2, largura - 24)
        _rosa_dos_ventos(layout, mapa, x + largura - 15, y + (altura - 10) / 2, 10, 7)

    area = _quadro(layout, moldura, moldura.encarte, "Encarte de localização")
    _encarte_regional(project, layout, summary, area, area[2])

    x, y, largura, altura = _quadro(layout, moldura, moldura.legenda, "Legenda dos dois anos")
    _amostra(layout, prancha, x, y)
    passo = min(5.5, (altura - 7) / len(classes))
    for indice, (classe, cor) in enumerate(classes):
        topo = y + 7 + indice * passo
        _retangulo(layout, (x, topo, 8, 3.5), cor, "#5C6C65")
        _label(layout, cortar_para_caber(layout, classe, _FONTE_PROPRIEDADES, largura - 11), _FONTE_PROPRIEDADES,
               x + 11, topo)

    x, y, largura, altura = _quadro(layout, moldura, moldura.tecnico, "Metadados técnicos")
    _linhas_no_quadro(layout, (x, y, largura, altura), [
        *_dados_do_imovel(layout, summary.properties, largura, 1),
        f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}",
        f"Área: {summary.area_ha:.4f} ha · Perímetro: {summary.perimetro_m:.2f} m",
        f"Vértices: {len(summary.vertices)} (lista no memorial)",
        f"Períodos: {prancha.ano_inicial} e {prancha.ano_final}",
        "Fonte: arquivos fornecidos pelo usuário",
    ], passo=4)
    _autoria(layout, x, y + altura, _MARCA_MOLDURA)


def _montar_moldura(
    project: QgsProject, layout: QgsPrintLayout, mapa: QgsLayoutItemMap, moldura: Moldura, summary: ParcelSummary, title: str,
    prancha: Prancha, logo: Path | None,
) -> None:
    _faixa_titulo(layout, title, prancha, logo, moldura.moderna, guia=moldura.guia is not None)
    if moldura.guia:
        _montar_moldura_guia(project, layout, mapa, moldura, summary, prancha)
        return

    assert moldura.imovel and moldura.tecnico and moldura.legenda and moldura.orientacao
    imovel = _quadro(layout, moldura, moldura.imovel, "Dados do imóvel")
    _linhas_no_quadro(layout, imovel, _metadata_lines(summary.properties) or ["Não informados no arquivo."])
    if prancha.legenda in _FONTE_NO_IMOVEL:
        _rodape_fonte_autoria(layout, imovel)
    _linhas_no_quadro(layout, _quadro(layout, moldura, moldura.tecnico, "Dados técnicos"), [
        f"SIRGAS 2000 / UTM — EPSG:{summary.epsg}", f"Área: {summary.area_ha:.4f} ha",
        f"Perímetro: {summary.perimetro_m:.2f} m", f"Vértices: {len(summary.vertices)}"])
    area = _quadro(layout, moldura, moldura.legenda, "Legenda")
    _retangulo(layout, (area[0], area[1], 8, 5), "#FFFFFF", None)  # mesma cor do mapa, também em quadro colorido
    _amostra(layout, prancha, area[0], area[1])
    _orientacao_no_quadro(layout, _quadro(layout, moldura, moldura.orientacao, "Norte e escala"), mapa)
    if moldura.tabela:
        area = _quadro(layout, moldura, moldura.tabela, "Tabela de vértices")
        if prancha.legenda in _FONTE_NA_TABELA:
            # Quadro técnico baixo: fonte e autoria no rodapé da tabela. A tabela perde a altura reservada e mostra
            # menos linhas, com o aviso; a lista completa fica no memorial.
            area = (*area[:3], _rodape_fonte_autoria(layout, area) - 1 - area[1])
        _tabela_no_quadro(layout, area, summary)


def _encarte_regional(
    project: QgsProject, layout: QgsPrintLayout, summary: ParcelSummary, caixa: Caixa, largura_mapa: float,
) -> None:
    """Encarte indicativo do Brasil/UF, baseado na malha IBGE generalizada e atribuída.

    O mapa ocupa largura_mapa; as linhas de fonte e limitação, embaixo, usam a largura toda da caixa.
    """
    x, y, largura, altura = caixa
    creditos = [quebrar_por_largura(layout, texto, _FONTE_MINIMA, largura) for texto in (
        "IBGE — Malha Municipal Digital 2025",
        "CC BY 4.0 · geometria simplificada para encarte",
        "Localização indicativa — não representa limite cadastral",
    )]
    altura_mapa = altura - 3 * sum(map(len, creditos)) - 1
    caminho = Path(__file__).parent / "assets" / "ibge" / "BR_UF_2025.geojson"
    base = QgsVectorLayer(str(caminho), "Unidades da Federação — IBGE 2025", "ogr")
    if not base.isValid():
        raise RuntimeError("Não foi possível abrir a malha IBGE versionada do encarte regional.")
    base.setCrs(QgsCoordinateReferenceSystem("EPSG:4674"))
    base.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
        "color": "235,241,238,255", "outline_color": "80,99,90,255", "outline_width": "0.15",
    })))
    uf = str(summary.properties.get("uf", "")).strip().upper()
    camadas = [base]
    extent = base.extent()
    extent.scale(1.06)
    if len(uf) == 2 and uf.isalpha():
        destaque = QgsVectorLayer(str(caminho), "UF indicada — IBGE 2025", "ogr")
        destaque.setCrs(QgsCoordinateReferenceSystem("EPSG:4674"))
        destaque.setSubsetString(f'"SIGLA_UF" = \'{uf}\'')
        destaque.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
            "color": "36,132,91,255", "outline_color": "23,83,59,255", "outline_width": "0.25",
        })))
        camadas.insert(0, destaque)
    marcador = QgsVectorLayer("Point?crs=EPSG:4674", "Centroide indicativo", "memory")
    feicao = QgsFeature(marcador.fields())
    feicao.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(*summary.centroide_geo)))
    marcador.dataProvider().addFeatures([feicao])
    marcador.updateExtents()
    marcador.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({
        # Retângulo vermelho vazado (guia do cliente): a UF realçada aparece dentro dele, mesmo no DF.
        "name": "square", "color": "0,0,0,0", "outline_color": "189,50,49,255", "outline_width": "0.4",
        "size": str(_MARCADOR_ENCARTE),
    })))
    camadas.insert(0, marcador)
    for camada in (base, destaque if len(uf) == 2 and uf.isalpha() else None, marcador):
        if camada is not None:
            project.addMapLayer(camada)
    mapa = QgsLayoutItemMap(layout)
    mapa.setCrs(QgsCoordinateReferenceSystem("EPSG:4674"))
    mapa.setLayers(camadas)
    mapa.setKeepLayerSet(True)
    mapa.setBackgroundEnabled(True)
    mapa.setBackgroundColor(QColor("white"))
    mapa.attemptMove(QgsLayoutPoint(x, y))
    mapa.attemptResize(QgsLayoutSize(largura_mapa, altura_mapa))
    mapa.zoomToExtent(extent)
    mapa.setFrameEnabled(True)
    layout.addLayoutItem(mapa)
    topo = y + altura_mapa + 1
    for linhas in creditos:
        rotulo = _label(layout, "\n".join(linhas), _FONTE_MINIMA, x, topo)
        rotulo.attemptResize(QgsLayoutSize(largura, 3 * len(linhas)))
        topo += 3 * len(linhas)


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


def _rotulos_grade(
    layout: QgsPrintLayout, mapa: QgsLayoutItemMap, intervalo: float, longitude_no_topo: bool = False, canto: float = 0.0,
) -> list[tuple[str, float, str]]:
    """(eixo da grade, valor em graus, texto GMS) das linhas que cruzam a moldura com o rótulo inteiro dentro dela.

    Longitude no lado inferior (ou superior, com longitude_no_topo), latitude no esquerdo; rótulo que passaria do
    canto é omitido (a cruzeta fica). Em UTM o meridiano é inclinado: a posição é medida na borda do rótulo.
    canto (mm): com os dois eixos por dentro da moldura, faixa do canto superior esquerdo reservada ao outro eixo.
    """
    geo = QgsCoordinateReferenceSystem("EPSG:4674")
    contexto = QgsProject.instance().transformContext()
    para_geo = QgsCoordinateTransform(mapa.crs(), geo, contexto)
    para_mapa = QgsCoordinateTransform(geo, mapa.crs(), contexto)
    e = mapa.extent()
    cantos = [para_geo.transform(QgsPointXY(x, y)) for x in (e.xMinimum(), e.xMaximum())
              for y in (e.yMinimum(), e.yMaximum())]
    borda_lon = e.yMaximum() if longitude_no_topo else e.yMinimum()
    lat_da_borda = para_geo.transform(QgsPointXY(e.center().x(), borda_lon)).y()
    lon_esquerda = para_geo.transform(QgsPointXY(e.xMinimum(), e.center().y())).x()
    passo_s = intervalo * 3600
    casas = 0 if passo_s >= 1 else 1 if passo_s >= 0.1 else 2
    # Tamanho real do mapa na folha: o dos originais (MAPA_LARGURA × MAPA_ALTURA) ou o da moldura.
    largura_mm, altura_mm = mapa.sizeWithUnits().width(), mapa.sizeWithUnits().height()
    rotulos = []
    for eixo, valores in (("lon", [c.x() for c in cantos]), ("lat", [c.y() for c in cantos])):
        primeiro = math.ceil(min(valores) / intervalo - 1e-9)
        ultimo = math.floor(max(valores) / intervalo + 1e-9)
        for k in range(primeiro, ultimo + 1):
            valor = k * passo_s / 3600  # múltiplo exato do intervalo, sem acumular erro
            texto = format_gms(valor, eixo, casas)
            if eixo == "lon":
                ponto = para_mapa.transform(QgsPointXY(valor, lat_da_borda))
                posicao, lado = (ponto.x() - e.xMinimum()) / e.width() * largura_mm, largura_mm
                inicio, fim = canto, 0.0  # canto à esquerda: faixa da latitude
            else:
                ponto = para_mapa.transform(QgsPointXY(lon_esquerda, valor))
                posicao, lado = (ponto.y() - e.yMinimum()) / e.height() * altura_mm, altura_mm
                inicio, fim = 0.0, canto  # canto no topo: faixa da longitude
            meio = medir(layout, texto, _FONTE_GRADE)[0] / 2 + 1
            if meio + inicio <= posicao <= lado - meio - fim:
                rotulos.append(("x" if eixo == "lon" else "y", valor, texto))
    return rotulos


def _grade_gms(
    layout: QgsPrintLayout, mapa: QgsLayoutItemMap, latitude_dentro: bool = False, longitude_no_topo: bool = False,
    contorno: bool = False,
) -> None:
    """Grade geográfica SIRGAS 2000 (EPSG:4674) sobre o mapa em UTM: cruzetas discretas e rótulos GMS na moldura.

    Os formatos GMS nativos do QGIS usam E/W; os rótulos vêm de format_gms (L/O) por uma expressão gerada aqui,
    só com textos calculados — nada do usuário entra nela.
    latitude_dentro: rótulos de latitude por dentro da borda esquerda, onde por fora passariam da margem.
    longitude_no_topo: rótulos de longitude por dentro da borda de cima, onde embaixo passariam da margem ou
    cruzariam os quadros abaixo do mapa.
    contorno: halo branco nos rótulos, para uma cruz da grade junto da borda não riscar o texto.
    """
    e = mapa.extent()
    para_geo = QgsCoordinateTransform(mapa.crs(), QgsCoordinateReferenceSystem("EPSG:4674"),
                                      QgsProject.instance().transformContext())
    cantos = [para_geo.transform(QgsPointXY(x, y)) for x in (e.xMinimum(), e.xMaximum())
              for y in (e.yMinimum(), e.yMaximum())]
    extensao = max(max(c.x() for c in cantos) - min(c.x() for c in cantos),
                   max(c.y() for c in cantos) - min(c.y() for c in cantos))
    intervalo = intervalo_grade(extensao)
    # Os dois eixos por dentro dividem o canto superior esquerdo: cada um deixa ao outro a altura do rótulo + 1 mm
    # de distância da moldura + 0,5 mm de folga.
    canto = medir(layout, "0", _FONTE_GRADE)[1] + 1.5 if latitude_dentro and longitude_no_topo else 0.0
    casos = " ".join(
        f"WHEN @grid_axis = '{eixo}' AND abs(@grid_number - ({valor!r})) < {intervalo / 1000!r} "
        f"THEN {QgsExpression.quotedString(texto)}"
        for eixo, valor, texto in _rotulos_grade(layout, mapa, intervalo, longitude_no_topo, canto)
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
    if contorno:
        halo = QgsTextBufferSettings()
        halo.setEnabled(True)
        halo.setSize(0.8)  # mm (unidade padrão)
        halo.setColor(QColor("#FFFFFF"))
        formato.setBuffer(halo)
    grade.setAnnotationTextFormat(formato)
    grade.setAnnotationFrameDistance(1)
    lado, modo = QgsLayoutItemMapGrid.BorderSide, QgsLayoutItemMapGrid.DisplayMode
    for borda, exibir in ((lado.Left, modo.LatitudeOnly), (lado.Bottom, modo.LongitudeOnly),
                          (lado.Top, modo.HideAll), (lado.Right, modo.HideAll)):
        grade.setAnnotationDisplay(exibir, borda)
        grade.setAnnotationPosition(QgsLayoutItemMapGrid.AnnotationPosition.OutsideMapFrame, borda)
    if latitude_dentro:
        grade.setAnnotationPosition(QgsLayoutItemMapGrid.AnnotationPosition.InsideMapFrame, lado.Left)
    if longitude_no_topo:
        grade.setAnnotationDisplay(modo.HideAll, lado.Bottom)
        grade.setAnnotationDisplay(modo.LongitudeOnly, lado.Top)
        grade.setAnnotationPosition(QgsLayoutItemMapGrid.AnnotationPosition.InsideMapFrame, lado.Top)
        grade.setAnnotationDirection(QgsLayoutItemMapGrid.AnnotationDirection.Horizontal, lado.Top)
    grade.setAnnotationDirection(QgsLayoutItemMapGrid.AnnotationDirection.Vertical, lado.Left)
    grade.setAnnotationDirection(QgsLayoutItemMapGrid.AnnotationDirection.Horizontal, lado.Bottom)
    mapa.grids().addGrid(grade)
    mapa.updateBoundingRect()


def _autoria(
    layout: QgsPrintLayout, x: float = COLUNA_DIREITA[0], base: float = QUADRO_BASE, lado: float = _MARCA_LADO,
) -> None:
    """Marca do GeoLume e "Gerado pelo GeoLume", com a base em `base`.

    Originais: na faixa do quadro de fontes, abaixo da legenda lateral (termina em y ≈ 186).
    Molduras: no rodapé do quadro "Dados técnicos", com a marca menor. Independente da logo do cliente.
    """
    y = base - lado
    marca = QgsLayoutItemPicture(layout)
    marca.setId("Marca GeoLume")
    marca.setPicturePath(str(MARCA_GEOLUME), Qgis.PictureFormat.Raster)
    marca.setResizeMode(QgsLayoutItemPicture.ResizeMode.Zoom)
    marca.attemptMove(QgsLayoutPoint(x, y))
    marca.attemptResize(QgsLayoutSize(lado, lado))
    layout.addLayoutItem(marca)
    texto = _label(layout, TEXTO_AUTORIA, _FONTE_AUTORIA, 0, 0)
    texto.attemptMove(QgsLayoutPoint(x + lado + 1.5, y + (lado - texto.sizeWithUnits().height()) / 2))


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


def _rosa_dos_ventos(
    layout: QgsPrintLayout,
    mapa: QgsLayoutItemMap,
    pos_x: float = _ROSA_X,
    pos_y: float = _ROSA_Y,
    lado: float = _ROSA_LADO,
    tamanho_fonte: float = _FONTE_ROSA,
) -> list[QgsLayoutItem]:
    """Rosa dos ventos vinculada ao mapa, com N (negrito), S, L e O em volta.

    O mapa é sempre norte para cima, então as letras (rótulos fixos) ficam coerentes com o giro da figura.
    """
    rosa = QgsLayoutItemPicture(layout)
    rosa.setPicturePath(str(ROSA_DOS_VENTOS), Qgis.PictureFormat.SVG)
    rosa.setLinkedMap(mapa)
    rosa.attemptMove(QgsLayoutPoint(pos_x, pos_y))
    rosa.attemptResize(QgsLayoutSize(lado, lado))
    layout.addLayoutItem(rosa)
    cx, cy = pos_x + lado / 2, pos_y + lado / 2
    itens = [rosa]
    for letra in ("N", "S", "L", "O"):
        rotulo = _label(layout, letra, tamanho_fonte, 0, 0)
        if letra == "N":
            formato = rotulo.textFormat()
            fonte = formato.font()
            fonte.setBold(True)
            formato.setFont(fonte)
            rotulo.setTextFormat(formato)
            rotulo.adjustSizeToText()
        largura, altura = rotulo.sizeWithUnits().width(), rotulo.sizeWithUnits().height()
        x, y = {
            "N": (cx - largura / 2, pos_y - altura),
            "S": (cx - largura / 2, pos_y + lado),
            "L": (pos_x + lado, cy - altura / 2),
            "O": (pos_x - largura, cy - altura / 2),
        }[letra]
        rotulo.attemptMove(QgsLayoutPoint(x, y))
        itens.append(rotulo)
    return itens


# Distância mínima (mm) entre o contorno do imóvel e as caixas opacas que a moldura põe sobre o mapa.
_FOLGA_CAIXAS = 2.0


def _caixas_sobre_o_mapa(moldura: Moldura) -> list[Caixa]:
    """Caixas opacas desenhadas por cima do mapa: módulos do Compacto e norte do Mapa alto."""
    mx, my, mw, mh = moldura.mapa
    caixas = (moldura.imovel, moldura.tecnico, moldura.legenda, moldura.orientacao, moldura.tabela, moldura.encarte)
    return [c for c in caixas if c and c[0] < mx + mw and mx < c[0] + c[2] and c[1] < my + mh and my < c[1] + c[3]]


def _enquadrar_na_area_visivel(mapa: QgsLayoutItemMap, geometria: QgsGeometry, moldura: Moldura) -> None:
    """Se o contorno ficaria sob uma caixa opaca, reenquadra o imóvel na maior área livre do mapa.

    Áreas livres: os retângulos do mapa sem nenhuma caixa, a _FOLGA_CAIXAS delas. O imóvel ocupa o que der a maior
    escala, com a mesma folga de 10% de cada lado e escala legível; o quadro do mapa e o fundo sob as caixas não
    mudam. Sem contato, o enquadramento no mapa inteiro fica como está.
    """
    caixas = _caixas_sobre_o_mapa(moldura)
    if not caixas:
        return
    mx, my, mw, mh = moldura.mapa
    e = mapa.extent()
    k = e.width() / mw  # unidades do mapa (m) por mm da folha
    folga = _FOLGA_CAIXAS

    def no_mapa(c: Caixa) -> QgsGeometry:
        x0, y0, x1, y1 = c[0] - folga, c[1] - folga, c[0] + c[2] + folga, c[1] + c[3] + folga
        return QgsGeometry.fromRect(QgsRectangle(e.xMinimum() + (x0 - mx) * k, e.yMaximum() - (y1 - my) * k,
                                                 e.xMinimum() + (x1 - mx) * k, e.yMaximum() - (y0 - my) * k))

    if not any(geometria.intersects(no_mapa(c)) for c in caixas):
        return
    ocupadas = [(c[0] - folga, c[1] - folga, c[0] + c[2] + folga, c[1] + c[3] + folga) for c in caixas]
    xs = sorted({mx, mx + mw, *(min(max(v, mx), mx + mw) for o in ocupadas for v in (o[0], o[2]))})
    ys = sorted({my, my + mh, *(min(max(v, my), my + mh) for o in ocupadas for v in (o[1], o[3]))})
    imovel = geometria.boundingBox()
    candidatos = [
        # Na mesma escala, a área maior: o imóvel fica mais centralizado.
        (max(imovel.width() * 1.2 / (x1 - x0), imovel.height() * 1.2 / (y1 - y0)), -(x1 - x0) * (y1 - y0),
         x0, y0, x1 - x0, y1 - y0)
        for x0, x1 in itertools.combinations(xs, 2) for y0, y1 in itertools.combinations(ys, 2)
        if all(x1 <= o[0] or o[2] <= x0 or y1 <= o[1] or o[3] <= y0 for o in ocupadas)
    ]
    if not candidatos:
        raise RuntimeError("moldura sem área livre para o imóvel")  # não ocorre nas molduras atuais
    k_area, _, fx, fy, fw, fh = min(candidatos)
    k = denominador_legivel(k_area * 1000) / 1000  # arredonda a escala para cima: o imóvel continua cabendo
    centro = imovel.center()
    x_min = centro.x() - (fx + fw / 2 - mx) * k
    y_max = centro.y() + (fy + fh / 2 - my) * k
    mapa.setExtent(QgsRectangle(x_min, y_max - mh * k, x_min + mw * k, y_max))


def montar_mapa(
    summary: ParcelSummary,
    title: str = TITULO_PADRAO,
    *,
    prancha: Prancha | None = None,
    logo: Path | None = None,
    comparativo: Comparativo | None = None,
) -> tuple[QgsProject, QgsPrintLayout]:
    """Monta a prancha; o chamador guarda o projeto enquanto usar o layout. comparativo: só no layout de dois anos."""
    prancha = prancha or Prancha()
    if prancha.legenda == COMPARATIVO:
        if comparativo is None:
            raise ValueError("o Comparativo precisa dos dois períodos")
        prancha = dataclasses.replace(prancha, alfa_preenchimento=0.0)  # a cobertura aparece dentro do imóvel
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
    if comparativo and moldura and moldura.mapa_final:
        mapa_final = QgsLayoutItemMap(layout)
        mapa_final.attemptMove(QgsLayoutPoint(*moldura.mapa_final[:2]))
        mapa_final.attemptResize(QgsLayoutSize(*moldura.mapa_final[2:]))
        mapa_final.setCrs(layer.crs())
        mapa_final.setExtent(mapa.extent())  # mesmo tamanho e mesma extensão: escala idêntica
        mapa_final.setFrameEnabled(True)
        layout.addLayoutItem(mapa_final)
        for quadro, ano, feicoes in ((mapa, prancha.ano_inicial, comparativo.inicial),
                                     (mapa_final, prancha.ano_final, comparativo.final)):
            cobertura = _camada_de_cobertura(f"Cobertura {ano}", summary.epsg, comparativo.classes, feicoes)
            project.addMapLayer(cobertura)
            quadro.setLayers([layer, cobertura])
            quadro.setKeepLayerSet(True)
        _faixa_titulo(layout, title, prancha, logo, moldura.moderna, guia=True)
        _montar_comparativo(project, layout, (mapa, mapa_final), moldura, summary, prancha, comparativo.classes)
        for quadro in (mapa, mapa_final):
            _grade_gms(layout, quadro, **_MOLDURAS_COM_GRADE[prancha.legenda])
        return project, layout
    if moldura:
        _enquadrar_na_area_visivel(mapa, summary.geometry_utm, moldura)  # antes dos quadros: a escala aparece neles
        _montar_moldura(project, layout, mapa, moldura, summary, title, prancha, logo)
        if prancha.legenda in _MOLDURAS_COM_GRADE:
            _grade_gms(layout, mapa, **_MOLDURAS_COM_GRADE[prancha.legenda])
        return project, layout
    _grade_gms(layout, mapa)

    _faixa_titulo(layout, title, prancha, logo, moderna=False)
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
    comparativo: Comparativo | None = None,
) -> Path:
    project, layout = montar_mapa(summary, title, prancha=prancha, logo=logo, comparativo=comparativo)  # noqa: F841 — mantém o layout vivo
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
