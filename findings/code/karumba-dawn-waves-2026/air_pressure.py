"""Do bigger pressure jumps and wind changes go with bigger sea waves? Air: BARRA-C2, the Australian Bureau of
Meteorology's rebuilt weather record (4 km, every 20 minutes). Sea: the two Karumba gauges.

First run dawn_waves.py --full (with --raw DIR if you gave one), then in this folder:
  python3 air_pressure.py sea [--raw DIR]   takes a fitted tide out of the gauge records, about a minute
  python3 air_pressure.py fetch             about 350 small files, 175 MB, 20-40 minutes
  python3 air_pressure.py run               the tests
YEARS=2019 (or a list with commas) limits fetch and run to some years. Needs numpy, pandas, h5py and curl.
"""
import sys,os,subprocess,time,numpy as np,pandas as pd
os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('cache',exist_ok=True); os.chdir('cache')
from concurrent.futures import ThreadPoolExecutor
BB='https://thredds.nci.org.au/thredds/ncss/grid/ob53/output/reanalysis/AUST-04/BOM/ERA5/historical/hres/BARRA-C2/v1/20min/{v}/latest/{v}_AUST-04_ERA5_historical_hres_BOM_BARRA-C2_v1_20min_{y}{m:02d}-{y}{m:02d}.nc?var={v}&north=-16.3&south=-18.1&west=138.8&east=142.4&horizStride=5&time_start={y}-{m:02d}-01T00:00:00Z&time_end={y}-{m:02d}-31T23:59:00Z&accept=netcdf4'
YEARS=[int(y) for y in os.environ.get('YEARS',','.join(map(str,[1996]+list(range(1998,2026))))).split(',')]; MON=[int(m) for m in os.environ.get('MON','7,8,9,10').split(',')]
os.makedirs('nc',exist_ok=True)
def get(a):
    v,y,m=a; f=f'nc/{v}_{y}{m:02d}.nc'
    for k in range(4):
        if os.path.exists(f) and os.path.getsize(f)>100000: return 'ok'
        u=BB.format(v=v,y=y,m=m)
        if m==7: u=u.replace('-07-01T00:00:00Z','-07-31T00:00:00Z')
        elif m==9: u=u.replace('-09-31T','-09-30T')
        r=subprocess.run(['curl','-sS','--max-time','300','-w','%{http_code}','-o',f+'.t',u],capture_output=True,text=True)
        if r.stdout=='200' and os.path.getsize(f+'.t')>5000: os.rename(f+'.t',f); return 'ok'
        time.sleep(5*(k+1))
    return f'{v}{y}{m}:{r.stdout}{r.stderr[:60]}'
def rd(v,y):
    import h5py; X=[];T=[]
    for m in MON:
        f=f'nc/{v}_{y}{m:02d}.nc'
        if not os.path.exists(f): continue
        h=h5py.File(f,'r'); u=h['time'].attrs['units']; u=u.decode() if isinstance(u,bytes) else u; un,_,base=u.split(' ',2)
        mul={'days':1440,'hours':60,'minutes':1,'seconds':1/60}[un.lower() if un.lower().endswith('s') else un.lower()+'s']
        t=np.datetime64(base[:10]+'T00:00')+np.round(h['time'][:].astype(float)*mul).astype('int64').astype('timedelta64[m]')+np.timedelta64(600,'m')
        assert base[11:16] in ('00:00','0:0:0','0:00:',''),base
        X.append(h[v][:].astype(float));T.append(t);la,lo=h['lat'][:],h['lon'][:]
    X=np.concatenate(X);T=np.concatenate(T); i=pd.DatetimeIndex(T).round('20min'); g=pd.date_range(i[0],i[-1],freq='20min'); o=np.full((len(g),)+X.shape[1:],np.nan); o[g.get_indexer(i)]=X; return g,la,lo,o
def step(y,dt=20,half=9,deg=5,w=25):
    j=np.arange(-half,half+1); g=.5*np.tanh(j*dt/w*2); P=np.polynomial.legendre.legvander(j/half,deg); Q,_=np.linalg.qr(P); gr=g-Q@(Q.T@g); k=gr/(gr@gr)
    o=np.full(y.shape,np.nan)
    for q in range(2*half+1): 
        s=k[q]*y[q:len(y)-2*half+q]; acc=s if q==0 else acc+s
    o[half:len(y)-half]=acc; return o
if sys.argv[1]=='fetch':
    L=[(v,y,m) for y in YEARS for m in MON for v in ('psl','uas','vas')]
    with ThreadPoolExecutor(3) as ex: R=list(ex.map(get,L))
    print(len(L),'wanted; not ok:',[r for r in R if r!='ok']); sys.exit()
