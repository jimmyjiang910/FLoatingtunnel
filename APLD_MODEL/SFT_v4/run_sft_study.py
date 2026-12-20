"""Run isolated SFT cases or re-export from validated native MAPDL data."""
import argparse
from datetime import datetime
from importlib import import_module, metadata
import json
import os
import re
from pathlib import Path
import shutil
import sys

from cases import HERE,cases,prepare
from solver import batch,digest,mapdl_executable,write_json

def require(test,message):
    if not test:
        raise ValueError(message)

def default_root():
    if os.environ.get("SFT_RUN_ROOT"):
        return Path(os.environ["SFT_RUN_ROOT"])
    legacy=Path("E:/MAPDL_Automation/studies")
    return legacy if legacy.is_dir() else Path.home()/"SFT_runs"

def preflight(selected,root,dest,needs_solver=True):
    """Run before creating a batch. No solver launch or license checkout."""
    issues=[]
    print("Python",sys.version.split()[0],sys.executable)
    if sys.version_info < (3,11):
        issues.append("Use Python 3.11+ (tested environment: Python 3.13)")
    modules={"numpy":"numpy","pandas":"pandas","matplotlib":"matplotlib",
             "ansys-mapdl-reader":"ansys.mapdl.reader"}
    for package,module in modules.items():
        try:
            obj=import_module(module)
            if package=="numpy" and not hasattr(obj,"trapezoid"):
                raise RuntimeError("numpy.trapezoid missing")
            if package=="ansys-mapdl-reader" and not hasattr(obj,"read_binary"):
                raise RuntimeError("read_binary missing")
            print(package,metadata.version(package))
        except Exception as exc:
            issues.append(f"{package}: {exc}")
    if needs_solver:
        exe=mapdl_executable()
        print("MAPDL",exe,"(license not tested)")
        if os.name!="nt" or not exe or not exe.is_file():
            issues.append("Set SFT_MAPDL to the actual Windows MAPDL executable")
    for name in ("SFT_v4.ans","SFT_POST.ans","extract.py","post.py","paper.py","figures.py","checks.py"):
        if not (HERE/name).is_file():
            issues.append(f"Missing {name}")
    for path in (root,dest):
        parent=next((x for x in [path,*path.parents] if x.exists()),None)
        if parent is None or not parent.is_dir() or not os.access(parent,os.W_OK):
            issues.append(f"Cannot write under {path}")
        else:
            print("Path",path,"free GiB",round(shutil.disk_usage(parent).free/2**30,1))
    for p in selected:
        print(json.dumps(p,ensure_ascii=False))
    if issues:
        raise SystemExit("\n".join(issues))
    print("Preflight OK",flush=True)

