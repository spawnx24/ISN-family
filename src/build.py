"""Сборка сайта: python3 -I build.py древо.ged настройки.json шаблон.html папка_шрифтов папка_фото итог.html [архив.json папка_снимков загруженные.json карта.json]
Архив: новые люди и связи, документы, снимки, запросы. Формат показан в example/archive.json.
Итог: файл целиком, рядом -claude.html (снимки лежат в хранилище страницы) и -guest.html (без закрытых записей).
Фото из папки берутся по имени <первые 12 символов имени файла в ссылке>.<расширение>"""
import sys,re,json,base64,os,glob
ged,conf,tpl,fonts,photos,out=sys.argv[1:7]
cfg=json.load(open(conf,encoding='utf-8'))
root=[];stack=[(-1,{'c':root})]
for line in open(ged,encoding='utf-8-sig').read().splitlines():
    m=re.match(r'\s*(\d+) (?:(@[^@]+@) )?(\S+) ?(.*)$',line)
    if not m:
        if line.strip() and stack[-1][0]>=0: stack[-1][1]['v']+='\n'+line   # перенос строки внутри текста
        continue
    l=int(m[1]);n={'id':m[2],'t':m[3],'v':m[4].strip(),'c':[]}
    while stack[-1][0]>=l: stack.pop()
    stack[-1][1]['c'].append(n);stack.append((l,n))
def kids(n,t): return [c for c in n['c'] if c['t']==t]
def val(n,*p):
    for t in p:
        k=kids(n,t)
        if not k: return ''
        n=k[0]
    return n['v']
ident=lambda s:s.strip('@')
got=miss=0
def media(url):
    global got,miss
    key=url.split('/')[-1][:12]
    f=glob.glob(os.path.join(photos,key+'.*'))
    if not f: miss+=1; return None
    got+=1
    mime={'jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png','webp':'image/webp','mp4':'video/mp4'}[f[0].rsplit('.',1)[1]]
    return 'data:%s;base64,%s'%(mime,base64.b64encode(open(f[0],'rb').read()).decode())
people=[];fams={}
for r in root:
    if r['t']=='INDI':
        name=val(r,'NAME');m=re.match(r'([^/]*)(?:/([^/]*)/)?',name)
        first,last=m[1].strip(),(m[2] or '').strip()
        nm=kids(r,'NAME')[0];surn=val(nm,'SURN')
        p=dict(id=ident(r['id']),first=first,last=last,maiden=surn if surn and surn!=last else '',sex=val(r,'SEX'),
            birth=val(r,'BIRT','DATE'),birthPlace=val(r,'BIRT','PLAC'),dead=bool(kids(r,'DEAT')),death=val(r,'DEAT','DATE'),
            note='\n'.join(x['v'] for x in kids(r,'NOTE')),photo=None,places=[],events=[])
        for o in kids(r,'OBJE'):
            u=media(val(o,'FILE'));p['photo']=u
            a=os.path.join(photos,'faces',val(o,'FILE').split('/')[-1][:12]+'.jpg')
            if os.path.exists(a): p['avatar']='data:image/jpeg;base64,'+base64.b64encode(open(a,'rb').read()).decode()
            if not u: p['lost']=1
        for x in kids(r,'PLAC'):
            t=val(x,'TITL');p['places'].append(dict(title=t,text=x['v'] if x['v']!=t else ''))
        for x in kids(r,'FACT'):
            t=val(x,'TITL');ph=[media(val(o,'FILE')) for o in kids(x,'OBJE')]
            p['events'].append(dict(title=t,date=val(x,'DATE'),text=x['v'] if x['v']!=t else '',photos=[a for a in ph if a],lost=ph.count(None)))
        people.append(p)
        # Телефоны и почта (RESI) намеренно не переносятся.
    if r['t']=='FAM':
        f=dict(h=ident(val(r,'HUSB')),w=ident(val(r,'WIFE')),married=bool(kids(r,'MARR')),div=bool(kids(r,'DIV')),kids=[ident(c['v']) for c in kids(r,'CHIL')])
        k=(f['h'],f['w'],tuple(f['kids']))
        fams.setdefault(k,f)   # одинаковые записи семьи сливаются
# Уточнения к GEDCOM лежат в отдельном закрытом файле настроек
drop=set(cfg.get('drop',[]))
assert not any(drop&{f['h'],f['w'],*f['kids']} for f in fams.values()),'удаляемая запись связана с семьёй'
people=[p for p in people if p['id'] not in drop]
for p in people: p.update(cfg.get('fix',{}).get(p['id'],{}))
arch={};imgs='';blob={}
if len(sys.argv)>8:
    arch=json.load(open(sys.argv[7],encoding='utf-8'));imgs=sys.argv[8]
    if len(sys.argv)>9 and os.path.exists(sys.argv[9]): blob=json.load(open(sys.argv[9]))
