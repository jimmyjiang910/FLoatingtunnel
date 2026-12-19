"""Make publication-style figures from a completed SFT run directory.

Usage: python make_figures.py <run_dir> [out_dir]
Reads summary.csv, hist_mid.csv, hist_cable.csv, env_nodes.csv,
env_elems.csv, env_cables.csv, shape_peak.csv.
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.collections import LineCollection

FONT = r'C:\Windows\Fonts\msyh.ttc'
font_manager.fontManager.addfont(FONT)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=FONT).get_name()
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['axes.grid'] = True
plt.rcParams['grid.alpha'] = 0.3
plt.rcParams['figure.dpi'] = 150
plt.rcParams['font.size'] = 10


def read(run, name):
    df = pd.read_csv(os.path.join(run, name))
    df.columns = [c.strip() for c in df.columns]
    return df


def main():
    run = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(run, 'figs')
    os.makedirs(out, exist_ok=True)

    h = read(run, 'hist_mid.csv')
    hc = read(run, 'hist_cable.csv')
    en = read(run, 'env_nodes.csv').sort_values('X')
    ee = read(run, 'env_elems.csv').sort_values('X')
    ec = read(run, 'env_cables.csv')
    sh = read(run, 'shape_peak.csv').sort_values('X')
    try:
        s = read(run, 'summary.csv')
        f1 = float(s[[c for c in s.columns if c.startswith('f1_Hz')][0]].iloc[0])
    except Exception:
        f1 = float('nan')

    t = h['time'] - 2.2

    # ---------- 1. time histories ----------
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    axes[0].plot(t, h['UY_mid'] * 1000, lw=1.0, color='tab:blue')
    axes[0].axhline(h['UY_mid'].iloc[-1] * 1000, color='0.6', ls='--', lw=0.8)
    axes[0].set_ylabel('竖向位移 UY / mm')
    axes[1].plot(t, h['UZ_mid'] * 1000, lw=1.0, color='tab:red')
    axes[1].axhline(0, color='0.6', ls='--', lw=0.8)
    axes[1].set_ylabel('横向位移 UZ / mm')
    axes[1].set_xlabel('波浪作用时间 / s')
    fig.suptitle('WH1 跨中位移时程（H=1.5 m, T=8 s）')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig1_时程.png'))
    plt.close(fig)

    # ---------- 2. displacement envelope ----------
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    axes[0].fill_between(en['X'] / 1000, en['UY_min'] * 1000, en['UY_max'] * 1000,
                         color='tab:blue', alpha=0.30, lw=0)
    axes[0].plot(en['X'] / 1000, en['UY_max'] * 1000, lw=0.8, color='tab:blue')
    axes[0].plot(en['X'] / 1000, en['UY_min'] * 1000, lw=0.8, color='tab:blue')
    axes[0].set_ylabel('UY 包络 / mm')
    axes[1].fill_between(en['X'] / 1000, en['UZ_min'] * 1000, en['UZ_max'] * 1000,
                         color='tab:red', alpha=0.30, lw=0)
    axes[1].plot(en['X'] / 1000, en['UZ_max'] * 1000, lw=0.8, color='tab:red')
    axes[1].plot(en['X'] / 1000, en['UZ_min'] * 1000, lw=0.8, color='tab:red')
    axes[1].set_ylabel('UZ 包络 / mm')
    axes[1].set_xlabel('沿隧道位置 X / km')
    fig.suptitle('WH1 位移沿程包络')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig2_位移包络.png'))
    plt.close(fig)

    # ---------- 3. moment envelopes ----------
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    axes[0].fill_between(ee['X'] / 1000, ee['MZ_min'] / 1e6, ee['MZ_max'] / 1e6,
                         color='tab:purple', alpha=0.30, lw=0)
    axes[0].plot(ee['X'] / 1000, ee['MZ_max'] / 1e6, lw=0.8, color='tab:purple')
    axes[0].plot(ee['X'] / 1000, ee['MZ_min'] / 1e6, lw=0.8, color='tab:purple')
    axes[0].set_ylabel('Mz（绕 Z，竖向弯曲）/ MN·m')
    axes[1].fill_between(ee['X'] / 1000, ee['MY_min'] / 1e6, ee['MY_max'] / 1e6,
                         color='tab:green', alpha=0.30, lw=0)
    axes[1].plot(ee['X'] / 1000, ee['MY_max'] / 1e6, lw=0.8, color='tab:green')
    axes[1].plot(ee['X'] / 1000, ee['MY_min'] / 1e6, lw=0.8, color='tab:green')
    axes[1].set_ylabel('My（绕 Y，横向弯曲）/ MN·m')
    axes[1].set_xlabel('沿隧道位置 X / km')
    fig.suptitle('WH1 弯矩沿程包络')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig3_弯矩包络.png'))
    plt.close(fig)

    # ---------- 4. shear envelope ----------
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.fill_between(ee['X'] / 1000, ee['QY_min'] / 1e6, ee['QY_max'] / 1e6,
                    color='tab:orange', alpha=0.30, lw=0)
    ax.plot(ee['X'] / 1000, ee['QY_max'] / 1e6, lw=0.8, color='tab:orange')
    ax.plot(ee['X'] / 1000, ee['QY_min'] / 1e6, lw=0.8, color='tab:orange')
    ax.set_xlabel('沿隧道位置 X / km')
    ax.set_ylabel('Qy 包络 / MN')
    ax.set_title('WH1 竖向剪力沿程包络')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig4_剪力包络.png'))
    plt.close(fig)

    # ---------- 5. cable force along tunnel ----------
    diag = ec[ec['type'].astype(str).str.strip() == 'DIAG'].reset_index(drop=True)
    vert = ec[ec['type'].astype(str).str.strip() == 'VERT'].reset_index(drop=True)
    xd = (200 * (diag.index // 2 + 1) - 100) / 1000
    xv = (200 * (vert.index // 2 + 1) - 100) / 1000
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(xv, vert['F_max'] / 1e6, 'o-', ms=3, lw=1.0, label='竖缆 F_max')
    ax.plot(xv, vert['F_min'] / 1e6, 'o--', ms=3, lw=1.0, label='竖缆 F_min')
    ax.plot(xd, diag['F_max'] / 1e6, 's-', ms=3, lw=1.0, label='斜缆 F_max')
    ax.plot(xd, diag['F_min'] / 1e6, 's--', ms=3, lw=1.0, label='斜缆 F_min')
    ax.set_xlabel('沿隧道位置 X / km')
    ax.set_ylabel('缆索轴力 / MN')
    ax.set_title('WH1 锚索轴力沿程包络')
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig5_缆力沿程.png'))
    plt.close(fig)

    # ---------- 6. worst cable time history ----------
    fig, ax = plt.subplots(figsize=(9, 4))
    t2 = hc['time'] - 2.2
    ax.plot(t2, hc['FD_W'] / 1e6, lw=1.0, label='最不利斜缆')
    ax.plot(t2, hc['FV_W'] / 1e6, lw=1.0, label='最不利竖缆')
    ax.set_xlabel('波浪作用时间 / s')
    ax.set_ylabel('轴力 / MN')
    ax.set_title('WH1 最不利锚索轴力时程')
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig6_缆力时程.png'))
    plt.close(fig)

    # ---------- 7. deformed shape at UZ peak ----------
    exag = 30.0
    y = -40.0 + sh['UY'] * exag
    x = sh['X'] / 1000
    pts = np.array([x, y]).T.reshape(-1, 1, 2)
    segs = np.concatenate([pts[:-1], pts[1:]], axis=1)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    lc = LineCollection(segs, cmap='jet', linewidth=2.5)
    lc.set_array(sh['UZ'][:-1] * 1000)
    ax.add_collection(lc)
    # cables
    for xs in np.arange(0.1, 5.0, 0.2):
        i = int(np.argmin(np.abs(sh['X'] / 1000 - xs)))
        ax.plot([xs, xs], [y.iloc[i] - 3.75 * exag / 20, -100], color='0.55', lw=0.5)
    ax.plot([0, 5], [-100, -100], color='0.3', lw=1.2)
    ax.text(0.05, -97, '海床', fontsize=8, color='0.3')
    ax.set_xlim(-0.1, 5.1)
    ax.set_ylim(-105, -30)
    ax.set_xlabel('沿隧道位置 X / km')
    ax.set_ylabel('竖向坐标 Y / m（变形放大 %d 倍）' % exag)
    ax.set_title('WH1 UZ 峰值时刻管体变形与缆索（颜色为 UZ，mm）')
    cb = fig.colorbar(lc, ax=ax, pad=0.01)
    cb.set_label('UZ / mm')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig7_变形示意.png'))
    plt.close(fig)

    print('figures written to', out)


if __name__ == '__main__':
    main()
