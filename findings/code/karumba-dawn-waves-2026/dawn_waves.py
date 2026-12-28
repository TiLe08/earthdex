"""Dawn waves at Karumba, Gulf of Carpentaria: every tide-gauge number in the finding.

python3 dawn_waves.py                       numbers from the small saved tables, a few seconds
python3 dawn_waves.py --full [--raw DIR]    rebuild the tables from the tide records (about 50 MB, CC BY 4.0,
                                            State of Queensland). With --raw, reads files already in
                                            DIR/karumba and DIR/karumba-bar and downloads nothing.

A wave is a bump about 50 minutes wide standing on a smooth tide curve. In a window of 3 hours either side of each
reading we fit a 5th-degree curve (the tide) plus one bump. It counts if it is the highest within 90 minutes and
explains at least half of what the curve alone leaves over. All times are Queensland time (UTC+10).
"""
import glob, json, os, re, ssl, sys, time, urllib.request
import numpy as np, pandas as pd
try:
    import certifi; SSL = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL = None

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda f: os.path.join(HERE, f)
GAUGES = {'karumba': 'Karumba, in the river', 'karumba-bar': 'Karumba Bar, in the sea'}
API = 'https://www.data.qld.gov.au/api/3/action/package_show?id=%s-tide-gauge-archived-interval-recordings'


def fetch(gauge, folder):
    os.makedirs(folder, exist_ok=True)
    ask = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'tide-reader/1.0'}), timeout=180, context=SSL).read()
    for r in json.loads(ask(API % gauge))['result']['resources']:
        name, url = r['name'], r['url'].replace('http://', 'https://')
        if not re.match(r'(19|20)\d\d\D', name) or re.match(r'\d{4}-\d{4}', name) or not url.endswith('.csv'):
            continue
        f = os.path.join(folder, name[:4] + '.csv')
        if os.path.exists(f):
            continue
        try:
            b = ask(url)
        except Exception as e:
            print('could not download', gauge, name[:4], e); continue
        if b[:200].lstrip().lower().startswith((b'<!doc', b'<html')):
            print('the site refused', gauge, name[:4]); continue
        open(f, 'wb').write(b); time.sleep(.5)


def read(folder):
    parts = []
    for f in sorted(glob.glob(folder + '/*.csv')):
        t = open(f, 'rb').read().decode('latin1')
        a = re.findall(r'^(\d\d)(\d\d)(\d{4})(\d\d)(\d\d)\s+(-?\d+\.?\d*)\s*$', t, re.M)
        if len(a) < 500:
            a = re.findall(r'^\s*(\d{1,2})/(\d\d?)/(\d{4})\s*,?\s*(\d\d?):(\d\d)[^,\n]*,\s*-?\d+\s*,\s*(-?\d+\.?\d*)', t, re.M)
        if len(a) < 500:
            print('no readings in', os.path.basename(f)); continue
        x = np.array(a, float)
        i = pd.to_datetime(dict(year=x[:, 2], month=x[:, 1], day=x[:, 0], hour=x[:, 3], minute=x[:, 4]))
        parts.append(pd.Series(x[:, 5], index=pd.DatetimeIndex(i)))
    s = pd.concat(parts); s = s[~s.index.duplicated()].sort_index(); s = s[(s > -3) & (s < 9)]
    return s[s.index.minute % 10 == 0].asfreq('10min')


def fit(s, fwhm=50, half=18, deg=5):
    """Height of the bump (cm) at every reading, and the share of the leftover it explains."""
    y = s.values * 100.; n = len(y); w = 2 * half + 1
    g = np.exp(-4 * np.log(2) * (np.arange(-half, half + 1) * 10 / fwhm) ** 2)
    V = np.polynomial.legendre.legvander(np.arange(-half, half + 1) / half, deg)
    A = np.full(n, np.nan); R = np.full(n, np.nan)
    W = np.lib.stride_tricks.sliding_window_view(y, w); ok = np.isfinite(W); c = ok.sum(1)
    Q, _ = np.linalg.qr(V); gr = g - Q @ (Q.T @ g); gg = gr @ gr; full = np.where(c == w)[0]
    for k in range(0, len(full), 50000):
        i = full[k:k + 50000]; r = W[i] - (W[i] @ Q) @ Q.T; a = r @ gr / gg
        A[i + half] = a; R[i + half] = a * a * gg / np.maximum((r ** 2).sum(1), 1e-9)
    for i in np.where((c >= w - 2) & (c < w))[0]:            # one or two readings missing
        m = ok[i]; q, _ = np.linalg.qr(V[m]); h = g[m] - q @ (q.T @ g[m]); r = W[i][m] - q @ (q.T @ W[i][m])
        if h @ h < .5 * gg: continue
        a = r @ h / (h @ h); A[i + half] = a; R[i + half] = a * a * (h @ h) / max(r @ r, 1e-9)
    return pd.DataFrame({'A': A, 'R': R}, index=s.index)


def waves(d, low=2, r2=.5, sep=9):
    b = np.where(np.isfinite(d.A), d.A, -1e9)
    k = (b >= low) & (b == pd.Series(b).rolling(2 * sep + 1, center=True, min_periods=1).max().values) & (d.R.values >= r2)
    return d.A[k]


