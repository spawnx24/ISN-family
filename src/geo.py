"""Карта для раздела «Места»: python3 -I src/geo.py папка_natural_earth места.json сёла.json итог.json
Папка: файлы Natural Earth в формате geojson (land, lakes, rivers, railroads, границы, города), масштаб 1:10m.
Места: [{lat,lng}], вокруг них карта подробнее. Сёла: [[широта, долгота, название]].
Проекция коническая равноугольная Ламберта, единица 100 метров, ось y вниз."""
import sys,json,math
import shapely
from shapely.geometry import shape,Point,box
from shapely.ops import unary_union,linemerge
src,places,villages,out=sys.argv[1:5]
R=63710;A,B,C=[math.radians(v) for v in (48,62,80)]
t=lambda f:math.tan(math.pi/4+f/2)
N=math.log(math.cos(A)/math.cos(B))/math.log(t(B)/t(A));F=R*math.cos(A)*t(A)**N/N;Y0=F/t(math.radians(56))**N
def pr(x,y,z=None):
    r=F/t(math.radians(y))**N;a=N*(math.radians(x)-C);return r*math.sin(a),r*math.cos(a)-Y0
def load(n): return json.load(open(f'{src}/{n}.json',encoding='utf-8'))['features']
VIEW=box(-12,22,170,77);LINES=box(-12,46.4,170,77);STATES=box(-12,30,170,77).difference(box(32,43.5,37,46.4))   # южнее рисуются только суша и границы стран
dense=lambda g:g.segmentize(1.5)
def geo(f,area=VIEW):
    g=f.get('geometry')
    if not g or not g['coordinates']: return None
    g=shape(g)
    if not g.intersects(area): return None
    if g.geom_type.endswith('Polygon') and not g.is_valid: g=g.buffer(0)
    g=g.intersection(area);return None if g.is_empty else shapely.transform(dense(g),lambda c:[pr(*q) for q in c])
pts=[Point(pr(p['lng'],p['lat'])) for p in json.load(open(places,encoding='utf-8')) if p.get('lat') and not p.get('far')]
focus=unary_union([p.buffer(1800) for p in pts]);close=unary_union([p.buffer(450) for p in pts])
def parts(g):
    if g.is_empty: return
    if hasattr(g,'geoms'):
        for q in g.geoms: yield from parts(q)
    elif g.geom_type!='Point': yield g
def ring(c,closed):
    c=[(round(x),round(y)) for x,y in c];s=f'M{c[0][0]} {c[0][1]}l';p=c[0];o=[]
    for q in c[1:]:
        if q!=p: o.append(f'{q[0]-p[0]} {q[1]-p[1]}');p=q
    return s+' '.join(o).replace(' -','-')+('z' if closed else '') if o else ''
def poly(gs,tol,least):
    r=''
    for g in gs:
        for q in parts(g.simplify(tol)):
            if q.geom_type=='Polygon' and q.area>least:
                for c in [q.exterior,*q.interiors]: r+=ring(c.coords,1)
    return r
def lines(gs,fine,rough,least=0):
    gs=[g for g in gs if g is not None]
    if not gs: return ''
    g=unary_union(gs);g=linemerge(g) if g.geom_type=='MultiLineString' else g;r=''
    for part,tol,m in((g.intersection(focus),fine,0),(g.difference(focus),rough,least)):
        for q in parts(part):
            if q.length>=m and q.geom_type=='LineString': r+=ring(q.simplify(tol).coords,0)
    return r
land=[geo(f) for f in load('ne_10m_land')];lakes=[geo(f) for f in load('ne_10m_lakes') if f['properties']['scalerank']<=6]
near=lambda g,d:g is not None and g.intersects(d)
riv={};names={}
for f in load('ne_10m_rivers_lake_centerlines')+load('ne_10m_rivers_europe'):
    g=geo(f,LINES)
    if g is None: continue
    k=f['properties']['scalerank'];big=k<=4
    if not big and not g.intersects(focus): continue
    riv.setdefault(big,[]).append(g if big else g.intersection(focus))
    n=f['properties'].get('name_ru')
    if n and g.intersects(focus): names.setdefault(n,[]).append(g.intersection(focus))
adm=[geo(f,LINES) for f in load('ne_10m_admin_1_states_provinces_lines') if f['properties'].get('ADM0_A3') in('RUS','BLR','KAZ','UKR','LTU','LVA','POL')]
ctry=[geo(f,STATES) for f in load('ne_50m_admin_0_boundary_lines_land')]
rail=[geo(f,LINES) for f in load('ne_10m_railroads') if f['geometry'] and (f['properties']['mult_track'] or 0)>=2]
rail=[g for g in rail if g is not None and g.intersects(box(-32000,-9000,16000,9000))]
lab=[]
for f in load('ne_10m_populated_places'):
    q=f['properties'];x,y=f['geometry']['coordinates'][:2]
    if not(8<x<150 and 46.4<y<73) : continue
    p=Point(pr(x,y));k=q['SCALERANK'];n=q.get('NAME_RU') or q.get('name_ru')
    if n and (k<=6 or p.intersects(focus)): lab.append([round(p.x),round(p.y),min(k,8),n])
for la,ln,n in json.load(open(villages,encoding='utf-8')):
    p=Point(pr(ln,la))
    if p.intersects(close) and not any(l[3]==n and math.hypot(l[0]-p.x,l[1]-p.y)<150 for l in lab): lab.append([round(p.x),round(p.y),10,n])
for f in load('ne_10m_admin_1_states_provinces'):
    q=f['properties']
    if q['adm0_a3'] in('RUS','BLR','KAZ') and q.get('name_ru'):
        g=geo(f,LINES)
        if g is None: continue
        c=g.representative_point();lab.append([round(c.x),round(c.y),20,q['name_ru']])
for f in load('ne_50m_admin_0_countries'):
    q=f['properties'];x,y=q['LABEL_X'],q['LABEL_Y']
    if q.get('NAME_RU') and 5<x<120 and 47<y<66: p=pr(x,y);lab.append([round(p[0]),round(p[1]),21,q['NAME_RU']])
for n,g in names.items():
    ls=[q for q in parts(unary_union(g)) if q.geom_type=='LineString']
    if ls and sum(q.length for q in ls)>900:
        q=max(ls,key=lambda q:q.length);c=q.interpolate(.5,normalized=True);lab.append([round(c.x),round(c.y),30,n])
o=dict(n=N,f=F,y0=Y0,lon=80,land=poly([g for g in land if g is not None],60,120000),lakes=poly([g for g in lakes if near(g,focus)],8,1500)+poly([g for g in lakes if g is not None and not near(g,focus)],30,90000),
 big=lines(riv.get(True,[]),4,40,1500),small=lines(riv.get(False,[]),7,25),adm=lines(adm,14,70,500),ctry=lines(ctry,8,40),rail=lines(rail,5,50,400),labels=sorted(lab,key=lambda l:l[2]))
json.dump(o,open(out,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print({k:len(v) for k,v in o.items() if hasattr(v,'__len__')})
