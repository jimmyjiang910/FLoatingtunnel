"""SFT_v4 screening. PARAM_POST table layout and statistics from post_bwr_binary.py.
Only native SFT_POST.ans supplies field values. All windows refer to wave-relative time.
"""
from datetime import datetime
import numpy as np
import pandas as pd
from paper import paper_tables

LABELS = {1: "UY", 2: "UZ", 3: "ROTX", 4: "AY", 5: "AZ", 6: "DUY", 7: "DUZ", 8: "DROTX", 9: "DUYZ", 11: "MY", 12: "MZ", 13: "MB", 14: "T"}
PARAMS = ["LT", "LS", "HT", "HS", "R1", "R2", "R3", "R4", "TH_1", "TH_2", "TH_3", "BWR", "Hwave", "Twave", "Uc", "t_dyn0", "t_end", "dt", "rho_pipe", "rho_water", "Cd", "Cm", "xi", "alpha_ray", "beta_ray", "xi_wave"]

def summarize(result_path, output, case, p, data, wave_id, version):
    destination = output/"screen"
    destination.mkdir(parents=True)
    params = {key:p[key.upper()] for key in PARAMS}
    nc = int(p["PP_NCYC"])
    time_all, base, nodes, beams, cables, motion, moment, force, tension = data
    total_time=time_all[base:]
    wave_time=total_time-params["t_dyn0"]
    tolerance=max(1e-7,abs(time_all[-1])*1e-9)
    stop=params["t_end"]
    start=stop-nc*params["Twave"]
    if nc<1 or any(not np.any(abs(wave_time-t)<=tolerance) for t in np.linspace(start,stop,nc+1)):
        raise ValueError("Candidate must contain complete cycles at saved endpoints")
    windows=[np.ones(len(total_time),dtype=bool),wave_time>=start-tolerance]
    pipe_nodes=nodes[:,0].astype(int)
    geometry=dict(zip(pipe_nodes,nodes[:,1:]))
    midpoint_index=int(np.argmin(abs(nodes[:,1]-params["LT"]/2)))
    midpoint=int(pipe_nodes[midpoint_index])
    if abs(nodes[midpoint_index,1]-params["LT"]/2)>1e-6 or midpoint!=p['N_MID']:
        raise ValueError("No matching midspan node")
    cable_distance=abs(cables[:,2]-params["LT"]/2)
    mid_cables=abs(cable_distance-cable_distance.min())<=tolerance
    info_rows=[]
    for node, xyz in zip(pipe_nodes,nodes[:,1:]):
        for metric in range(1,10):
            info_rows.append([1,node,1,metric,*xyz,0])
    for eid,ni,nj in beams:
        for end,node in enumerate((ni,nj),1):
            for metric in (11,12,13):
                info_rows.append([2,eid,1,metric,*geometry[node],end])
    cable_offset=len(info_rows)
    for eid,typ,x,y,z in cables:
        info_rows.append([3,eid,typ,14,x,y,z,3])
    info=np.asarray(info_rows,dtype=float)
    samples=len(total_time)
    node_count,beam_count=len(nodes),len(beams)
    baseline=motion[0,:,:3]
    delta=motion[:,:,:3]-baseline
    xyz=np.concatenate([motion,delta,np.linalg.norm(delta[:,:,:2],axis=2,keepdims=True)],axis=2)
    bending=moment.reshape(samples,beam_count,2,2)
    bend=np.concatenate([bending,np.linalg.norm(bending,axis=3,keepdims=True)],axis=3)
    values=np.column_stack([xyz.reshape(samples,-1),bend.reshape(samples,-1),tension])
    if values.shape != (samples,len(info)) or not np.isfinite(values).all():
        raise ValueError("Invalid result fields")
    statistics = []
    rows = np.arange(len(info))
    for mask in windows:
        segment, times = values[mask], wave_time[mask]
        imin, imax = np.argmin(segment, axis=0), np.argmax(segment, axis=0)
        minimum, maximum = segment[imin, rows], segment[imax, rows]
        mean = np.trapezoid(segment, times, axis=0) / (times[-1] - times[0])
        rms = np.sqrt(np.maximum(np.trapezoid(segment ** 2, times, axis=0) / (times[-1] - times[0]), 0))
        statistics.append({"min": minimum, "max": maximum, "tmin": times[imin], "tmax": times[imax], "half": (maximum - minimum) / 2, "mean": mean, "rms": rms})

    def write(name, rows_to_write, columns):
        pd.DataFrame(rows_to_write, columns=columns).to_csv(destination / (name + ".csv"), index=False, float_format="%.16e")

    metadata = {"case_id": case, "result_basename": result_path.stem, "result_working_directory": str(result_path.parent), "solver_release_number": version, "result_size_MB": result_path.stat().st_size / 1024 ** 2, "result_date_stamp": float(datetime.fromtimestamp(result_path.stat().st_mtime).strftime("%Y%m%d.%H%M%S")), "saved_sets": len(time_all), "wave_start_total_s": params["t_dyn0"], "last_wave_relative_s": wave_time[-1], "candidate_start_wave_s": start, "candidate_end_wave_s": stop, "candidate_steady_confirmed": 0, "candidate_complete_cycles": nc, "mid_node_id": midpoint, "mid_cable_station_distance_m": cable_distance.min(), "pipe_nodes": node_count, "pipe_elements": beam_count, "type3_elements": int((cables[:,1]==3).sum()), "type4_elements": int((cables[:,1]==4).sum()), **params, "wave_label": wave_id}
    metadata.update({k:p[k] for k in ("CA","RHO_STEEL","TPER","DTDIV","TSTART","D0","Q_BUOY_STATIC")})
    metadata["force_convention"]=p["PHASE"]
    write("case_meta", metadata.items(), ["key", "value"])
    mid = values[:, midpoint_index * 9:midpoint_index * 9 + 5]
    write("mid_history", np.column_stack([total_time, wave_time, mid, windows[1].astype(int)]), ["t_total_s", "t_wave_s", "UY_m", "UZ_m", "ROTX_rad", "AY_m_s2", "AZ_m_s2", "in_window2"])
    roles = np.zeros((len(cables), 2), dtype=int)
    worst_rows = []
    for win, stats in enumerate(statistics, 1):
        for kind in (3, 4):
            cable_indices = np.flatnonzero(info[cable_offset:, 2] == kind)
            for criterion in (1, 2, 3):
                score = stats["max"][cable_offset + cable_indices]
                if criterion == 2:
                    score = -stats["min"][cable_offset + cable_indices]
                elif criterion == 3:
                    score = 2 * stats["half"][cable_offset + cable_indices]
                cable_index = int(cable_indices[np.argmax(score)])
                row_index = cable_offset + cable_index
                roles[cable_index, win - 1] += 2 ** criterion
                value = stats["min"][row_index] if criterion == 2 else stats["max"][row_index]
                event = stats["tmin"][row_index] if criterion == 2 else stats["tmax"][row_index]
                if criterion == 3:
                    value, event = 2 * stats["half"][row_index], -1
                worst_rows.append([win, kind, criterion, info[row_index, 1], info[row_index, 4], info[row_index, 6], value, event])
        roles[mid_cables, win - 1] += 1
    write("worst_cables", worst_rows, ["window", "type", "criterion", "element_id", "x_m", "z_m", "value", "t_wave_s"])
    cable_history = []
    selected = np.flatnonzero(roles.sum(axis=1) > 0)
    for sample in range(samples):
        for cable_index in selected:
            for win in range(2):
                if roles[cable_index, win]:
                    row = info[cable_offset + cable_index]
                    cable_history.append([total_time[sample], wave_time[sample], row[2], row[1], win + 1, roles[cable_index, win], int(windows[win][sample]), values[sample, cable_offset + cable_index]])
    write("cable_history", cable_history, ["t_total_s", "t_wave_s", "type", "element_id", "window", "role", "in_window", "tension_N"])
    entity_rows = info[np.isin(info[:, 3], [1, 11, 14])][:, [0, 1, 2, 7, 4, 5, 6]]
    write("entity_map", entity_rows, ["kind", "entity_id", "type", "end", "x_m", "y_m", "z_m"])
    write("static_reference", np.column_stack([pipe_nodes, nodes[:, 1], baseline]), ["node_id", "x_m", "UY0_m", "UZ0_m", "ROTX0_rad"])
    envelope_header = ["window", "metric", "entity_id", "type", "end", "x_m", "min", "max", "tmin_wave_s", "tmax_wave_s"]
    for kind, filename in [(1, "displacement_envelope"), (2, "bending_envelope"), (3, "cable_envelope")]:
        records = []
        for win, stats in enumerate(statistics, 1):
            for row_index in np.flatnonzero(info[:, 0] == kind):
                row = info[row_index]
                records.append([win, LABELS[int(row[3])], row[1], row[2], row[7], row[4], stats["min"][row_index], stats["max"][row_index], stats["tmin"][row_index], stats["tmax"][row_index]])
        write(filename, records, envelope_header)
    station_rows = []
    for win, stats in enumerate(statistics, 1):
        visited = []
        for cable_index, row in enumerate(info[cable_offset:]):
            if any(kind == row[2] and abs(x - row[4]) <= tolerance for kind, x in visited):
                continue
            visited.append((row[2], row[4]))
            candidates = np.flatnonzero((info[cable_offset:, 2] == row[2]) & (abs(info[cable_offset:, 4] - row[4]) <= tolerance)) + cable_offset
            low = candidates[np.argmin(stats["min"][candidates])]
            high = candidates[np.argmax(stats["max"][candidates])]
            station_rows.append([win, row[2], row[4], stats["min"][low], stats["max"][high], info[low, 1], info[high, 1], stats["tmin"][low], stats["tmax"][high]])
    write("cable_station_envelope", station_rows, ["window", "type", "x_m", "min", "max", "min_element", "max_element", "tmin_wave_s", "tmax_wave_s"])
    response_rows = []
    for win, stats in enumerate(statistics, 1):
        for row_index, row in enumerate(info):
            response_rows.append([win, LABELS[int(row[3])], row[1], row[2], row[7], row[4], stats["half"][row_index], stats["mean"][row_index], stats["rms"][row_index]])
    write("response_statistics", response_rows, ["window", "metric", "entity_id", "type", "end", "x_m", "half_amplitude", "mean", "rms"])
    summary = [[0, "CASE", 0, "TEXT", case, 0, 0, -1, -1], [0, "WAVE", 0, "TEXT", wave_id, 0, 0, -1, -1]]
    summary.extend([0, key, 0, "PARAM", value, 0, 0, -1, -1] for key, value in params.items())
    groups = [(metric, 1) for metric in list(range(1, 10)) + [11, 12, 13]] + [(14, 3), (14, 4)]
    for win in (1, 2):
        times = wave_time[windows[win - 1]]
        summary.extend([[win, "START_S", 0, "WINDOW", times[0], 0, 0, -1, -1], [win, "END_S", 0, "WINDOW", times[-1], 0, 0, -1, -1]])
    for win, stats in enumerate(statistics, 1):
        for metric, kind in groups:
            candidates = np.flatnonzero((info[:, 3] == metric) & (info[:, 2] == kind))
            absmax = np.maximum(abs(stats["min"]), abs(stats["max"]))
            abs_event = np.where(abs(stats["max"]) > abs(stats["min"]), stats["tmax"], stats["tmin"])
            selectors = [("MIN", stats["min"], -stats["min"], stats["tmin"]), ("MAX", stats["max"], stats["max"], stats["tmax"]), ("ABSMAX", absmax, absmax, abs_event), ("HALFAMP", stats["half"], stats["half"], None), ("RANGE", 2 * stats["half"], 2 * stats["half"], None), ("MEANABS", abs(stats["mean"]), abs(stats["mean"]), None), ("RMS", stats["rms"], stats["rms"], None)]
            for name, field, score, event in selectors:
                row_index = candidates[np.argmax(score[candidates])]
                row = info[row_index]
                summary.append([win, LABELS[metric], kind, name, field[row_index], row[1], row[7], row[4], -1 if event is None else event[row_index]])
    write("scheme_summary", summary, ["window", "metric", "type", "stat", "value", "entity_id", "end", "x_m", "t_wave_s"])
    cycle_rows = []
    for cycle in range(nc):
        low, high = start + cycle * params["Twave"], start + (cycle + 1) * params["Twave"]
        mask = (wave_time >= low - tolerance) & (wave_time <= high + tolerance)
        times, motion = wave_time[mask], mid[mask]
        mean = np.trapezoid(motion, times, axis=0) / (times[-1] - times[0])
        for metric in range(5):
            cycle_rows.append([cycle + 1, LABELS[metric + 1], low, high, (times[-1] - times[0]) / params["Twave"], motion[:, metric].min(), motion[:, metric].max(), np.ptp(motion[:, metric]) / 2, mean[metric]])
    write("mid_cycle_check", cycle_rows, ["cycle", "metric", "start_wave_s", "end_wave_s", "coverage", "min", "max", "half_amplitude", "mean"])
    write("run_status", [("extraction_complete", 1), ("solver_convergence_verified", 0), ("mesh_time_independence_verified", 0), ("full_samples", samples), ("candidate_samples", int(windows[1].sum())), ("selected_cable_elements", len(selected))], ["key", "value"])
    return paper_tables(output/"paper",wave_id,p,data,midpoint_index,tolerance)