def rebuild(raw):
    win, hours, bumps = [], [], {}
    for g in GAUGES:
        if not raw: fetch(g, P('cache/' + g))
        s = read(os.path.join(raw or P('cache'), g)); d = fit(s); e = waves(d); bumps[g] = (s, d)
        good = d.A.notna(); day = d.index.normalize(); out = {}
        for nm, a, b in (('dawn', 3, 7), ('evening', 15, 19)):
            q = good & (d.index.hour >= a) & (d.index.hour < b); n = q.groupby(day).sum()
            v = e[(e.index.hour >= a) & (e.index.hour < b)]
            out[nm] = v.groupby(v.index.normalize()).max().reindex(n.index).fillna(0).where(n >= .8 * (b - a) * 6)
        t = pd.DataFrame(out).dropna(how='all').round(3); t.insert(0, 'gauge', g); t.index.name = 'date'; win.append(t)
        days = good.groupby([d.index.month, d.index.hour]).sum() / 6
        cnt = lambda L: e[e >= L].groupby([e[e >= L].index.month, e[e >= L].index.hour]).size()
        h = pd.DataFrame({'days': days, 'waves_5cm': cnt(5)}).fillna(0).round(2); h.index.names = ['month', 'hour']
        h.insert(0, 'gauge', g); hours.append(h)
    pd.concat(win).to_csv(P('windows.csv')); pd.concat(hours).to_csv(P('hours.csv'))
    return bumps


def share(x, cm, n=1000):
    """Percent of days with a wave of at least cm, with a 95% range from resampling whole weeks."""
    x = x.dropna(); hit = x >= cm; wk = (x.index - pd.Timestamp('1990-01-01')).days // 7
    a = hit.groupby(wk).agg(['sum', 'count']).values; i = np.random.default_rng(0).integers(0, len(a), (n, len(a)))
    lo, hi = np.percentile(a[i, 0].sum(1) / a[i, 1].sum(1) * 100, [2.5, 97.5])
    return f'{100 * hit.mean():5.1f}% ({lo:.1f} to {hi:.1f})'


def numbers():
    W = pd.read_csv(P('windows.csv'), parse_dates=['date'], index_col='date')
    for g, name in GAUGES.items():
        w = W[W.gauge == g]; dry = w[w.index.month.isin([8, 9, 10])]; feb = w[w.index.month.isin([2, 3, 4])]
        rest = w[~w.index.month.isin([8, 9, 10])]
        print(f'\n{name}: {dry.dawn.notna().sum()} August-October mornings, {dry.index.year.min()}-{dry.index.year.max()}')
        print('  at least   Aug-Oct, 3-7 am        Aug-Oct, 3-7 pm        Feb-Apr, 3-7 pm        other months, 3-7 am')
        for cm in (3, 5, 8, 10):
            print(f'  {cm:3d} cm   ', '   '.join(share(x, cm).ljust(20) for x in (dry.dawn, dry.evening, feb.evening, rest.dawn)))
        y = dry.dropna().groupby(dry.dropna().index.year); a, b = y.dawn.apply(lambda x: (x >= 5).mean()), y.evening.apply(lambda x: (x >= 5).mean())
        k = y.size() >= 30
        print(f'  years with at least 30 days: dawn beat the evening in {(a > b)[k].sum()} of {k.sum()}')
    H = pd.read_csv(P('hours.csv'))
    print('\nGraph: waves of 5 cm or more per 100 days, by hour from midnight')
    for g, mo, lab in (('karumba', (8, 9, 10), 'river, Aug-Oct'), ('karumba-bar', (8, 9, 10), 'sea, Aug-Oct'), ('karumba', (2, 3, 4), 'river, Feb-Apr')):
        q = H[(H.gauge == g) & H.month.isin(mo)].groupby('hour')[['days', 'waves_5cm']].sum()
        print(' ', lab, (100 * q.waves_5cm / q.days).round(1).tolist())
    c = pd.read_csv(P('roll_clouds.csv')); c['v'] = np.where(c.score == 'X', np.nan, (c.score == '2').astype(float))
    p = c.pivot(index='pair', columns='morning', values='v').dropna(); d = (p.wave - p.calm).values
    sh = (d * np.random.default_rng(0).choice([-1, 1], (20000, len(d)))).mean(1)
    print(f'\nRoll cloud in the 7 am satellite picture, {len(p)} pairs: wave mornings {100 * p.wave.mean():.0f}%, calm mornings {100 * p.calm.mean():.0f}%, one-sided p={(np.sum(sh >= d.mean() - 1e-12) + 1) / 20001:.4f}')


def two_gauges(b):
    """Same mornings at both gauges (2-10 am, August to October)."""
    def day(a):
        a = a[a.index.month.isin([8, 9, 10]) & (a.index.hour >= 2) & (a.index.hour < 10)].dropna(); g = a.groupby(a.index.normalize())
        ok = g.count() >= 41; return g.max()[ok], g.idxmax()[ok]
    (x, tx), (y, ty) = day(b['karumba-bar'][1].A), day(b['karumba'][1].A); i = x.index.intersection(y.index)
    c = i.year * 100 + i.month; r = lambda v: (pd.Series(v[i].values).groupby(c).rank(pct=True) - .5)
    late = (pd.DatetimeIndex(ty[i]) - pd.DatetimeIndex(tx[i])).total_seconds() / 60; big = x[i].values >= 5
    print(f'\nBoth gauges, {len(i)} shared mornings: size rank correlation {np.corrcoef(r(x), r(y))[0, 1]:.2f}. On the {big.sum()} with 5 cm or more in the sea,'
          f' the river has it {np.median(late[big]):.0f} minutes later, {y[i][big].mean():.1f} cm against {x[i][big].mean():.1f}')


if __name__ == '__main__':
    raw = sys.argv[sys.argv.index('--raw') + 1] if '--raw' in sys.argv else None
    b = rebuild(raw) if '--full' in sys.argv else None
    numbers()
    if b: two_gauges(b)