if sys.argv[1]=='sea':
    sys.path.insert(0,'..'); import dawn_waves as dw; from tide import predict
    raw=sys.argv[sys.argv.index('--raw')+1] if '--raw' in sys.argv else '.'; D={}
    for k,g in (('karumba','karumba'),('bar','karumba-bar')):
        s=dw.read(os.path.join(raw,g)); a=dw.fit(s-predict(s)).A; a=a[a.index.month.isin([8,9,10])&a.notna()]
        D[k+'_t']=a.index.values.astype('datetime64[m]').astype('int64').astype('int32'); D[k+'_a']=a.values.astype('float32'); print(k,len(a),'readings')
    np.savez_compressed('sea.npz',**D); sys.exit()
rng=np.random.default_rng(0); S=np.load('sea.npz'); PT={'karumba':(-17.49,140.83),'bar':(-17.42,140.72),'mornington':(-16.67,139.17),'burketown':(-17.74,139.55)}
sea={k:pd.Series(S[k+'_a'],pd.DatetimeIndex(S[k+'_t'].astype('int64').astype('datetime64[m]'))) for k in ('karumba','bar')}
JJ={k:[] for k in PT};WW={k:[] for k in PT};BM=[]
for y in YEARS:
    try: g,la,lo,p=rd('psl',y); _,_,_,u=rd('uas',y); _,_,_,v=rd('vas',y)
    except Exception as e: print('skip',y,repr(e)[:80]); continue
    J=step(p/100); W=np.hypot(step(u),step(v))
    for k,(a,b) in PT.items(): r,c=abs(la-a).argmin(),abs(lo-b).argmin(); JJ[k].append(pd.Series(J[:,r,c],g)); WW[k].append(pd.Series(W[:,r,c],g))
    # beam
    LO,LA=np.meshgrid(lo,la); X=(LO-140.83)*111.32*np.cos(np.radians(17.49)); Y=(LA+17.49)*110.6; ok=(np.hypot(X,Y)<120); x=X[ok];yy=Y[ok]; F=J[:,ok]; r,c=abs(la+17.49).argmin(),abs(lo-140.83).argmin(); K=J[:,r,c]; n=np.arange(len(x))
    for d in pd.date_range(f'{y}-08-01',f'{y}-10-31'):
        i=g.get_indexer([d])[0]
        if i<0 or i+31>len(g): continue
        w=K[i:i+31]
        if not np.isfinite(w).all(): continue
        i0=i+w.argmax(); best=(0,0,0)
        tt=np.arange(-4,5)
        for az in range(0,360,10):
            for sp in (4,5,6,7,8,9,10,11,12,13,14,16,18,20,22,25,30):
                lag=(x*np.sin(np.radians(az))+yy*np.cos(np.radians(az)))/sp*1000/1200 # steps
                q=i0+tt[:,None]+lag[None]; f=np.floor(q).astype(int); z=q-f
                if f.min()<0 or f.max()+1>=len(F): continue
                Z=F[f,n]*(1-z)+F[f+1,n]*z; se=(Z.sum(1)**2).sum()/(len(x)*(Z**2).sum())
                if se>best[0]: best=(se,az,sp)
        BM.append((d,w.max(),(i0-i)/3)+best)
for q in (JJ,WW):
    for k in q: q[k]=pd.concat(q[k])
BM=pd.DataFrame(BM,columns=['d','J','h','sem','to','spd']).set_index('d'); print('years',sorted(set(BM.index.year)))
def day(s,a,b,shift=0):
    h=s.index.hour; s=s[(h>=a)&(h<b)&s.notna()]; g=s.groupby(s.index.normalize()); st=pd.Series(s.index).diff().mode()[0]; ok=g.count()>=.8*(b-a)*pd.Timedelta('1h')/st; m=g.max()[ok]; t=g.idxmax()[ok]; t=pd.Series((pd.DatetimeIndex(t)-t.index).total_seconds()/3600,t.index)
    if shift: m.index=m.index+pd.Timedelta(days=shift); t.index=m.index
    return m,t
cell=lambda i:(i.year*1000+i.month*10+(i.day>15)).values
def rk(x,c): 
    s=pd.Series(np.asarray(x)); r=s.groupby(c).rank(pct=True); return (r-r.groupby(c).transform('mean')).values
def shuf(c):
    p=np.arange(len(c)); 
    for q in np.unique(c): z=np.where(c==q)[0]; p[z]=rng.permutation(z)
    return p
