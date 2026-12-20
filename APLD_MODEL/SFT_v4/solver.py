"""Isolated MAPDL batch jobs. Never reuse an existing solver log."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

def mapdl_executable():
    """Prefer an explicit selection, then the tested 22.1 release, then newest."""
    if os.environ.get("SFT_MAPDL"):
        return Path(os.environ["SFT_MAPDL"].strip('"')).expanduser().resolve()
    candidates = {}
    for key, value in os.environ.items():
        match = re.fullmatch(r"AWP_ROOT(\d{3})", key, re.I)
        if match and value:
            release = match[1]
            exe = Path(value) / "ansys/bin/winx64" / f"ANSYS{release}.exe"
            if exe.is_file():
                candidates[release] = exe.resolve()
    legacy = Path(r"D:\ansys\ANSYS Inc\v221\ANSYS\bin\winx64\ANSYS221.exe")
    if legacy.is_file():
        candidates.setdefault("221", legacy)
    if not candidates:
        return None
    return candidates.get("221", candidates[max(candidates)])

def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)

def now():
    return datetime.now(timezone.utc).isoformat()

def runtime(text):
    lines = [line.split("!", 1)[0].rstrip() for line in text.splitlines()]
    return "\n".join(lines).encode("ascii", errors="replace").decode("ascii") + "\n"

def batch(directory, job, deck, stage):
    log = directory / (stage + ".out")
    manifest = directory / (stage + "_manifest.json")
    if log.exists() or manifest.exists():
        raise FileExistsError(log)
    exe = mapdl_executable()
    if os.name != "nt" or not exe or not exe.is_file():
        raise RuntimeError("Windows MAPDL executable unavailable. Set SFT_MAPDL to the local executable.")
    args = [str(exe), "-b", "-smp", "-np", "2", "-m", "2048", "-j", job,
            "-i", deck, "-o", log.name]
    data = dict(job=job, command=args, cwd=str(directory), start=now(), status="running",
                inputs={p.name: digest(p) for p in directory.glob("*.ans")})
    write_json(manifest, data)
    print(now(), job, stage, flush=True)
    try:
        with (directory / (stage+".console")).open("xb") as stream:
            status = subprocess.run(args, cwd=directory, stdout=stream, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW).returncode
        data["returncode"] = status
        text = log.read_text(encoding="ascii", errors="replace")
        data["release"] = next((s.strip() for s in text.splitlines() if "RELEASE" in s and "202" in s), "")
        data["converged_markers"] = text.count(">>> SOLUTION CONVERGED AFTER")
        data["warnings"] = text.count("*** WARNING ***")
        failed = re.search(r"\*\*\* (?:ERROR|FATAL) \*\*\*|SOLUTION (?:IS )?NOT CONVERGED|SOLUTION FAILED TO CONVERGE", text, re.I)
        if status or failed or not re.search(r"(?m)^\s*SFT_STAGE_COMPLETE\s*$",text):
            raise RuntimeError(f"Inspect {log} and {job}.err (return code {status})")
        if stage == "solve":
            for ext in ["rst","db","parm"]:
                p = directory / f"{job}.{ext}"
                data[ext+"_sha256"] = digest(p)
        data["status"] = "finished"
    except Exception as exc:
        data.update(status="failed", error=str(exc))
        raise
    finally:
        data["end"] = now()
        write_json(manifest, data)
        print(now(), job, data["status"], flush=True)
    return data
