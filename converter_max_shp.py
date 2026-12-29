"""Converte o mapa.max (MaxiCAD / dbMapa, DOURADOS-GEO 2002) para shapefiles.

Uso: python-qgis-ltr.bat converter_max_shp.py <mapa.max> <pasta_saida> [epsg]
O formato foi deduzido por inspeção do arquivo; não há especificação oficial.
"""
import collections, csv, os, re, struct, sys, unicodedata
from osgeo import ogr, osr

src, out = sys.argv[1], sys.argv[2]
epsg = int(sys.argv[3]) if len(sys.argv) > 3 else 29191  # SAD69 / UTM 21S (presumido)
b = open(src, 'rb').read()
N = len(b)
u = lambda o: struct.unpack_from('<I', b, o)[0]
h = lambda o: struct.unpack_from('<H', b, o)[0]
dbl = lambda o: struct.unpack_from('<d', b, o)[0]


def cstr(o, n):
    return b[o:o + n].split(b'\0')[0].decode('cp1252', 'replace')


def isent(e):
    return 0 < e < N - 100 and b[e] == 0x48 and 65 <= b[e + 1] <= 90 and b[e + 2:e + 4] == b'\0\0'


# tabela de níveis (camadas): ponteiros a partir de 0x3c, índice = número do nível
levels = {}
first_rec = u(0x3c)
for i in range((first_rec - 0x3c) // 4):
    p = u(0x3c + 4 * i)
    if first_rec <= p < N - 0x40:
        levels[i] = (p, cstr(p + 4, 32).strip())

# continuação de textos longos: 'X', primitiva, primitiva, 0, texto
cont = {}
for m in re.finditer(rb'X\x00\x00\x00', b):
    o = m.start()
    if o + 48 < N and u(o + 4) == u(o + 8) and u(o + 4) < N - 4 and b[u(o + 4):u(o + 4) + 2] == b'T\x01' and u(o + 12) == 0:
        cont[u(o + 4)] = cstr(o + 16, 32)


def text_size(e, text):
    # altura (m) estimada pela linha de base gravada no retângulo envolvente
    x0, y0, x1, y1 = struct.unpack_from('<4d', b, e + 28)
    size = 1.35 * ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 / max(len(text), 1)
    return size if 0 < size < 20000 else 0.0


def primitive(e):
    for p in (e + 60, u(e + 16)):
        if 0 < p < N - 80 and b[p:p + 1] in (b'P', b'T', b'S', b'C'):
            return p
    return None


def vertices(p):
    v, n, pts, seen = u(p + 12), u(p + 20), [], set()
    while 0 < v < N - 40 and b[v] in (0x31, 0x32) and v not in seen and len(pts) < n:
        seen.add(v)
        pts.append((dbl(v + 4), dbl(v + 12), dbl(v + 20)))
        v = u(v + 28)
    return pts, n


def plausible(x, y):
    return 1e4 < abs(x) < 2e6 and 1e6 < abs(y) < 1.1e7


ogr.UseExceptions()
osr.UseExceptions()
srs = osr.SpatialReference()
srs.ImportFromEPSG(epsg)
drv = ogr.GetDriverByName('ESRI Shapefile')
os.makedirs(out, exist_ok=True)


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_')[:40] or 'sem_nome'


GEOM = {'pol': ogr.wkbPolygon25D, 'lin': ogr.wkbLineString25D, 'pto': ogr.wkbPoint25D, 'txt': ogr.wkbPoint25D}
FIELDS = {'pol': [], 'lin': [], 'pto': [('TIPO', ogr.OFTString, 10), ('SIMBOLO', ogr.OFTInteger, 6), ('RAIO', ogr.OFTReal, 12)],
          'txt': [('TEXTO', ogr.OFTString, 120), ('ANGULO', ogr.OFTReal, 10), ('TAM', ogr.OFTReal, 12)]}

summary, stats = [], collections.Counter()
for num, (rec, name) in sorted(levels.items()):
    buckets = collections.defaultdict(list)
    e, seen = u(rec + 0x38), set()
    while isent(e) and e not in seen:
        seen.add(e)
        kind, lvl, eid = chr(b[e + 1]), h(e + 6), u(e + 8)
        k = u(e + 12)
        key = cstr(k + 2, 20) if 0 < k < N - 40 and b[k:k + 2] == b'E\0' else ''
        nxt = u(e + 20)
        p = primitive(e)
        if lvl != num or p is None:
            if eid:
                stats['ignoradas_' + kind] += 1
        elif chr(b[p]) == 'P':
            pts, n = vertices(p)
            pts = [q for q in pts if plausible(q[0], q[1])]
            if len(pts) != n:
                stats['linhas_incompletas'] += 1
            if len(pts) >= 4 and pts[0][:2] == pts[-1][:2]:
                buckets['pol'].append((eid, key, pts[:-1] + [pts[0]], {}))
            elif len(pts) >= 2:
                buckets['lin'].append((eid, key, pts, {}))
            elif pts:
                buckets['pto'].append((eid, key, pts, {'TIPO': 'vertice'}))
        elif chr(b[p]) == 'T':
            x, y = dbl(p + 0x28), dbl(p + 0x30)
            if plausible(x, y):
                text = cstr(p + 4, 32) + cont.get(p, '')
                buckets['txt'].append((eid, key, [(x, y, 0.0)], {'TEXTO': text, 'ANGULO': dbl(p + 0x40), 'TAM': text_size(e, text)}))
            else:
                stats['textos_sem_coordenada'] += 1
        else:  # S = símbolo, C = círculo
            x, y, z = dbl(p + 4), dbl(p + 12), dbl(p + 20)
            if plausible(x, y):
                extra = {'TIPO': 'circulo', 'RAIO': dbl(p + 28)} if chr(b[p]) == 'C' else {'TIPO': 'simbolo', 'SIMBOLO': h(p + 2)}
                buckets['pto'].append((eid, key, [(x, y, z)], extra))
            else:
                stats['pontos_sem_coordenada'] += 1
        e = nxt

    for g, feats in buckets.items():
        fname = '%03d_%s_%s' % (num, slug(name), g)
        path = os.path.join(out, fname + '.shp')
        if os.path.exists(path):
            drv.DeleteDataSource(path)
        ds = drv.CreateDataSource(path)
        lyr = ds.CreateLayer(fname, srs, GEOM[g], options=['ENCODING=UTF-8'])
        for fn, ft, w in [('ID', ogr.OFTInteger, 10), ('CHAVE', ogr.OFTString, 20), ('CAMADA', ogr.OFTString, 40)] + FIELDS[g]:
            fd = ogr.FieldDefn(fn, ft)
            fd.SetWidth(w)
            if ft == ogr.OFTReal:
                fd.SetPrecision(3)
            lyr.CreateField(fd)
        for eid, key, pts, extra in feats:
            f = ogr.Feature(lyr.GetLayerDefn())
            f.SetField('ID', eid)
            f.SetField('CHAVE', key)
            f.SetField('CAMADA', name)
            for fn, v in extra.items():
                f.SetField(fn, v)
            if g in ('pto', 'txt'):
                geom = ogr.Geometry(GEOM[g])
                geom.AddPoint(*pts[0])
            else:
                line = ogr.Geometry(ogr.wkbLinearRing if g == 'pol' else GEOM[g])
                for q in pts:
                    line.AddPoint(*q)
                if g == 'pol':
                    geom = ogr.Geometry(GEOM[g])
                    geom.AddGeometry(line)
                else:
                    geom = line
            f.SetGeometry(geom)
            lyr.CreateFeature(f)
        ds = None
        summary.append((num, name, g, len(feats), fname + '.shp'))

with open(os.path.join(out, '_camadas.csv'), 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.writer(fh, delimiter=';')
    w.writerow(['nivel', 'camada', 'geometria', 'feicoes', 'arquivo'])
    w.writerows(summary)

tot = collections.Counter()
for s in summary:
    tot[s[2]] += s[3]
print('niveis na tabela:', len(levels), '| shapefiles:', len(summary), '| feicoes:', dict(tot))
print('avisos:', dict(stats))
for t in (b'SAD', b'SIRGAS', b'WGS', b'Alegre', b'Datum', b'DATUM', b'Meridiano'):
    hits = {b[max(0, m.start() - 25):m.start() + 35].split(b'\0')[0].decode('cp1252', 'replace') for m in re.finditer(t, b)}
    if hits:
        print(t.decode(), sorted(hits)[:5])
