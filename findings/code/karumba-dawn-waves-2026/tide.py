"""Fits the ordinary tide to one year of readings at a time. Used by air_pressure.py."""
import numpy as np, pandas as pd
T,s_,h,p,pp=15.0,0.54901653,0.04106864,0.00464183,0.00000196 # deg/h; tau=T-s+h
tau=T-s_+h
D="""Z0 0 0 0 0|SA 0 0 1 0|SSA 0 0 2 0|MM 0 1 0 -1|MSF 0 2 -2 0|MF 0 2 0 0|MTM 0 3 0 -1|2Q1 1 -3 0 2|SIG1 1 -3 2 0|Q1 1 -2 0 1|RHO1 1 -2 2 -1|O1 1 -1 0 0|TAU1 1 -1 2 0|NO1 1 0 0 1|CHI1 1 0 2 -1|PI1 1 1 -3 0|P1 1 1 -2 0|S1 1 1 -1 0|K1 1 1 0 0|PSI1 1 1 1 0|PHI1 1 1 2 0|THE1 1 2 -2 1|J1 1 2 0 -1|SO1 1 3 -2 0|OO1 1 3 0 0|UPS1 1 4 0 -1|EPS2 2 -3 2 1|2N2 2 -2 0 2|MU2 2 -2 2 0|N2 2 -1 0 1|NU2 2 -1 2 -1|H1 2 0 -1 0|M2 2 0 0 0|H2 2 0 1 0|LDA2 2 1 -2 1|L2 2 1 0 -1|T2 2 2 -3 0|S2 2 2 -2 0|R2 2 2 -1 0|K2 2 2 0 0|MSN2 2 3 -2 -1|ETA2 2 3 0 -1|MO3 3 -1 0 0|M3 3 0 0 0|SO3 3 1 -2 0|MK3 3 1 0 0|SP3 3 3 -4 0|S3 3 3 -3 0|SK3 3 3 -2 0|K3 3 3 0 0|MN4 4 -1 0 1|M4 4 0 0 0|SN4 4 1 -2 1|MS4 4 2 -2 0|MK4 4 2 0 0|S4 4 4 -4 0|SK4 4 4 -2 0|2MO5 5 -1 0 0|2MK5 5 1 0 0|MSK5 5 3 -2 0|2SK5 5 5 -4 0|2MN6 6 -1 0 1|M6 6 0 0 0|2MS6 6 2 -2 0|2MK6 6 2 0 0|2SM6 6 4 -4 0|S6 6 6 -6 0|3MK7 7 1 0 0|2MSK7 7 3 -2 0|M8 8 0 0 0|3MS8 8 2 -2 0|2MS8 8 4 -4 0|S8 8 8 -8 0"""
C=[(x.split()[0],np.dot(list(map(int,x.split()[1:])),[tau,s_,h,p])) for x in D.split('|')]
def predict(s,minn=8000):
    t=((s.index-pd.Timestamp('2000-01-01'))/pd.Timedelta('1h')).values; out=np.full(len(s),np.nan); y=s.values
    for yr in np.unique(s.index.year):
        i=np.where(s.index.year==yr)[0]; g=i[np.isfinite(y[i])]
        if len(g)<minn: continue
        cs=C if len(g)>25000 else [c for c in C if c[0] not in('SA','SSA','PI1','PSI1','T2','R2','H1','H2','S1','PHI1','TAU1','THE1','CHI1','RHO1','SIG1')]
        w=np.radians([c[1] for c in cs]); tt=t-t[g].mean()
        X=lambda k:np.hstack([np.cos(tt[k][:,None]*w[None]),np.sin(tt[k][:,None]*w[1:][None])])
        b=np.linalg.lstsq(X(g[::3]),y[g[::3]],rcond=None)[0]; out[i]=X(i)@b
    return pd.Series(out,index=s.index)

