"""Chart 10 random week-scale v2 walk-forward trades (run agent_v2.py first; reads /tmp/v2out). Run from the repo root."""
import sys, textwrap
sys.path.insert(0, 'research/vol-agent')
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import agent_v2 as v2, agent as v1

m, daily, weekly = v2.build(v1.load_bars(v1.REPO/'data/futures/derived/ES/ES_1m_volume_backadjust.parquet'))
t = pd.read_csv('/tmp/v2out/v2_trades_slip1.csv', parse_dates=['date', 'entry_ts'])
ch = pd.read_csv('/tmp/v2out/v2_choices_slip1.csv')
wk = t[t.scale == 'week'].sample(10, random_state=11).sort_values('entry_idx')
TXT, SUB, GRID = '#191919', '#666666', '#e6e6e6'
BLUE, GREEN, RED, GRAY = '#257de0', '#008a17', '#ec4647', '#9a9a9a'
NY = 'America/New_York'
out = []
for n, (_, r) in enumerate(wk.iterrows(), 1):
    i, j = int(r.entry_idx), int(r.exit_idx)
    wkey = pd.Timestamp(m.week[i])
    W = weekly.loc[wkey]
    a = max(0, i - 1380); b = min(len(m.ts) - 1, j + 360)
    df = pd.DataFrame({'t': pd.to_datetime(m.ts[a:b+1] * 60_000_000_000, utc=True).tz_convert(NY),
                       'o': m.o[a:b+1], 'h': m.h[a:b+1], 'l': m.l[a:b+1], 'c': m.c[a:b+1]})
    bar = df.set_index('t').resample('30min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
    U, d = r.atr, int(r.dir)
    tgt = v1._round_tick(r.entry + d * r.target * U); stp = v1._round_tick(r.entry - d * r.stop * U)
    exit_px = r.entry + d * (r.pnl_pts + 0.1)
    et = pd.Timestamp(int(m.ts[i]) * 60_000_000_000, tz='UTC').tz_convert(NY)
    xt = pd.Timestamp(int(m.ts[j]) * 60_000_000_000, tz='UTC').tz_convert(NY)
    fig = plt.figure(figsize=(11, 7.6), dpi=110)
    ax = fig.add_axes([0.07, 0.40, 0.77, 0.50])
    x = np.arange(len(bar))
    up = bar.c >= bar.o
    ax.vlines(x, bar.l, bar.h, color=GRAY, lw=0.8)
    ax.bar(x, (bar.c - bar.o).abs().clip(lower=0.25), bottom=np.minimum(bar.o, bar.c), width=0.7,
           color=np.where(up, '#bdbdbd', '#6f6f6f'), linewidth=0)
    pos = lambda ts: np.searchsorted(bar.index, ts.floor('30min'))
    xi, xj = pos(et), pos(xt)
    ax.axvspan(xi - 0.5, xj + 0.5, color=BLUE, alpha=0.07, lw=0)
    lines = [(W.prev_high, 'Last week high', SUB, ':'), (W.prev_low, 'Last week low', SUB, ':'),
             (r.entry, f'Entry {r.entry:.2f}', BLUE, '-'), (tgt, f'Target {tgt:.2f}', GREEN, '--'), (stp, f'Stop {stp:.2f}', RED, '--')]
    yr = bar.h.max() - bar.l.min()
    for y, lab, col, ls in lines:
        ax.axhline(y, color=col, ls=ls, lw=1.4 if col != SUB else 1.0)
        if col == SUB and abs(y - r.entry) < 0.03 * yr:
            continue  # label would sit on the entry label; the entry label says it
        if col == BLUE:
            lab += " ≈ last wk " + ("high" if d > 0 else "low")
        ax.text(1.005, y, lab, transform=ax.get_yaxis_transform(), color=TXT, fontsize=8.5, va='center')
    ax.plot([xi], [r.entry], 'o', ms=8, color=BLUE, mec='white', mew=2, zorder=5)
    ax.plot([xj], [exit_px], 'o', ms=8, color=GREEN if r.pnl_pts > 0 else RED, mec='white', mew=2, zorder=5)
    # day separators at 18:00
    for k, ts in enumerate(bar.index):
        if ts.hour == 18 and ts.minute == 0:
            ax.axvline(k - 0.5, color=GRID, lw=0.8, zorder=0)
    ticks = [k for k, ts in enumerate(bar.index) if ts.hour in (9,) and ts.minute == 30]
    ax.set_xticks(ticks); ax.set_xticklabels([bar.index[k].strftime('%a %d %b\n09:30') for k in ticks], fontsize=8.5, color=SUB)
    ax.tick_params(axis='y', labelsize=8.5, colors=SUB)
    for s in ('top', 'right'): ax.spines[s].set_visible(False)
    for s in ('left', 'bottom'): ax.spines[s].set_color(GRID)
    ax.grid(axis='y', color=GRID, lw=0.6); ax.set_axisbelow(True)
    side = 'BUY' if d > 0 else 'SELL'
    res = f"{'WIN' if r.pnl_pts > 0 else 'LOSS'} {r.pnl_pts:+.1f} pts (${r.pnl_pts*50:+,.0f}/contract)"
    fig.text(0.07, 0.955, f"Trade {n} of 10 · {side} ES · {et:%a %d %b %Y %H:%M} NY  ·  {res}", fontsize=13, weight='bold', color=TXT)
    fig.text(0.07, 0.925, f"Setup {r.setup} · exit: {r.reason} at {xt:%a %H:%M} after {r.hold_min/60:.1f} h · 30-min bars, shaded = time in trade",
             fontsize=9, color=SUB)
    c = ch[(ch.quarter == str(r.quarter)) & (ch.group == 'week|follow')].iloc[0]
    prev_rng = W.prev_high - W.prev_low
    lvl = r.setup.split('|')[2][1:]
    filt = "no width limit" if lvl == 'none' else f"limit {lvl} × weekly ATR"
    brk = 'above last week\'s high' if d > 0 else 'below last week\'s low'
    why = [
        (f"Why: weekly ATR (average of the last 10 weeks' ranges) was {U:.0f} pts. Last week's range was {prev_rng:.0f} pts = {prev_rng/U:.2f} × weekly ATR. "
         + ("This version of the rule has no width limit, so any break of last week's high or low counts." if lvl == 'none'
            else f"That is under the {lvl} × ATR limit, so last week counted as quiet and a break of its range was a signal.")),
        f"Trigger: price traded one tick {brk} ({(W.prev_high if d>0 else W.prev_low):.2f}), so the agent {'bought' if d>0 else 'sold'} at {r.entry:.2f} (incl. 1 tick slippage).",
        f"Exits set at entry: target {r.target:g} × weekly ATR = {r.target*U:.0f} pts, stop {r.stop:g} × weekly ATR = {r.stop*U:.0f} pts, otherwise out after 72 h or at Friday 15:55, whichever is first.",
        f"Why this setup this quarter: over the previous 12 months it won {c.train_hit:.0%} of {int(c.train_n)} trades with positive expectancy after costs, the best eligible 'week follow' setup. Volatility regime that day: {r.regime}.",
        f"The same entry in the opposite direction would have made {r.mirror_pnl_pts:+.1f} pts.",
    ]
    y = 0.31
    for w in why:
        for line in textwrap.wrap(w, 150):
            fig.text(0.07, y, line, fontsize=9.5, color=TXT); y -= 0.033
        y -= 0.012
    p = f'/mnt/project-files/vol-agent/charts/trade_{n:02d}.png'
    import os; os.makedirs(os.path.dirname(p), exist_ok=True)
    fig.savefig(p, facecolor='white'); plt.close(fig)
    out.append((n, side, f'{et:%d %b %Y}', r.setup, r.reason, round(r.pnl_pts, 1)))
for o in out: print(o)
print(wk.pnl_pts.mean(), (wk.pnl_pts > 0).mean())
