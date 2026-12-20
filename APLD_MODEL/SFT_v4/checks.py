"""Run evidence and independent spot checks against MAPDL RST (no binary export)."""
from collections import Counter
import numpy as np
import pandas as pd
from ansys.mapdl.reader import read_binary

def require(test, message):
    if not test:
        raise ValueError(message)

def verify_result(rst,p,data,state):
    times,base,nodes,beams,cables,motion,moment,force,tension=data
    result=read_binary(str(rst))
    require(state["converged_markers"]>=len(times) and state["returncode"]==0,"Solve incomplete")
    np.testing.assert_allclose(result.time_values,times,rtol=0,atol=1e-8)
    mesh=result.mesh
    elements=list(mesh.elem)
    counts=Counter(int(e[1]) for e in elements)
    nstation=int(p["LT"]/(2*p["LS"]))
    nb=int(p["D0"]*p["LT"]/p["LS"])
    require(counts=={1:nb,2:nstation,3:2*nstation,4:2*nstation,5:2*nstation,6:nb+1},"Element counts")
    types=dict(mesh.ekey.tolist())
    require(all(types[k]==v for k,v in enumerate([188,188,180,180,184,21],1)),"Element types")
    pipe=nodes[:,0].astype(int)
    masses=[e for e in elements if e[1]==6]
    require(sorted(e[10] for e in masses)==pipe.tolist(),"Missing mass at pipe node")
    ends=set(pipe[[np.argmin(nodes[:,1]),np.argmax(nodes[:,1])]])
    require(all(e[2]==(7 if e[10] in ends else 6) for e in masses),"Mass weights")
    mass=sum((0.5 if e[2]==7 else 1)*p["M_NODE"] for e in masses)
    np.testing.assert_allclose(mass,p["CA"]*p["RHO_WATER"]*p["S2"]*p["LT"],rtol=1e-9)
    require(len(beams)==nb and len(cables)==nstation*4,"Incomplete maps")
    require(all(np.all(tags==np.sort(np.unique(tags))) for tags in (pipe,beams[:,0],cables[:,0])),"Entity ordering")
    np.testing.assert_allclose(mesh.nodes[np.searchsorted(mesh.nnum,pipe)],nodes[:,1:],rtol=0,atol=1e-7)
    mapping={e[8]:e for e in elements}
    for eid,i,j in beams:
        require(mapping[eid][1]==1 and list(mapping[eid][10:12])==[i,j],"Beam connectivity")
    for eid,typ,x,y,z in cables:
        e=mapping[eid]
        require(e[1]==typ,"Cable type")
        xyz=mesh.nodes[np.searchsorted(mesh.nnum,e[10:12])].mean(axis=0)
        np.testing.assert_allclose(xyz,[x,y,z],atol=1e-7)
    reaction,_,dof=result.nodal_reaction_forces(int(base))
    fy=float(reaction[dof==2].sum())
    target=p["LT"]*p["Q_BUOY_STATIC"]
    balance=abs(fy+target)/max(abs(target),1)
    require(balance<1e-5,"Static equilibrium diagnostic failed")
    np.testing.assert_allclose(p["FNET_N"]-p["WC_SUB"],target,rtol=1e-9)
    np.testing.assert_allclose(p["RHO_PIPE"]*p["S1"]*p["BWR"],p["RHO_WATER"]*p["S2"],rtol=1e-9)
    # Rebuild all force ordinates independently from the saved wave data.
    phi=np.asarray(p["TIME_ARR"])*p["OMEGA"]
    s=1 if p["PHASE"]=="v3" else -1
    uy=s*p["UMAX_TUN"]*np.sin(phi)
    uz=p["UC"]+p["UMAX_TUN"]*np.cos(phi)
    a=p["OMEGA"]*p["UMAX_TUN"]
    drag=p["A_MOR"]*np.hypot(uy,uz)
    np.testing.assert_allclose(p["FY_ARR"],drag*uy-p["B_MOR"]*a*np.cos(phi),atol=1e-5,rtol=1e-8)
    np.testing.assert_allclose(p["FZ_ARR"],drag*uz+s*p["B_MOR"]*a*np.sin(phi),atol=1e-5,rtol=1e-8)
    j=int(np.flatnonzero(pipe==p["N_MID"])[0])
    selected=np.unique(np.r_[np.linspace(0,len(motion)-1,5,dtype=int),np.argmax(abs(motion[:,j,1])),
                               np.argmax(tension.max(axis=1)),np.argmax(np.hypot(moment[:,:,0],moment[:,:,1]).max(axis=1))])
    for idx in selected:
        iset=int(base+idx)
        numbers,solution=result.nodal_solution(iset)
        np.testing.assert_allclose(solution[np.searchsorted(numbers,pipe),1:4],motion[idx,:,:3],rtol=3e-7,atol=1e-8)
        if idx:
            numbers,acc=result.nodal_acceleration(iset)
            np.testing.assert_allclose(acc[np.searchsorted(numbers,pipe),1:3],motion[idx,:,3:],rtol=3e-7,atol=1e-8)
        ids,values,_=result.element_solution_data(iset,datatype="EMS")
        misc=dict(zip(ids,values))
        raw=np.array([misc[int(eid)][:16] for eid in beams[:,0]])
        np.testing.assert_allclose(raw[:,[1,2,14,15]],moment[idx],rtol=3e-7,atol=1e-8)
        np.testing.assert_allclose(raw[:,[5,4,0,3]],force[idx],rtol=3e-7,atol=1e-8)
        np.testing.assert_allclose([misc[int(eid)][0] for eid in cables[:,0]],tension[idx],rtol=3e-7,atol=1e-8)
    return dict(saved_sets=len(times),final_time_s=times[-1],counts_by_type=dict(counts),station_count=nstation,
                added_mass_per_direction_kg=mass,static_reaction_N=fy,static_applied_N=target,
                relative_imbalance=balance,checked_result_times_s=times[base+selected].tolist(),
                wave_forces_checked=len(phi),frequency_Hz=p["FREQ_HZ"],mesh_time_independence_verified=False,
                engineering_acceptance=False)

