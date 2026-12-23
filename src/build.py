"""Сборка сайта: python3 -I build.py древо.ged настройки.json шаблон.html папка_шрифтов папка_фото итог.html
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
data=dict(title=cfg['title'],me=cfg['me'],ok=cfg.get('confirmed',[]),people=people,families=[dict(id='F%d'%i,**f) for i,f in enumerate(fams.values(),1)])
css=''
for fam,d,ws in (('Alegreya','alegreya',(500,700)),('Golos Text','golos-text',(400,500))):
    for w in ws:
        for s,rng in (('cyrillic','U+0400-045F,U+0490-0491,U+2116'),('latin','U+0000-00FF,U+2013-2014,U+2018-201E,U+2026')):
            b=open(f'{fonts}/{d}/files/{d}-{s}-{w}-normal.woff2','rb').read()
            css+="@font-face{font-family:'%s';font-weight:%d;font-display:swap;src:url(data:font/woff2;base64,%s) format('woff2');unicode-range:%s}\n"%(fam,w,base64.b64encode(b).decode(),rng)
h=open(tpl,encoding='utf-8').read().replace('/*FONTS*/',css).replace('"DATA"',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
CSP='''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:">'''
open(out,'w',encoding='utf-8').write(h.replace('<!--CSP-->',CSP))   # автономный файл
open(out.replace('.html','-claude.html'),'w',encoding='utf-8').write(h.replace('<!--CSP-->',''))   # для показа внутри Claude
print(len(people),'людей',len(data['families']),'семей; медиа внутри:',got,'не перенесено:',miss,'размер',len(h))
