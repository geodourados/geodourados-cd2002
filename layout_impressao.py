"""Layouts de impressão A3 do projeto DOURADOS-GEO 2002."""
from qgis.core import (QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemPage,
                       QgsLayoutItemPicture, QgsLayoutItemScaleBar, QgsLayoutPoint, QgsLayoutSize,
                       QgsPrintLayout, QgsRectangle, QgsTextFormat, QgsUnitTypes, QgsApplication,
                       QgsLegendStyle)
from qgis.PyQt.QtGui import QColor, QFont

MM = QgsUnitTypes.LayoutMillimeters

FONTE = ('Fonte dos dados: CD DOURADOS-GEO 2002 — Fundação Instituto de Planejamento e Meio Ambiente '
         '(IPLAN) / Prefeitura Municipal de Dourados-MS.\n'
         'Base histórica, sem atualização posterior. Conversão do formato original (MaxiCAD). '
         'Sistema de referência presumido: SAD69 / UTM 21S (EPSG:29191).')

LAYOUTS = [
    ('A3 - Município', 'Município de Dourados - MS (2002)', (648000, 7495000, 802000, 7590000),
     [((978, 'lin'), 'Divisa de Dourados'), ((12, 'pol'), 'Perímetro urbano'), ((953, 'lin'), 'Rios'),
      ((961, 'lin'), 'Córregos'), ((937, 'lin'), 'Rodovia federal'), ((938, 'lin'), 'Rodovia estadual pavimentada'),
      ((939, 'lin'), 'Rodovia estadual não pavimentada'), ((924, 'lin'), 'Estradas'),
      ((932, 'pto'), 'Sede de distrito'), ((936, 'lin'), 'Reserva indígena'), ((936, 'pol'), 'Reserva indígena')]),
    ('A3 - Cidade', 'Cidade de Dourados - MS (2002)', (719500, 7535500, 734500, 7545500),
     [((12, 'pol'), 'Perímetro urbano'), ((95, 'lin'), 'Eixos principais'), ((953, 'lin'), 'Rios'),
      ((961, 'lin'), 'Córregos')]),
]


def rotulo(layout, texto, x, y, w, h, pontos, negrito=False):
    item = QgsLayoutItemLabel(layout)
    item.setText(texto)
    fonte = QFont('Arial')
    fonte.setBold(negrito)
    fmt = QgsTextFormat()
    fmt.setFont(fonte)
    fmt.setSize(pontos)
    fmt.setColor(QColor('black'))
    item.setTextFormat(fmt)
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(w, h, MM))
    return item


def criar_layouts(prj, camadas):
    """camadas: {(nivel, geometria): camada}."""
    gerente = prj.layoutManager()
    for nome, titulo, extensao, itens in LAYOUTS:
        lay = QgsPrintLayout(prj)
        lay.initializeDefaults()
        lay.setName(nome)
        lay.pageCollection().pages()[0].setPageSize('A3', QgsLayoutItemPage.Orientation.Landscape)

        mapa = QgsLayoutItemMap(lay)
        lay.addLayoutItem(mapa)
        mapa.attemptMove(QgsLayoutPoint(8, 22, MM))
        mapa.attemptResize(QgsLayoutSize(330, 250, MM))
        mapa.setCrs(prj.crs())
        mapa.zoomToExtent(QgsRectangle(*extensao))
        mapa.setFrameEnabled(True)
        mapa.setBackgroundColor(QColor('white'))

        rotulo(lay, titulo, 8, 7, 404, 12, 20, True)

        legenda = QgsLayoutItemLegend(lay)
        legenda.setTitle('Legenda')
        legenda.setLinkedMap(mapa)
        legenda.setAutoUpdateModel(False)
        raiz = legenda.model().rootGroup()
        raiz.removeAllChildren()
        vistos = set()
        for chave, texto in itens:
            camada = camadas.get(chave)
            if camada is None or texto in vistos:
                continue
            vistos.add(texto)
            no = raiz.addLayer(camada)
            no.setUseLayerName(False)
            no.setName(texto)
            no.setCustomProperty('legend/title-label', texto)
        for estilo, tamanho in ((QgsLegendStyle.Title, 12), (QgsLegendStyle.SymbolLabel, 9)):
            fmt = legenda.style(estilo).textFormat()
            fmt.setSize(tamanho)
            legenda.rstyle(estilo).setTextFormat(fmt)
        lay.addLayoutItem(legenda)
        legenda.attemptMove(QgsLayoutPoint(342, 22, MM))

        norte = QgsLayoutItemPicture(lay)
        norte.setPicturePath(QgsApplication.pkgDataPath() + '/svg/arrows/NorthArrow_02.svg')
        lay.addLayoutItem(norte)
        norte.attemptMove(QgsLayoutPoint(366, 180, MM))
        norte.attemptResize(QgsLayoutSize(22, 28, MM))

        barra = QgsLayoutItemScaleBar(lay)
        barra.setStyle('Single Box')
        barra.setLinkedMap(mapa)
        barra.setUnits(QgsUnitTypes.DistanceKilometers)
        barra.setUnitLabel('km')
        barra.setNumberOfSegments(2)
        barra.setNumberOfSegmentsLeft(0)
        barra.setUnitsPerSegment(10 if extensao[2] - extensao[0] > 50000 else 1)
        lay.addLayoutItem(barra)
        barra.attemptMove(QgsLayoutPoint(343, 220, MM))
        barra.update()

        escala = rotulo(lay, "Escala 1:[% format_number(round(map_get(item_variables('mapa'), 'map_scale'), -2), 0) %]",
                        343, 236, 70, 8, 10)
        mapa.setId('mapa')
        escala.refresh()

        rotulo(lay, FONTE, 8, 276, 404, 16, 9)
        gerente.addLayout(lay)