def export(work,output,raw_name="raw",cycles=None,plots=True):
    import numpy as np
    from extract import parameters,read_fields
    from post import summarize
    from checks import verify_result,verify_tables
    state=json.loads((work/"solve_manifest.json").read_text())
    job=state["job"]
    rst=work/(job+".rst")
    raw=work/raw_name
    origin=json.loads((raw/"origin.json").read_text())
    require(state["status"]=="finished" and job==origin["solver_job"],"Wrong solve")
    require(digest(rst)==state["rst_sha256"]==origin["rst_sha256"],"Wrong RST")
    require(digest(work/(job+".parm"))==state["parm_sha256"],"Wrong parameters")
    p=parameters(work/(job+".parm"))
    if (work/"case.json").exists():
        spec=json.loads((work/"case.json").read_text())
        p["PHASE"]=spec["phase"]
        wave_id=spec["parameters"]["wave_id"]
        require(job==spec["parameters"]["case_id"]==p["CASE_ID"] and wave_id==p["WAVE_ID"],"Case ID mismatch")
        for k,v in spec["parameters"].items():
            if isinstance(v,(float,int)):
                np.testing.assert_allclose(p[k.upper()],v,rtol=1e-10,atol=1e-12)
    else:
        require(job=="SFT_WH1" and "ENVSTR" in p,"Expected v3 reference")
        p.update(PHASE="v3",T_DYN0=2.2,Q_BUOY_STATIC=p["Q_BUOY"],PP_NCYC=3,
                 XI_WAVE=p["ALPHA_RAY"]/(2*p["WW"])+p["BETA_RAY"]*p["WW"]/2)
        wave_id="WH1"
    if cycles is not None:
        p["PP_NCYC"]=cycles
    require(1<=p["PP_NCYC"]<=p["TPER"],"Invalid candidate cycles")
    version=float(re.search(r"BUILD=\s*([0-9.]+)",state["release"])[1])
    data=read_fields(raw,p)
    checks=verify_result(rst,p,data,state)
    output.mkdir(parents=True,exist_ok=False)
    info=summarize(rst,output,job,p,data,wave_id,version)
    checks["rows"]=verify_tables(output,p,data)
    if plots:
        from figures import draw
        draw(output)
    report=dict(case_id=job,wave_id=wave_id,phase=p["PHASE"],mode="version comparison / parameter screening",
                solve=state,extraction=origin,checks=checks,paper=info,
                output_sha256={f.relative_to(output).as_posix():digest(f) for f in output.rglob("*.csv")},
                scripts={f.name:digest(f) for f in HERE.glob("*.py")})
    if (work/"case.json").exists():
        report["input"]=spec
    report["native_post"]=json.loads((work/("post_"+raw_name+"_manifest.json")).read_text())
    write_json(output/"run_manifest.json",report)
    print(job,info,checks["relative_imbalance"],flush=True)
    return report

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cases",type=Path,default=HERE/"cases.csv")
    cli.add_argument("--root",type=Path,default=default_root())
    cli.add_argument("--batch",default=datetime.now().strftime("SFT_%Y%m%d_%H%M%S"))
    cli.add_argument("--output",type=Path)
    cli.add_argument("--cycles",type=int,help="candidate period count override for re-export")
    cli.add_argument("--no-plots",action="store_true")
    stage=cli.add_mutually_exclusive_group()
    stage.add_argument("--prepare-only",action="store_true",help="generate inputs only, no license required")
    stage.add_argument("--check",action="store_true",help="inspect dependencies, paths and cases without starting MAPDL")
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--case",default="caseBWR_001")
    mode.add_argument("--all",action="store_true")
    mode.add_argument("--repost",type=Path,help="solved work directory, no new solve")
    args=cli.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9_-]+",args.batch),"Use an ASCII batch ID")
    dest=(args.output or HERE.parents[1]/"OUTPUT"/args.batch).resolve()
    if dest.exists() and not args.prepare_only:
        raise FileExistsError(dest)
    if args.repost:
        require(not args.prepare_only,"--prepare-only is for new solves")
        work=args.repost.resolve()
        raw="raw"
        state=json.loads((work/"solve_manifest.json").read_text())
        job=state["job"]
        require(state["status"]=="finished","Solve not finished")
        cached=(work/raw/"origin.json").is_file()
        required=[job+".rst",job+".parm"]
        if job!="SFT_WH1":
            required.append("case.json")
        if cached:
            required.extend(["post_raw_manifest.json", *("raw/"+n+".dat" for n in ("nodes","beams","times","fields","cables"))])
        else:
            required.append(job+".db")
        missing=[n for n in required if not (work/n).is_file()]
        require(not missing,f"Missing repost files: {missing}")
        print("Repost",job,"cached",cached)
        preflight([],work,dest,needs_solver=not cached)
        if args.cycles is not None:
            from extract import parameters
            require(1<=args.cycles<=parameters(work/(job+".parm"))["TPER"],"Invalid candidate cycles")
        if args.check:
            return
        if not cached:
            from extract import extract
            raw="raw"+datetime.now().strftime("%m%d%H%M%S")
            extract(work,job,raw)
        export(work,dest,raw,args.cycles,not args.no_plots)
        return
    require(args.cycles is None,"Set PP_NCYC in cases.csv for new solves")
    selected=[p for p in cases(args.cases) if args.all or p["case_id"]==args.case]
    require(selected,"No matching cases")
    root=(args.root/args.batch).resolve()
    if root.exists():
        raise FileExistsError(root)
    require(root!=dest and root not in dest.parents and dest not in root.parents,
            "Use separate work and output directories")
    if not args.prepare_only:
        preflight(selected,root,dest)
        if args.check:
            return
        from extract import extract
    root.mkdir(parents=True,exist_ok=False)
    shutil.copy2(args.cases,root/"cases.csv")
    for p in selected:
        name=p["case_id"]
        work=root/name
        prepare(work,p)
        print(work,flush=True)
        if args.prepare_only:
            continue
        batch(work,name,"SFT_v4.ans","solve")
        extract(work,name)
        export(work,dest/name,plots=not args.no_plots)
    if not args.prepare_only:
        from figures import collect
        collect(dest)
        print("Output",dest)

if __name__=="__main__":
    main()
