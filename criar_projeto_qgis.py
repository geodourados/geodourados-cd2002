"""Cria o projeto QGIS com cores, rótulos e escalas parecidos com os do DOURADOS-GEO 2002.

Uso: python-qgis-ltr.bat criar_projeto_qgis.py <pasta_shp> <projeto.qgz> <mapa.max>
Cores: lidas do mapa.max (água ajustada ao azul visto no programa).
Escalas: textos pela altura original; demais camadas por estimativa.
"""
import collections, csv, os, re, struct, sys
from qgis.core import (Qgis, QgsApplication, QgsProject, QgsVectorLayer, QgsPalLayerSettings, QgsProperty,
                       QgsVectorLayerSimpleLabeling, QgsTextFormat, QgsUnitTypes, QgsMarkerSymbol,
                       QgsLineSymbol, QgsFillSymbol, QgsSingleSymbolRenderer, QgsNullSymbolRenderer,
                       QgsRectangle, QgsReferencedRectangle, QgsRasterLayer, QgsRasterTransparency)
from qgis.PyQt.QtGui import QColor, QFont

app = QgsApplication([], False)
app.initQgis()
shp, dest, maxfile = sys.argv[1], sys.argv[2], sys.argv[3]

b = open(maxfile, 'rb').read()
u = lambda o: struct.unpack_from('<I', b, o)[0]
colors, first = {}, u(0x3c)
for i in range((first - 0x3c) // 4):
    p = u(0x3c + 4 * i)
    if first <= p < len(b) - 0x40:
        c = u(p + 0x1c)  # COLORREF 0x00BBGGRR
        colors[i] = '#%02x%02x%02x' % (c & 255, c >> 8 & 255, c >> 16 & 255)

AGUA = '#0a84ff'
GERAL = {11, 12, 13, 14, 16, 855, 856, 857, 858, 924, 932, 933, 936, 937, 938, 939, 940, 941, 942, 952, 953, 961, 962, 978, 980}
EIXOS = {95, 104, 109}
# temas, legendas e itens auxiliares: desligados ao abrir
DESLIGADAS = (set(range(0, 11)) | {17} | set(range(18, 28)) | set(range(33, 95)) | set(range(146, 284))
              | {110, 115, 500, 505, 749, 751, 752, 753, 850, 923, 927, 930, 963, 965, 970})


def cor(num, name):
    if re.search(r'c[oó]rreg|\brios?\b|hidrogr|lagoa', name, re.I):
        return AGUA
    if num == 12:  # perímetro urbano: preto no programa
        return '#000000'
    c = colors.get(num, '#000000')
    return '#b4a000' if c == '#ffff00' else c


def transparencia_branco():
    t = QgsRasterTransparency()
    px = QgsRasterTransparency.TransparentThreeValuePixel(255, 255, 255, 0)
    t.setTransparentThreeValuePixelList([px])
    return t


def nivel_do_no(no):
    filho = no.findLayers()[0] if hasattr(no, 'findLayers') else no
    return int(os.path.basename(filho.layer().source()).split('_')[0])


def faixa(num):
    """(escala mais afastada, escala mais próxima); 0 = sem limite."""
    if num in {13, 14, 16, 855, 856, 857, 858}:
        return 0, 200000
    if num in GERAL:
        return 0, 0
    if num in EIXOS:
        return 100000, 0
    if num in (600, 612, 677, 690, 798, 810, 870):
        return 30000, 0
    if 600 <= num < 700:
        return 8000, 0
    return 25000, 0


with open(os.path.join(shp, '_camadas.csv'), encoding='utf-8-sig') as fh:
    rows = list(csv.DictReader(fh, delimiter=';'))

prj = QgsProject.instance()
root = prj.layerTreeRoot()
# lista igual à do CD: uma entrada por camada original, na ordem dos níveis;
# quando a camada mistura geometrias, vira um grupo com o nome dela
names = {'txt': 'Textos', 'pto': 'Pontos', 'lin': 'Linhas', 'pol': 'Polígonos'}
por_nivel = collections.Counter(int(r['nivel']) for r in rows)
groups, ordem, camadas = {}, {g: [] for g in names}, {}
ext_geral = QgsRectangle(648000, 7495000, 802000, 7590000)

for r in sorted(rows, key=lambda r: int(r['nivel'])):
    num, g, name = int(r['nivel']), r['geometria'], r['camada']
    lyr = QgsVectorLayer(os.path.join(shp, r['arquivo']), name if por_nivel[num] == 1 else names[g], 'ogr')
    if not lyr.isValid():
        print('falhou:', r['arquivo'])
        continue
    color = cor(num, name)
    if g == 'lin':
        sym = QgsLineSymbol.createSimple({'line_color': color, 'line_width': '0.5' if num in (12, 978) else '0.2'})
        lyr.setRenderer(QgsSingleSymbolRenderer(sym))
    elif g == 'pol':
        fill = num in {855, 856, 857}
        sym = QgsFillSymbol.createSimple({'style': 'solid' if fill else 'no', 'color': color,
                                          'outline_color': color, 'outline_width': '0.5' if num in (12, 978) else '0.2'})
        lyr.setRenderer(QgsSingleSymbolRenderer(sym))
    elif g == 'pto':
        if num in (932, 980):  # sedes de distrito
            sym = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '#500000', 'outline_color': '#500000', 'size': '2.2'})
        elif num == 630:  # árvores
            sym = QgsMarkerSymbol.createSimple({'name': 'cross', 'outline_color': color, 'color': color, 'size': '2.5'})
            sym.setSizeUnit(QgsUnitTypes.RenderMapUnits)
        else:
            sym = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '0,0,0,0', 'outline_color': color, 'size': '2'})
            sym.setSizeUnit(QgsUnitTypes.RenderMapUnits)
            sym.symbolLayer(0).setDataDefinedProperty(
                sym.symbolLayer(0).PropertySize, QgsProperty.fromExpression('if("RAIO" > 0, "RAIO" * 2, 2)'))
        lyr.setRenderer(QgsSingleSymbolRenderer(sym))
    else:
        lyr.setRenderer(QgsNullSymbolRenderer())
        s = QgsPalLayerSettings()
        s.fieldName = 'TEXTO'
        fmt = QgsTextFormat()
        fmt.setFont(QFont('Arial'))
        fmt.setColor(QColor(color))
        fmt.setSize(10)
        fmt.setSizeUnit(QgsUnitTypes.RenderMapUnits)
        s.setFormat(fmt)
        s.placement = Qgis.LabelPlacement.OverPoint
        s.displayAll = True
        dd = s.dataDefinedProperties()
        for prop, expr in ((QgsPalLayerSettings.Size, 'if("TAM" > 0, "TAM", 3)'),
                           (QgsPalLayerSettings.LabelRotation, '-"ANGULO"'),
                           (QgsPalLayerSettings.PositionX, '$x'), (QgsPalLayerSettings.PositionY, '$y'),
                           (QgsPalLayerSettings.Hali, "'Left'"), (QgsPalLayerSettings.Vali, "'Base'"),
                           # só desenha textos entre 1,8 mm e 9 mm de altura na tela
                           (QgsPalLayerSettings.Show, '"TAM" * 1000 / @map_scale BETWEEN 1.8 AND 9')):
            dd.setProperty(prop, QgsProperty.fromExpression(expr))
        # repetidos ou de detalhe: o programa não os mostra na visão do município
        limite = {111: 150000, 112: 150000, 925: 80000, 926: 200000, 942: 100000, 971: 20000, 982: 20000, 983: 20000, 984: 20000}.get(num)
        show = '"TAM" * 1000 / @map_scale BETWEEN 1.8 AND 9'
        if limite:
            show += ' AND @map_scale <= %d' % limite
        if num == 941:
            show += ' AND (@map_scale <= 150000 OR "TEXTO" IN (\'Área Indígena\', \'de Dourados\'))'
        if num in {11, 13, 16, 858}:  # títulos: somem quando se aproxima
            show += ' AND @map_scale >= 200000'
        dd.setProperty(QgsPalLayerSettings.Show, QgsProperty.fromExpression(show))
        s.setDataDefinedProperties(dd)
        lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
        lyr.setLabelsEnabled(True)
    if g != 'txt':
        longe, perto = faixa(num)
        if longe or perto:
            lyr.setScaleBasedVisibility(True)
            lyr.setMinimumScale(longe)
            lyr.setMaximumScale(perto)
    prj.addMapLayer(lyr, False)
    pai = root
    if por_nivel[num] > 1:
        if num not in groups:
            groups[num] = root.addGroup(name)
            groups[num].setExpanded(False)
            groups[num].setItemVisibilityChecked(num not in DESLIGADAS)
        pai = groups[num]
    node = pai.addLayer(lyr)
    node.setItemVisibilityChecked(num not in DESLIGADAS)
    node.setExpanded(False)
    ordem[g].append(lyr)
    camadas[(num, g)] = lyr

