"""Publication data plots and batch comparisons based on case metadata."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BLUE="#125580"
TEAL="#007e77"
RED="#ca511e"
INK="#172f46"
plt.rcParams.update({"font.sans-serif":["Microsoft YaHei","SimHei","DejaVu Sans"],
                     "axes.spines.top":False,"axes.spines.right":False,
                     "axes.unicode_minus":False,"axes.edgecolor":"#9badb6","axes.labelcolor":INK,
                     "text.color":INK,"xtick.color":INK,"ytick.color":INK,
                     "axes.grid":True,"grid.alpha":0.22,"grid.linewidth":0.7,
                     "font.size":10,"axes.titleweight":"bold","figure.dpi":120})

def metadata(d):
    f=pd.read_csv(d/"screen/case_meta.csv",dtype=str)
    return dict(zip(f.key,f.value))

def finish(fig,folder,name):
    fig.tight_layout(pad=1.3)
    fig.savefig(folder/(name+".png"),dpi=175,facecolor="white",bbox_inches="tight")
    plt.close(fig)

def draw(d):
    out=d/"figures"
    out.mkdir()
    meta=metadata(d)
    title=f"{meta['wave_label']}   /   BWR {float(meta['BWR']):g}   /   H = {float(meta['Hwave']):g} m   /   T = {float(meta['Twave']):g} s   /   Uc = {float(meta['Uc']):g} m/s"
    paper=d/"paper"
    h=pd.read_csv(paper/"hist_mid.csv")
    start=float(meta["wave_start_total_s"])
    t=h.time-start
    window=f"波浪时间 {t.iloc[0]:g}–{t.iloc[-1]:g} s"
    def panels(n,caption):
        fig,axes=plt.subplots(n,1,sharex=True,figsize=(9,2.1*n+1.1),squeeze=False)
        fig.suptitle(caption+"    |    "+title,fontsize=12,fontweight="bold")
        return fig,axes[:,0]
    fig,ax=panels(2,"跨中位移")
    for a,k,c in zip(ax,["UY","UZ"],[TEAL,BLUE]):
        a.plot(t,h[k+"_mid"]*1000,color=c,lw=1.15)
        a.set_ylabel(k+" (mm)")
    ax[-1].set_xlabel("波浪相对时间 (s)")
    finish(fig,out,"01_mid")
    shape=pd.read_csv(paper/"shape_peak.csv").sort_values("X")
    pk=abs(h.UZ_mid).idxmax()
    fig,ax=panels(2,f"跨中 |UZ| 峰值时刻  {t[pk]:.2f} s")
    for a,k,c in zip(ax,["UY","UZ"],[TEAL,BLUE]):
        a.plot(shape.X/1000,shape[k]*1000,color=c)
        a.set_ylabel(k+" (mm)")
    ax[-1].set_xlabel("纵向位置 (km)")
    finish(fig,out,"02_shape")
    for file,src,keys,units,caption in [
        ("03_displacements","env_nodes",["UY","UZ"],["mm","mm"],"位移包络"),
        ("04_bending","env_elems",["MY","MZ"],["MN·m","MN·m"],"梁 I 端弯矩"),
        ("05_shear","env_elems",["QY","QZ"],["MN","MN"],"梁 I 端剪力"),
        ("06_axial_torsion","env_elems",["N","MX"],["MN","MN·m"],"梁 I 端轴力与扭矩")]:
        data=pd.read_csv(paper/(src+".csv")).sort_values("X")
        fig,ax=panels(2,caption)
        for a,k,unit in zip(ax,keys,units):
            scale=1000 if unit=="mm" else 1e-6
            x=data.X/1000
            high=data[k+"_max"]*scale
            low=data[k+"_min"]*scale
            a.fill_between(x,low,high,color=BLUE,alpha=.11)
            a.plot(x,high,color=BLUE,lw=1,label="最大")
            a.plot(x,low,color=TEAL,lw=1,label="最小")
            a.set_ylabel(f"{k} ({unit})")
        ax[0].legend(ncols=2,loc="upper right",fontsize=8)
        ax[-1].set_xlabel(("单元中心 X (km)" if src=="env_elems" else "节点 X (km)")+"    ·    "+window)
        finish(fig,out,file)
    entities=pd.read_csv(d/"screen/entity_map.csv")
    ec=pd.read_csv(paper/"env_cables.csv").drop(columns="type")
    wires=entities[entities.kind==3].merge(ec,left_on="entity_id",right_on="elem")
    fig,ax=panels(2,"索力包络")
    labels=[]
    for a,k in zip(ax,[3,4]):
        group=wires[wires.type==k].sort_values("x_m")
        idx=int(group.loc[group.F_max.idxmax(),"elem"])
        labels.append(f"第 {k-2} 类  {float(meta['TH_'+str(k-2)]):g}°   单元 {idx}")
        for side,mark in [(1,"o"),(-1,"s")]:
            subset=group[group.z_m*side>0]
            for field,c,label in [("F_max",BLUE,"最大"),("F_min",TEAL,"最小")]:
                a.plot(subset.x_m/1000,subset[field]/1e6,marker=mark,ms=3.5,mfc=c if side==1 else "white",
                       lw=.8,color=c,ls="-" if side==1 else "--",label=("+Z " if side==1 else "−Z ")+label)
        a.set_ylabel(f"第 {k-2} 类 (MN)")
    ax[0].legend(ncols=4,fontsize=8)
    ax[-1].set_xlabel("索站 X (km)    ·    "+window)
    finish(fig,out,"07_cables")
    hc=pd.read_csv(paper/"hist_cable.csv")
    fig,ax=panels(2,"最大张力控制索")
    for a,col,label,c in zip(ax,["FD_W","FV_W"],labels,[BLUE,TEAL]):
        a.plot(hc.time-start,hc[col]/1e6,lw=1.1,color=c,label=label)
        a.legend(fontsize=8,loc="upper right")
        a.set_ylabel("总张力 (MN)")
    ax[-1].set_xlabel("波浪相对时间 (s)")
    finish(fig,out,"08_cable_history")

def collect(root):
    records=[]
    for d in sorted(root.iterdir()):
        if not (d/"run_manifest.json").is_file():
            continue
        meta=metadata(d)
        df=pd.read_csv(d/"screen/scheme_summary.csv")
        for win in (1,2):
            row={k:meta[k] for k in ["case_id","wave_label","force_convention","LT","BWR","TH_1","TH_2","TH_3",
                                     "Hwave","Twave","Uc","CA","D0","TPER","DTDIV","candidate_complete_cycles"]}
            row["window"]=win
            row["start_s"]=float(meta["candidate_start_wave_s"]) if win==2 else 0
            row["end_s"]=float(meta["last_wave_relative_s"])
            for r in df[df.window==win].itertuples():
                if r.stat=="WINDOW":
                    continue
                row[f"{r.metric}{int(r.type) if r.metric=='T' else ''}_{r.stat}"]=float(r.value)
            records.append(row)
    frame=pd.DataFrame(records)
    frame.to_csv(root/"case_comparison.csv",index=False,encoding="utf-8-sig")
    subsets=frame[frame.window==2].groupby([c for c in frame.columns[:frame.columns.get_loc("window")] if c not in ["case_id","BWR"]])
    for index,(_,group) in enumerate(subsets,1):
        if group.BWR.nunique()<2:
            continue
        group=group.assign(BWR=group.BWR.astype(float)).sort_values("BWR")
        fig,axes=plt.subplots(2,2,figsize=(10,6))
        for a,metric,unit,factor in zip(axes.flat,["DUZ_HALFAMP","AZ_ABSMAX","MB_ABSMAX","T3_RANGE"],
                                      ["mm","m/s²","MN·m","MN"],[1000,1,1e-6,1e-6]):
            a.plot(group.BWR,group[metric]*factor,"o-",color=BLUE)
            a.set_xlabel("BWR")
            a.set_ylabel(f"{metric} ({unit})")
        fig.suptitle(f"{group.wave_label.iloc[0]}  |  末 {float(group.candidate_complete_cycles.iloc[0]):g} 周期候选窗口")
        finish(fig,root,f"bwr_group_{index:02d}")
