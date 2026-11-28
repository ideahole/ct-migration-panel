"""Regenerate the paper's figures from the released data as vector PDFs.

    results/figures/fig_panel.pdf      Figure 1: CT share of new articles (a),
                                       Catalan source split (b), English share
                                       of inflow in the other editions (c)
    results/figures/fig_benchmark.pdf  Figure 2: observed 2015 and 2025 local
                                       shares of CT articles against the
                                       feasible benchmark predictions, by
                                       edition and article-age snapshot

Figure 2 reads results/rq3_suffix.json (run analysis_rq3_benchmark.py first).
Text is set at 8-9 pt at the printed size so it matches the body font.
"""
import collections, csv, json, os, sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

FIGS = os.path.join(lib.RESULTS, 'figures')
plt.rcParams.update({'font.size': 8.5, 'axes.titlesize': 9, 'axes.labelsize': 8.5,
                     'xtick.labelsize': 8, 'ytick.labelsize': 8, 'legend.fontsize': 8,
                     'font.family': 'DejaVu Sans', 'pdf.fonttype': 42,
                     'axes.spines.top': False, 'axes.spines.right': False})
EDS = ['ca', 'he', 'tr', 'id', 'vi']
NAME = {'ca': 'Catalan', 'he': 'Hebrew', 'tr': 'Turkish', 'id': 'Indonesian', 'vi': 'Vietnamese'}
COL = {'ca': '#1f77b4', 'he': '#2ca02c', 'tr': '#d62728', 'id': '#ff7f0e', 'vi': '#9467bd'}
MRK = {'ca': 'o', 'he': 's', 'tr': '^', 'id': 'D', 'vi': 'v'}
PCT = FuncFormatter(lambda v, _: '%d%%' % round(100 * v))


def annual_share():
    ann = collections.defaultdict(lambda: [0, 0])
    for r in csv.DictReader(open(lib.PANEL, encoding='utf-8')):
        k = (r['wiki'], int(r['year_month'][:4]))
        ann[k][0] += int(r['new_articles'])
        ann[k][1] += int(r['translated_articles'])
    return {k: v[1] / v[0] for k, v in ann.items() if v[0]}


def source_share():
    comp = collections.defaultdict(collections.Counter)
    for r in csv.DictReader(open(lib.SOURCES, encoding='utf-8')):
        if r['source_lang'] != '_UNKNOWN_':
            comp[(r['wiki'], int(r['year_month'][:4]))][r['source_lang']] += int(r['translated_articles'])
    return {k: {lg: n / sum(c.values()) for lg, n in c.items()} for k, c in comp.items()}


def fig_panel():
    share, comp = annual_share(), source_share()
    fig, axs = plt.subplots(1, 3, figsize=(7.0, 2.45), gridspec_kw={'wspace': 0.32})
    a, b, c = axs
    for w in EDS:
        ys = sorted(y for (ww, y) in share if ww == w and 2015 <= y <= 2025)
        a.plot(ys, [share[(w, y)] for y in ys], color=COL[w], marker=MRK[w], ms=3.6,
               lw=1.4, label=NAME[w])
    a.set_title('(a) CT share of new articles', loc='left')
    a.yaxis.set_major_formatter(PCT)
    a.set_ylim(0, 0.56)
    ys = sorted(y for (w, y) in comp if w == 'ca' and 2015 <= y <= 2025)
    b.plot(ys, [comp[('ca', y)].get('en', 0) for y in ys], color='#17becf', marker='P',
           ms=4.2, lw=1.4, label='English')
    b.plot(ys, [comp[('ca', y)].get('es', 0) for y in ys], color='#8c564b', marker='X',
           ms=4.2, lw=1.4, label='Spanish')
    b.axvline(2020.6, color='0.45', ls='--', lw=0.9)
    b.text(2020.75, 0.03, 'default MT\nengine change', fontsize=7.2, color='0.3', va='bottom')
    b.set_title('(b) Catalan: share of CT inflow', loc='left')
    b.yaxis.set_major_formatter(PCT)
    b.set_ylim(0, 0.8)
    b.legend(frameon=True, framealpha=0.85, edgecolor='none', loc='upper right',
             handlelength=1.4, borderpad=0.3, labelspacing=0.25)
    for w in ('he', 'tr', 'id', 'vi'):
        ys = sorted(y for (ww, y) in comp if ww == w and 2015 <= y <= 2025)
        c.plot(ys, [comp[(w, y)].get('en', 0) for y in ys], color=COL[w], marker=MRK[w],
               ms=3.6, lw=1.4, label=NAME[w])
    c.set_title('(c) English share of CT inflow', loc='left')
    c.yaxis.set_major_formatter(PCT)
    c.set_ylim(0.74, 1.01)
    for ax in axs:
        ax.set_xlim(2014.5, 2025.5)
        ax.xaxis.set_major_locator(MultipleLocator(2))
        ax.grid(axis='y', color='0.9', lw=0.6)
        ax.set_axisbelow(True)
    h, l = a.get_legend_handles_labels()
    fig.legend(h, l, ncol=5, loc='upper center', bbox_to_anchor=(0.5, 1.0), frameon=False,
               handlelength=1.6, columnspacing=1.4)
    fig.subplots_adjust(left=0.055, right=0.995, top=0.80, bottom=0.12)
    outp = os.path.join(FIGS, 'fig_panel.pdf')
    fig.savefig(outp)
    plt.close(fig)
    return outp