crs = lyr.crs()
# brasão colorido: bitmap embutido no arquivo (nível 15), gravado como raster georreferenciado
e = u(u(0x3c + 4 * 15) + 0x38)
ini = b.find(b'BM', e, e + 200)
if ini > 0:
    x0, y0, x1, y1 = struct.unpack_from('<4d', b, e + 28)
    w, h = struct.unpack_from('<ii', b, ini + 18)
    img = os.path.join(os.path.dirname(dest), 'brasao.bmp')
    open(img, 'wb').write(b[ini:ini + u(ini + 2)])
    px, py = (x1 - x0) / w, (y1 - y0) / abs(h)
    open(img[:-4] + '.bpw', 'w').write('%r\n0\n0\n%r\n%r\n%r\n' % (px, -py, x0 + px / 2, y1 - py / 2))
    ras = QgsRasterLayer(img, 'BRASÂO - COLOR')
    if ras.isValid():
        ras.setCrs(crs)
        ras.renderer().setRasterTransparency(transparencia_branco())
        ras.setScaleBasedVisibility(True)
        ras.setMinimumScale(0)
        ras.setMaximumScale(200000)
        prj.addMapLayer(ras, False)
        antes = [n for n in root.children() if nivel_do_no(n) < 15]
        root.insertLayer(len(antes), ras)
        ordem['txt'].insert(0, ras)

# ordem de desenho independente da lista: textos por cima, polígonos por baixo
root.setCustomLayerOrder([l for g in ('txt', 'pto', 'lin', 'pol') for l in ordem[g]])
root.setHasCustomLayerOrder(True)

prj.setCrs(crs)
prj.setBackgroundColor(QColor('white'))
prj.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(ext_geral, crs))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout_impressao import criar_layouts
criar_layouts(prj, camadas)
ok = prj.write(dest)
print('projeto gravado:', ok, '| camadas:', len(prj.mapLayers()))
sys.stdout.flush()
os._exit(0 if ok else 1)

# o QGIS grava o nome e o usuário do Windows no projeto: retira antes de publicar
import re, zipfile
with zipfile.ZipFile(dest) as z:
    itens = [(n, z.read(n)) for n in z.namelist()]
with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
    for n, dados in itens:
        if n.endswith('.qgs'):
            t = re.sub(r'(saveUser(?:Full)?)="[^"]*"', r'\1=""', dados.decode('utf-8'))
            dados = re.sub(r'<author>[^<]*</author>', '<author></author>', t).encode('utf-8')
        z.writestr(n, dados)