def cor(a,b): return (a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum())
def ptest(a,b,c,n=5000): o=cor(a,b); return o,(sum(cor(a,b[shuf(c)])>=o for _ in range(n))+1)/(n+1)
print('\nTEST 1: size of the morning wave against size of the pressure step (J) and wind step (W)')
def b1(s,k,wa=(2,10),wj=(0,10),shift=0,full=True):
    a,ta=day(sea[s],*wa); j,tj=day(JJ[k],*wj,shift=shift); w,tw=day(WW[k],*wj,shift=shift); i=a.index.intersection(j.index).intersection(w.index); i=i[i.month.isin([8,9,10])]; c=cell(i)
    if len(i)<30: print(s,k,'only',len(i),'mornings, skipped'); return
    ra,rj,rw=rk(a[i],c),rk(j[i],c),rk(w[i],c); o,p=ptest(ra,rj,c); o2,p2=ptest(ra,rw,c); f=lambda y,x:y-cor(x,y)*np.sqrt((y*y).sum()/(x*x).sum())*x
    q=ptest(f(ra,rw),f(rj,rw),c,2000); q2=ptest(f(ra,rj),f(rw,rj),c,2000)
    print(f'{s} sea {wa} v air at {k} {wj} shift {shift}d: {len(i)} mornings {i.year.min()}-{i.year.max()} | J r={o:.3f} p={p:.4f} | W r={o2:.3f} p={p2:.4f} | J given W {q[0]:.3f} p={q[1]:.4f} | W given J {q2[0]:.3f} p={q2[1]:.4f}',flush=True)
    if not full: return
    t=pd.DataFrame({'a':a[i],'j':j[i],'w':w[i],'d':ta[i]-tj[i],'ta':ta[i],'tj':tj[i],'dw':ta[i]-tw[i],'tw':tw[i],'c':c}); 
    print('   mean A by J third',t.groupby(pd.qcut(t.j,3,labels=False)).a.mean().round(2).tolist(),' share A>=5 by J fifth',(100*(t.a>=5).groupby(pd.qcut(t.j,5,labels=False)).mean()).round(1).tolist(),'by W fifth',(100*(t.a>=5).groupby(pd.qcut(t.w,5,labels=False)).mean()).round(1).tolist())
    for nm,col,tc in (('J','j','tj'),('W','w','tw')):
        z=t[(t.a>=5)&(t[col]>=t[col].quantile(2/3))]; dd=(z.ta-z[tc]).values; iq=lambda v:np.subtract(*np.percentile(v,[75,25])); mo=z.index.month.values; sh=[]
        for _ in range(3000): sh.append(iq(z.ta.values-z[tc].values[shuf(mo)]))
        print(f'   delay {nm}: {len(z)} mornings; wave minus {nm}-step median {np.median(dd):.1f} h, IQR {iq(dd):.2f}, shuffled {np.median(sh):.2f}, p={(np.sum(np.array(sh)<=iq(dd))+1)/3001:.4f}')
b1('karumba','karumba'); b1('bar','bar'); 
print('controls'); b1('karumba','karumba',(14,22),(12,22),full=False); b1('bar','bar',(14,22),(12,22),full=False)
for s in (-14,-7,7,14): b1('karumba','karumba',shift=s,full=False); b1('bar','bar',shift=s,full=False)
print('\nTEST 2: mornings when one pressure step crosses the area in a steady direction'); BM['mov']=(BM.J>=.4)&(BM['sem']>=.5)&BM.spd.between(6,20); w,_=day(WW['karumba'],0,10); BM['wind']=(w.reindex(BM.index)>=2)&~BM.mov
print('mornings',len(BM),'J>=0.4',int((BM.J>=.4).sum()),'moving jump',int(BM.mov.sum()),'wind change only',int(BM.wind.sum())); m=BM[BM.mov]; print('moving-jump direction (towards) per 30 deg from 0:',np.bincount((m.to//30).astype(int),minlength=12).tolist(),'speed median',m.spd.median(),'hour',np.bincount(m.h.astype(int),minlength=11).tolist(),'by month',m.groupby(m.index.month).size().to_dict())
for s in ('karumba','bar'):
    a,ta=day(sea[s],2,10); i=a.index.intersection(BM.index)
    if len(i)<30: continue
    b=BM.loc[i]; a=a[i]; c=cell(i); wav=(a>=5).values; calm=(a<3).values
    for nm,q in (('moving jump',b.mov.values),('moving jump towards 200-290',(b.mov&b.to.between(200,290)).values),('wind change only',b.wind.values),('any J>=0.4',(b.J>=.4).values)):
        o=q[wav].mean()-q[calm].mean(); n=0
        for _ in range(5000):
            r=q[shuf(c)]; n+=r[wav].mean()-r[calm].mean()>=o
        print(f'{s} {nm}: wave mornings {100*q[wav].mean():.0f}% of {wav.sum()}, calm {100*q[calm].mean():.0f}% of {calm.sum()}, p={(n+1)/5001:.4f}; mornings with it that have a wave {100*wav[q].mean():.0f}% (without it {100*wav[~q].mean():.0f}%)')
    e=b[(a>=5).values&b.mov.values]; print('   directions on wave+moving mornings per 30 deg',np.bincount((e.to//30).astype(int),minlength=12).tolist(),'speed',e.spd.median())
BM.round(2).to_csv('beam.csv'); print('done')
