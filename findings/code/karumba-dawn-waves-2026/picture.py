"""Makes the example picture. python3 picture.py [--raw DIR], after dawn_waves.py --full. Needs matplotlib and pillow."""
import os, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as md
from PIL import Image
import dawn_waves as dw
raw = sys.argv[sys.argv.index('--raw') + 1] if '--raw' in sys.argv else dw.P('cache')
day = pd.Timestamp('2019-09-28'); a, b = day + pd.Timedelta(hours=0), day + pd.Timedelta(hours=11)
plt.rcParams.update({'font.size': 13, 'axes.spines.top': False, 'axes.spines.right': False, 'font.family': 'DejaVu Sans'})
fig, ax = plt.subplots(3, 1, figsize=(8, 8), sharex=True, gridspec_kw={'hspace': .42, 'height_ratios': [1.25, 1, 1]})
for g, name, ink in (('karumba-bar', 'at sea', '#1f6f9f'), ('karumba', 'in the river', '#b5531c')):
    s = dw.read(os.path.join(raw, g))[day - pd.Timedelta(days=1):day + pd.Timedelta(days=2)] * 100
    x = s[a:b]; ax[0].plot(x.index, x / 100, color=ink, lw=2); ax[0].text(b, x.iloc[-1] / 100, ' ' + name, color=ink, va='center')
    e = dw.waves(dw.fit(s / 100)); top = e[(e.index >= a + pd.Timedelta(hours=3)) & (e.index < a + pd.Timedelta(hours=7))].idxmax()
    w = s[top - pd.Timedelta(hours=3):top + pd.Timedelta(hours=3)]; j = np.arange(-18, 19); V = np.polynomial.legendre.legvander(j / 18, 5)
    G = np.exp(-4 * np.log(2) * (j * 10 / 50) ** 2); c = np.linalg.lstsq(np.c_[V, G], w.values, rcond=None)[0]; d = w - V @ c[:-1]
    k = ax[1 if g == 'karumba-bar' else 2]; k.axhline(0, color='#999999', lw=1); k.plot(d.index, d, color=ink, lw=2); k.set_ylim(-5, 11); k.set_ylabel('cm')
    k.set_title(f'{"At sea" if g == "karumba-bar" else "In the river"}, with the tide curve taken out', loc='left', fontsize=13)
    print(g, 'fitted wave', round(e[top], 1), 'cm, top at', top)
ax[0].set_ylabel('metres'); ax[0].set_title('Water level at both gauges, 28 September 2019', loc='left', fontsize=13); ax[0].set_xlim(a, b)
ax[2].xaxis.set_major_locator(md.HourLocator(byhour=range(0, 24, 2))); ax[2].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: (lambda h: 'midnight' if h == 0 else f'{h} am')(md.num2date(v).hour)))
fig.subplots_adjust(left=.11, right=.84, top=.95, bottom=.06); fig.savefig(dw.P('cache/example.png'), dpi=128, facecolor='white')
out = os.path.join(dw.HERE, '../../assets/karumba-dawn-waves-2026/one-morning.webp')
Image.open(dw.P('cache/example.png')).convert('RGB').save(out, quality=88, exif=b''); print(os.path.getsize(out) // 1000, 'KB')