data=dict(title=cfg['title'],me=cfg['me'],ok=cfg.get('confirmed',[]),people=people,families=[dict(id='F%d'%i,**f) for i,f in enumerate(fams.values(),1)])
def face(file,x,y,r):
    import io
    from PIL import Image
    im=Image.open(f'{imgs}/{file}.jpg').convert('RGB');w=min(r*im.width,im.width/2,im.height/2);x=min(max(x*im.width,w),im.width-w);y=min(max(y*im.height,w),im.height-w)
    b=io.BytesIO();im.crop(tuple(round(v) for v in (x-w,y-w,x+w,y+w))).resize((440,440),Image.LANCZOS).save(b,'JPEG',quality=84)
    return 'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()
if arch:
    from PIL import Image
    by={p['id']:p for p in people};fam={f['id']:f for f in data['families']}
    for i,v in arch.get('fix',{}).items(): by[i].update(v)
    for i,v in arch.get('famfix',{}).items():
        fam[i]['kids']+=v.pop('add',[]);assert not (v.get('w') and fam[i]['w']),i;fam[i].update(v)
    for p in arch['people']:
        assert p['id'] not in by,p['id'];p.update(src={'_':p.pop('src')},photo=None,places=[],events=[]);v=p.pop('v',0)
        if v: p['guess']=1
        people.append(p);by[p['id']]=p
    data['families']+=arch['families']
    for i,v in arch.get('events',{}).items(): by[i]['events']+=v
    for i,(file,x,y,r) in arch.get('face',{}).items(): by[i].update(avatar=face(file,x,y,r),photoRef='M-'+file)
    for m in arch['media']: m['w'],m['h']=Image.open(f"{imgs}/{m['file']}.jpg").size
    docs={d['id'] for d in arch['docs']}
    for f in data['families']:
        for k in [f['h'],f['w'],*f['kids']]: assert not k or k in by,(f,k)
    for x in arch['docs']+arch['media']+arch['tasks']+arch['asks']:
        for k in x['people']+x.get('guess',[]): assert k in by,(x['id'],k)
        assert not x.get('doc') or x['doc'] in docs,x
    for p in people:
        for e in p['events']: assert set(e.get('via',[]))<={x['id'] for x in arch.get('places',[])},e
        for d in [*p.get('src',{}).values(),*(e.get('src') for e in p['events'])]: assert not d or d in docs,(p['id'],d)
for k in ('docs','media','tasks','asks','places'): data[k]=arch.get(k,[])
def version(kind):
    """kind: full, claude или guest. Строки с «§» и записи priv остаются только у владельца"""
    d=json.loads(json.dumps(data));own=kind!='guest'
    cut=lambda s:'\n'.join(l.lstrip('§') for l in s.split('\n') if own or not l.startswith('§'))
    if not own:
        for k in ('docs','media','tasks'): d[k]=[x for x in d[k] if not x.get('priv')]
        d['asks']=[]
        for x in d['docs']:
            if 'drive.google.com' in x['url']: x['url']=''
        left={x['id'] for x in d['docs']}
        for p in d['people']:
            if 'src' in p: p['src']={a:b for a,b in p['src'].items() if b in left}
            for e in p['events']:
                if e.get('src') and e['src'] not in left: e['src']=''
    for p in d['people']:
        p['note']=cut(p['note'])
        for e in p['events']: e['text']=cut(e['text'])
    for x in d['docs']: x['text']=cut(x['text'])
    for m in d['media']:
        f=m.pop('file')
        if kind=='claude' and f in blob: m['blob']=blob[f]
        else: m['src']='data:image/jpeg;base64,'+base64.b64encode(open(f'{imgs}/{f}.jpg','rb').read()).decode()
    return json.dumps(d,ensure_ascii=False).replace('<','\\u003c')
geo=open(sys.argv[10],encoding='utf-8').read().replace('<','\\u003c') if len(sys.argv)>10 else ''
css=''
for fam,d,ws in (('Onest','onest',(400,500,600)),):
    for w in ws:
        for s,rng in (('cyrillic','U+0400-045F,U+0490-0491,U+2116'),('latin','U+0000-00FF,U+2013-2014,U+2018-201E,U+2026')):
            b=open(f'{fonts}/{d}/files/{d}-{s}-{w}-normal.woff2','rb').read()
            css+="@font-face{font-family:'%s';font-weight:%d;font-display:swap;src:url(data:font/woff2;base64,%s) format('woff2');unicode-range:%s}\n"%(fam,w,base64.b64encode(b).decode(),rng)
h=open(tpl,encoding='utf-8').read().replace('/*FONTS*/',css)
CSP='''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:">'''
for kind,end in (('full',''),('claude','-claude'),('guest','-guest')):
    html=h.replace('<!--CSP-->','' if kind=='claude' else CSP).replace('"DATA"',version(kind)).replace('"GEO"',geo)   # внутри Claude правила задаёт сама страница
    path=out.replace('.html',end+'.html');open(path,'w',encoding='utf-8').write(html);print(path,round(len(html)/1e6,1),'МБ')
print(len(people),'людей',len(data['families']),'семей; медиа внутри:',got,'не перенесено:',miss,'снимков в архиве:',len(data['media']))
