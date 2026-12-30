# Overture/OSM extract -> small map layers for amdavadnirmaan.in
import json,math,hashlib,re,collections
LAT=math.radians(23.03);MX=111320*math.cos(LAT);MY=110750
def rd(t):
    with open(f'raw/{t}.geojsonseq') as f:
        for l in f:
            l=l.strip().strip('\x1e')
            if l:yield json.loads(l)
def area(g):
    ps=[g['coordinates']] if g['type']=='Polygon' else g['coordinates'];s=0
    for p in ps:
        r=p[0];s+=abs(sum((r[i][0]*r[i+1][1]-r[i+1][0]*r[i][1]) for i in range(len(r)-1)))/2*MX*MY
    return s
def names(p):
    n=p.get('names') or {};c=n.get('common') or {}
    if isinstance(c,list):c=dict(c)
    return (n.get('primary') or ''),(c.get('gu') or ''),(c.get('en') or '')
def h01(s):return int(hashlib.md5(s.encode()).hexdigest()[:8],16)/0xffffffff
stats={};out={}
def w(layer,g,p,mn,mx=None):
    f=out.get(layer) or out.setdefault(layer,open(f'geo/{layer}.geojsonl','w'))
    t={'minzoom':mn}
    if mx:t['maxzoom']=mx
    f.write(json.dumps({'type':'Feature','tippecanoe':t,'properties':{k:v for k,v in p.items() if v not in ('',None)},'geometry':g},ensure_ascii=False,separators=(',',':'))+'\n')
# ---- buildings
n=0;src=collections.Counter();real=0
for f in rd('building'):
    g=f['geometry'];p=f['properties']
    if g['type'] not in('Polygon','MultiPolygon') or p.get('is_underground'):continue
    a=area(g)
    if a<9:continue
    i=str(f.get('id') or p.get('id') or n);r=h01(i);r2=h01(i+'b');ht=p.get('height');fl=p.get('num_floors');cl=(p.get('class') or '')+(p.get('subtype') or '')
    e=0
    if ht:H=float(ht);real+=1
    elif fl:H=3.2*float(fl)+.8;real+=1
    else:
        e=1
        if a<35:H=3.4
        elif a<90:H=3.6 if r<.35 else 6.8
        elif a<220:H=[6.8,7,10][int(r*2.99)]
        elif a<500:H=[7,10,13.5,16.5][int(r*3.99)]
        elif a<1500:H=[10,13.5,16.5,22][int(r*3.99)]
        else:H=[8,9.5,12][int(r*2.99)]
        if re.search('industrial|warehouse|shed|roof|carport',cl):H=min(H,9)
    c=int(r2*7.99)
    if a>1500 and e:c=8        # large sheds / campuses: grey-white roofs
    if re.search('industrial|warehouse',cl):c=8
    w('b',g,{'h':round(H,1),'c':c},13 if a>1500 else 14 if a>420 else 15);n+=1
    for s in (p.get('sources') or [])[:1]:src[s.get('dataset')]+=1
stats['buildings']=n;stats['building_sources']=dict(src);stats['buildings_with_known_height']=real
# ---- roads / rail
K={'motorway':1,'trunk':2,'primary':3,'secondary':4,'tertiary':5,'unclassified':6,'residential':6,'living_street':6,'service':7,'pedestrian':8,'footway':9,'steps':9,'path':9,'cycleway':9,'track':9,'unknown':7}
Z={1:8,2:8,3:9,4:10,5:12,6:13,7:14,8:14,9:15};rc=collections.Counter()
for f in rd('segment'):
    p=f['properties'];g=f['geometry'];st=p.get('subtype');cl=p.get('class') or 'unknown';a,gu,en=names(p)
    if g['type']!='LineString':continue
    if st=='rail':
        fl=json.dumps(p.get('rail_flags') or []);k='m' if cl in('subway','light_rail','monorail') else 'r'
        if 'under_construction' in fl or 'abandoned' in fl or 'disused' in fl:k='x'
        w('rail',g,{'k':k,'br':1 if 'is_bridge' in fl else None,'tn':1 if 'is_tunnel' in fl else None,'n':a},9 if k!='x' else 13);rc['rail_'+cl]+=1;continue
    if st!='road':continue
    fl=json.dumps(p.get('road_flags') or []);k=K.get(cl,7);lk='is_link' in fl
    if k>4 and re.search('Ring Road|Highway|Expressway|Flyover|NH ?\\d',a) and not re.search('[Ss]ervice',a) and cl=='unknown':k=2 if not lk else 4
    sub=json.dumps(p.get('subclass') or '')
    if k==9 and ('sidewalk' in sub or 'crosswalk' in sub):continue
    w('road',g,{'k':k,'l':1 if lk else None,'br':1 if 'is_bridge' in fl else None,'tn':1 if 'is_tunnel' in fl else None,'uc':1 if 'under_construction' in fl else None,'n':a,'gu':gu,'en':en if en!=a else ''},Z[k]+(2 if lk and k<5 else 0));rc[cl]+=1
