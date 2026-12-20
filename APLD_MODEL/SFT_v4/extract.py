"""Read the saved database with MAPDL. Use the independent RST reader only for checks."""
import json
import re
import numpy as np
from cases import HERE
from solver import batch, digest, runtime, write_json

def parameters(path):
    text = path.read_text(encoding="ascii", errors="replace")
    def number(v):
        return float(v.replace("D","E"))
    p = {key:number(value) for key,value in re.findall(r"(?m)^\*SET,\s*(\w+)\s*,\s*([-+0-9.EeDd]+)", text)}
    for key, value in re.findall(r"(?m)^\*SET,\s*(\w+)\s*,\s*'([^']*)'", text):
        p[key] = value.strip()
    for key, n, block in re.findall(r"\*PREAD,(\w+)\s*,\s*(\d+)\s*\n(.*?)END PREAD",text,re.S):
        values = [number(line[i:i+20]) for line in block.splitlines() for i in range(0,len(line),20) if line[i:i+20].strip()]
        if len(values)!=int(n):
            raise ValueError(key)
        p[key]=values
    return p

def extract(work, job, folder="raw"):
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,19}",folder):
        raise ValueError(folder)
    state = json.loads((work/"solve_manifest.json").read_text())
    if state["status"] != "finished" or state["job"] != job:
        raise RuntimeError("Missing completed solve")
    for ext in ("rst","db","parm"):
        if digest(work/f"{job}.{ext}") != state[ext+"_sha256"]:
            raise ValueError("Wrong or changed "+ext)
    data = parameters(work/(job+".parm"))
    raw = work/folder
    raw.mkdir()
    # v3 has 2.2 hardcoded in the deck. v4 always supplies T_DYN0 explicitly.
    t0 = data.get("T_DYN0",2.2)
    source = HERE/"SFT_POST.ans"
    deck = f"RESUME,{job},db\nPP_RST='{job}'\nPP_DIR='{folder}'\nt_dyn0={t0}\n"
    deck += runtime(source.read_text(encoding="utf8"))+"/EXIT,NOSAVE\n"
    name = "post_"+folder
    (work/(name+".ans")).write_text(deck,encoding="ascii")
    batch(work,name,name+".ans",name)
    write_json(raw/"origin.json",dict(solver_job=job, rst_sha256=state["rst_sha256"],
               source_sha256=digest(source), raw_sha256={p.name:digest(p) for p in raw.glob("*.dat")}))

def read_fields(raw,p):
    origin = json.loads((raw/"origin.json").read_text())
    for name,sha in origin["raw_sha256"].items():
        if digest(raw/name)!=sha:
            raise ValueError("Changed post data "+name)
    times,nodes,beams,cables = [np.loadtxt(raw/(name+".dat")) for name in ("times","nodes","beams","cables")]
    tol = max(1e-7,abs(times[-1])*1e-9)
    t0=p["T_DYN0"]
    base=np.flatnonzero(abs(times-t0)<=tol)
    if len(base)!=1 or abs(times[-1]-t0-p["T_END"])>tol or (np.diff(times[base[0]:])<=tol).any():
        raise ValueError("Invalid equilibrium or result times")
    nn,nb,nc=len(nodes),len(beams),len(cables)
    flat=np.fromstring((raw/"fields.dat").read_bytes(),sep=" ",dtype=float)
    rows=flat.reshape(len(times)-base[0],5*nn+8*nb+nc)
    if not np.isfinite(rows).all():
        raise ValueError("Nonfinite APDL data")
    motion=rows[:,:5*nn].reshape(len(rows),nn,5)
    moment=rows[:,5*nn:5*nn+4*nb].reshape(len(rows),nb,4)
    force=rows[:,5*nn+4*nb:-nc].reshape(len(rows),nb,4)
    return times,base[0],nodes,beams,cables,motion,moment,force,rows[:,-nc:]
