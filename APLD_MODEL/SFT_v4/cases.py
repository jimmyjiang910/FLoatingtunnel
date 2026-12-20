"""Generate isolated, explicit MAPDL inputs from the project wave library."""
import csv
import math
from pathlib import Path
import re
from solver import digest, runtime, write_json

HERE = Path(__file__).resolve().parent
WAVES = HERE.parent / "wave_cases"
DEFAULTS = dict(LT=5000, BWR=1.1, TH_1=45., TH_2=90., TH_3=60., TPER=25, DTDIV=40,
                CA=1., PP_NCYC=3, TSTART=3, D0=15)

def wave(label):
    if not re.fullmatch(r"W[HTC]\d+", label):
        raise ValueError("Invalid wave_id")
    path = WAVES / (label + ".ans")
    data = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        entry = line.split("!", 1)[0].strip()
        if not entry:
            continue
        k, v = map(str.strip, entry.split("="))
        if k not in ("Hwave", "Twave", "Uc") or k in data or not math.isfinite(float(v)):
            raise ValueError(path)
        data[k] = float(v)
    if len(data) != 3 or data["Hwave"] < 0 or data["Twave"] <= 0:
        raise ValueError(path)
    return data

def cases(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        cols = reader.fieldnames or []
        if not {"case_id","wave_id"} <= set(cols):
            raise ValueError("Case list requires case_id and wave_id columns")
        if len(cols) != len(set(cols)) or set(cols)-set(DEFAULTS)-{"case_id","wave_id"}:
            raise ValueError("Unknown or duplicate case fields")
        rows = list(reader)
    ids = set()
    for line, row in enumerate(rows, 2):
        if None in row or None in row.values():
            raise ValueError(f"{path}, row {line}: malformed CSV")
        name, label = row.pop("case_id"), row.pop("wave_id")
        if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,31}", name) or name.lower() in ids:
            raise ValueError(f"Invalid or duplicate ID {name}")
        ids.add(name.lower())
        p = {}
        for k, v in DEFAULTS.items():
            try:
                p[k] = type(v)(row.get(k) or v)
            except ValueError as exc:
                raise ValueError(f"{path}, row {line}: invalid {k}={row[k]!r}") from exc
        if not all(map(math.isfinite,p.values())) or p["BWR"] <= 0 or p["CA"] <= 0:
            raise ValueError(f"{name}: invalid BWR, mass or numeric value")
        if p["LT"] <= 0 or p["LT"]%200 or p["D0"] < 1:
            raise ValueError(f"{name}: use LT divisible by 200 m and D0 >= 1")
        if not (0 < p["TH_1"] <= 90 and 0 < p["TH_2"] <= 90 and
                0 < p["TH_3"] <= 90 and abs(p["TH_1"]-p["TH_2"]) > 1e-6):
            raise ValueError(f"{name}: invalid or coincident cable angles")
        if not (1 <= p["PP_NCYC"] <= p["TPER"] and 0 <= p["TSTART"] < p["TPER"] and p["DTDIV"] >= 4):
            raise ValueError(f"{name}: invalid time range")
        yield dict(case_id=name, wave_id=label, **p, **wave(label))

def prepare(work, p):
    work.mkdir(parents=True, exist_ok=False)
    name = p["case_id"]
    inputs = [f"/FILNAME,{name}",f"case_id='{name}'",f"wave_id='{p['wave_id']}'",
              "NMODE=20","XI=0.05",*(f"{k}={p[k]}" for k in DEFAULTS)]
    (work / "case_input.ans").write_text("\n".join(inputs)+"\n", encoding="ascii")
    (work / "wave.ans").write_text("".join(f"{k}={p[k]}\n" for k in ("Hwave","Twave","Uc")), encoding="ascii")
    model = HERE / "SFT_v4.ans"
    (work / model.name).write_text(runtime(model.read_text(encoding="utf8")), encoding="ascii")
    write_json(work/"case.json",dict(parameters=p, phase="FULL02", source_sha256=digest(model),
               wave_sha256=digest(WAVES / (p["wave_id"]+".ans"))))
