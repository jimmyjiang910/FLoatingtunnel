"""Eight legacy-compatible CSVs with complete saved-substep envelopes."""
import csv
import numpy as np
import pandas as pd

def envelopes(data, labels):
    out = {}
    for j,label in enumerate(labels):
        out[label+"_max"] = data[:,:,j].max(axis=0)
        out[label+"_min"] = data[:,:,j].min(axis=0)
    return out

def paper_tables(dest,wave_id,p,data,mid,tol):
    dest.mkdir()
    times,base,nodes,beams,cables,motion,moment,force,tension=data
    total=times[base:]
    rel=total-p["T_DYN0"]
    first=p["TSTART"]*p["TWAVE"]
    use=np.flatnonzero(rel>=first-tol)
    if not len(use) or abs(rel[use[0]]-first)>tol:
        raise ValueError("Missing paper window endpoint")
    x=nodes[:,1]
    # Symmetric tie-break toward the outside for quarter points.
    # The prestressed MAPDL geometry includes small longitudinal shifts.
    # Use nominal spacing to resolve ties, and publish the actual result X.
    order=np.argsort(x)
    nominal=np.empty_like(x)
    nominal[order]=np.linspace(0,p["LT"],len(x))
    dist=abs(nominal-p["LT"]/4)
    tied=np.flatnonzero(dist<=dist.min()+tol)
    left=tied[np.argmin(x[tied])]
    right=np.argmin(abs(nominal-(p["LT"]-nominal[left])))
    if abs(nominal[left]+nominal[right]-p["LT"])>tol:
        raise ValueError("Asymmetric mesh at quarter points")
    coords=dict(zip(nodes[:,0],x))
    center=np.array([(coords[i]+coords[j])/2 for _,i,j in beams])
    peak=use[np.argmax(abs(motion[use,mid,1]))]
    def write(name,cols):
        pd.DataFrame(cols).to_csv(dest/(name+".csv"),index=False,float_format="%.16g")
    write("hist_mid",dict(time=total[use],UY_mid=motion[use,mid,0],UZ_mid=motion[use,mid,1],
                          UY_q1=motion[use,left,0],UY_q3=motion[use,right,0]))
    write("shape_peak",dict(X=x,UY=motion[peak,:,0],UZ=motion[peak,:,1]))
    write("env_nodes",dict(X=x,**envelopes(motion[use],["UY","UZ"])))
    # v3 compatibility: I-end values plotted at centroid X. Screen output uses actual ends.
    write("env_elems",dict(X=center,**envelopes(moment[use],["MY","MZ"]),
                           **envelopes(force[use],["QY","QZ","N","MX"])))
    write("elem_static",dict(X=center,MZ=moment[0,:,1],MY=moment[0,:,0],N=force[0,:,2],MX=force[0,:,3]))
    high=tension[use].max(axis=0)
    low=tension[use].min(axis=0)
    ids=[]
    for typ in (3,4):
        group=np.flatnonzero(cables[:,1]==typ)
        ids.append(group[np.argmax(high[group])])
    labels=["VERT" if p[f"TH_{int(t)-2}"]==90 else "DIAG" for t in cables[:,1]]
    write("env_cables",dict(type=labels,elem=cables[:,0].astype(int),F_max=high,F_min=low))
    write("hist_cable",dict(time=total[use],FD_W=tension[use,ids[0]],FV_W=tension[use,ids[1]]))
    with (dest/"summary.csv").open("w",newline="",encoding="ascii") as stream:
        csv.writer(stream).writerows([
            ["CASE","LT","BWR","TH1","TH2","Hwave","Twave","Uc","TPER","DTDIV"],
            [wave_id,*[p[k] for k in ("LT","BWR","TH_1","TH_2","HWAVE","TWAVE","UC","TPER","DTDIV")]],
            ["CA","rho_pipe","q0_N_m","q_stat","UY_st","UZ_st","f1_Hz","f10_Hz","alpha","beta"],
            [p["CA"],p["RHO_PIPE"],p["FNET_N"]/p["LT"],p["Q_BUOY_STATIC"],*motion[0,mid,:2],
             p["FREQ_HZ"][0],p["FREQ_HZ"][9],p["ALPHA_RAY"],p["BETA_RAY"]],
            ["nstep","Nnode","Nelem","ENVSTR"],[int(p["NSTEP"]),len(nodes),len(beams),1]])
    diagnostics=dict(start_s=first, samples=len(use),quarter_x_m=x[[left,right]].tolist(),
                     quarter_nodes=nodes[[left,right],0].astype(int).tolist(),peak_wave_s=rel[peak],
                     control_ids=cables[ids,0].astype(int).tolist(), UZ_peak_mm=motion[peak,mid,1]*1000,
                     alternate_sample_UZ_min_mm=motion[use[::2],mid,1].min()*1000,
                     alternate_sample_type3_max_MN=tension[use[::2]][:,cables[:,1]==3].max()/1e6)
    if p["TPER"]>=8:
        tail=rel>=p["T_END"]-8*p["TWAVE"]-tol
        diagnostics["last8_samples"]=int(tail.sum())
        diagnostics["last8_mid_half_mm"]=(np.ptp(motion[tail,mid,:2],axis=0)*500).tolist()
    return diagnostics