def fig_benchmark():
    """Observed 2025 local share (point, 95% interval) against the feasible
    benchmark predictions: equilibrium (light bar) and dynamic (dark bar)."""
    res = json.load(open(os.path.join(lib.RESULTS, 'rq3_suffix.json'), encoding='utf-8'))
    snaps = [('creation', 'at creation', 'o'), ('age180', 'at 180 days', 's')]
    eds = [w for w in ('ca', 'he', 'tr') if '%s|creation' % w in res]
    fig, ax = plt.subplots(figsize=(3.33, 2.55))
    yt, yl = [], []
    row = 0
    for w in eds:
        for s, lab, mk in snaps:
            k = '%s|%s' % (w, s)
            if k not in res:
                continue
            y = -row
            yt.append(y); yl.append('%s, %s' % (w, 'creation' if s == 'creation' else '180 days'))
            e, ci, dy = res[k]['est'], res[k]['ci'], res[k]['dynamic']
            ax.barh(y, 100 * (e['pred_max'] - e['pred_min']), left=100 * e['pred_min'], height=0.62,
                    color='#c6dbef', edgecolor='none', label='selection, equilibrium' if row == 0 else None)
            ax.barh(y, 100 * (dy['pred_max'] - dy['pred_min']), left=100 * dy['pred_min'], height=0.30,
                    color='#2171b5', edgecolor='none', label='selection, dynamic' if row == 0 else None)
            ax.plot([100 * ci['y1'][0], 100 * ci['y1'][1]], [y, y], color='#cb181d', lw=1.3)
            ax.plot([100 * e['y1']], [y], marker=mk, color='#cb181d', mec='white', mew=0.5, ms=5, ls='none',
                    label=('2025, ' + lab.replace('at ', '')) if w == eds[0] else None)
            ax.plot([100 * e['y0']], [y], marker='|', color='0.2', ms=7, mew=1.2, ls='none',
                    label='2015' if row == 0 else None)
            ax.plot([100 * e['mix']], [y], marker='D', mfc='none', mec='#6a3d9a', mew=1.1, ms=4.6, ls='none',
                    label='mixing' if row == 0 else None)
            row += 1
    ax.set_yticks(yt); ax.set_yticklabels(yl)
    ax.set_ylim(-row + 0.4, 0.6)
    ax.set_xlim(0, 36)
    ax.set_xlabel('Cohort local share $y$ (%)')
    ax.grid(axis='x', color='0.9', lw=0.6)
    ax.set_axisbelow(True)
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, ncol=2, loc='upper center', bbox_to_anchor=(0.55, 1.0), frameon=False,
               handlelength=1.2, columnspacing=0.8, fontsize=6.8)
    fig.subplots_adjust(left=0.27, right=0.97, top=0.75, bottom=0.16)
    outp = os.path.join(FIGS, 'fig_benchmark.pdf')
    fig.savefig(outp)
    plt.close(fig)
    return outp


if __name__ == '__main__':
    os.makedirs(FIGS, exist_ok=True)
    print('wrote', fig_panel())
    if os.path.exists(os.path.join(lib.RESULTS, 'rq3_suffix.json')):
        print('wrote', fig_benchmark())