stats['roads']=dict(rc)
# ---- water, green, land use
wc=collections.Counter()
for f in rd('water'):
    p=f['properties'];g=f['geometry'];a,gu,en=names(p);c=p.get('class') or p.get('subtype') or ''
    if p.get('subtype')=='ocean' or c=='swimming_pool' and 'Polygon' not in g['type']:continue
    if 'Polygon' in g['type']:
        A=area(g);w('water',g,{'k':p.get('subtype')},8 if A>2e5 else 11 if A>2e4 else 13);wc[c]+=1
        if a and A>1.5e4:
            q=g['coordinates'][0] if g['type']=='Polygon' else max(g['coordinates'],key=lambda z:len(z[0]))[0]
            pt=[sum(x[0] for x in q)/len(q),sum(x[1] for x in q)/len(q)]
            if p.get('subtype')!='river':w('lbl',{'type':'Point','coordinates':pt},{'t':'w','n':a,'gu':gu,'en':en},12)
    elif 'Line' in g['type']:w('wline',g,{'k':c,'n':a,'gu':gu},9 if c=='river' else 11 if c=='canal' else 13);wc['line_'+c]+=1
stats['water']=dict(wc);lc=collections.Counter()
GR={'park':1,'garden':1,'dog_park':1,'playground':1,'recreation_ground':1,'grass':1,'golf_course':1,'pitch':2,'stadium':2,'track':2,'cemetery':0,'forest':3,'wood':3,'scrub':3,'grassland':1,'farmland':4,'farmyard':4,'orchard':4,'meadow':1,'plant_nursery':1,'village_green':1,'zoo':1,'nature_reserve':3}
for t in ('land_use','land'):
    for f in rd(t):
        p=f['properties'];g=f['geometry'];c=p.get('class') or '';s=p.get('subtype') or '';a,gu,en=names(p)
        if t=='land' and c=='tree' and g['type']=='Point':w('tree',g,{},15);lc['tree']+=1;continue
        if 'Polygon' not in g['type']:continue
        A=area(g);k=GR.get(c)
        if k is None and t=='land_use':
            k={'residential':10,'developed':11,'industrial':11,'education':12,'medical':13,'transportation':14,'military':15,'campground':1,'park':1,'recreation':1}.get(s)
            if c in('industrial','commercial','retail','brownfield','construction'):k={'industrial':11,'commercial':16,'retail':16}.get(c,17)
        if not k or s=='religious':continue
        w('land',g,{'k':k},9 if A>3e5 else 11 if A>4e4 else 13);lc[c]+=1
        if a and k in(1,2,12,13,14) and A>6000:
            q=g['coordinates'][0] if g['type']=='Polygon' else max(g['coordinates'],key=lambda z:len(z[0]))[0]
            pt=[sum(x[0] for x in q)/len(q),sum(x[1] for x in q)/len(q)]
            w('lbl',{'type':'Point','coordinates':pt},{'t':{1:'g',2:'s',12:'e',13:'h',14:'a'}[k],'n':a,'gu':gu,'en':en},13 if A>4e4 else 15)
stats['land']=dict(lc.most_common(40))
# ---- infrastructure: bridges, stations, piers
ic=collections.Counter();inf=[]
for f in rd('infrastructure'):
    p=f['properties'];c=p.get('class') or '';s=p.get('subtype') or '';ic[s+'/'+c]+=1;a,gu,en=names(p);g=f['geometry']
    if a and (s in('bridge','airport','transit') or c in('railway_station','subway_station','bus_station')):
        q=g['coordinates']
        while isinstance(q[0],list):q=q[0] if isinstance(q[0][0],list) else [sum(x[0] for x in q)/len(q),sum(x[1] for x in q)/len(q)]
        inf.append([s,c,a,gu,en,round(q[0],5),round(q[1],5)])
stats['infra']=dict(ic.most_common(50));json.dump(inf,open('out/infra.json','w'),ensure_ascii=False)
# ---- divisions + places (names for curation)
dv=[]
for f in rd('division'):
    p=f['properties'];a,gu,en=names(p);q=f['geometry']['coordinates'];dv.append([p.get('subtype'),p.get('class'),a,gu,en,round(q[0],5),round(q[1],5),p.get('population')])
json.dump(dv,open('out/divisions.json','w'),ensure_ascii=False)
pl=[];pc=collections.Counter()
for f in rd('place'):
    p=f['properties'];a,gu,en=names(p);c=(p.get('categories') or {}).get('primary') or '';pc[c]+=1;q=f['geometry']['coordinates']
    if re.search('temple|mosque|church|religi|gurudwara|worship|shrine|synagog',c):continue
    if (p.get('confidence') or 0)>.75 and re.search('mall|shopping_center|stadium|museum|hospital|college_univ|university|airport|train_station|metro|bus_station|park$|garden|lake|landmark|monument|zoo|bridge|river|market|theme_park|plaza|amusement|library|auditorium|convention',c):pl.append([c,a,gu,en,round(q[0],5),round(q[1],5),round(p['confidence'],2)])
json.dump(pl,open('out/places.json','w'),ensure_ascii=False);stats['place_categories']=dict(pc.most_common(60))
for f in out.values():f.close()
json.dump(stats,open('out/stats.json','w'),indent=1,ensure_ascii=False);print(json.dumps(stats,indent=1)[:6000])