def verify_tables(output,p,data):
    times,base,nodes,beams,cables,motion,moment,force,tension=data
    screen=output/"screen"
    paper=output/"paper"
    paths=[*screen.glob("*.csv"),*paper.glob("*.csv")]
    require(len(list(screen.glob("*.csv")))==14 and len(paths)==22,"Missing files")
    for path in paths:
        if path.name=="summary.csv":
            continue
        frame=pd.read_csv(path)
        require(not frame.empty and not frame.isna().any().any(),str(path))
        require(np.isfinite(frame.select_dtypes(include="number").values).all(),str(path))
    mid=pd.read_csv(screen/"mid_history.csv")
    hist=pd.read_csv(paper/"hist_mid.csv")
    np.testing.assert_allclose(mid.t_total_s,times[base:])
    np.testing.assert_allclose(mid.UZ_m.iloc[-len(hist):],hist.UZ_mid,atol=1e-10)
    env=pd.read_csv(paper/"env_nodes.csv")
    imid=int(np.argmin(abs(env.X-p["LT"]/2)))
    np.testing.assert_allclose([env.UZ_min[imid],env.UZ_max[imid]],[hist.UZ_mid.min(),hist.UZ_mid.max()],atol=1e-10)
    shape=pd.read_csv(paper/"shape_peak.csv")
    np.testing.assert_allclose(abs(shape.UZ[imid]),abs(hist.UZ_mid).max(),atol=1e-10)
    cyc=pd.read_csv(screen/"mid_cycle_check.csv")
    require(len(cyc)==5*p["PP_NCYC"] and np.allclose(cyc.coverage,1),"Incomplete cycles")
    worst=pd.read_csv(screen/"worst_cables.csv")
    history=pd.read_csv(screen/"cable_history.csv")
    for row in worst.itertuples():
        y=history.loc[(history.element_id==row.element_id)&(history.window==row.window)&(history.in_window==1),"tension_N"]
        np.testing.assert_allclose(row.value,[y.max(),y.min(),y.max()-y.min()][int(row.criterion)-1])
    return {path.relative_to(output).as_posix():len(path.read_bytes().splitlines())-1 for path in paths if path.name!="summary.csv"}
