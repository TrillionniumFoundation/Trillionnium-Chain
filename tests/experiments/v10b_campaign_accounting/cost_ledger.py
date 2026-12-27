"""Cross-reader invariants and timing evidence for each independent reset phase."""
from fractions import Fraction
from hashlib import sha256
import json
from reconcile import require

S=10**9
D=30*S
OFFSETS=[S,5*S,9*S]


def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def phase(a,b):
    g=a["fixed_schedule_completion"]
    z=b["business"]
    hist=b["history"]
    submit=z["request_attempts"]["submit"]
    fetch=z["request_attempts"]["history"]
    require(a["fixed_pressure_window_ns"]==D==z["window_ns"] and
            a["actual_parent_phase_wall_ns"]==b["phase_process_wall_ns"]and
            a["whole_parent_phase_cpu_ns"]==b["phase_process_cpu_ns"],"same clocks")
    require(a["mode"]==b["mode"] and
            a["original_submissions_retained"]==submit["attempts"] and
            a["original_history_calls_retained"]==fetch["attempts"] and
            a["original_claimed_confirmation_rounds"]==z["native_confirmed_rounds"] and
            a["unique_validated_transaction_ids"]==z["independently_checked_confirmed_transaction_ids"],
            "business identities")
    require(a["planned_rounds"]==z["scheduled_confirmation_rounds"]==len(g["outcomes"])==3
            and a["observed_rounds"]==z["observed_confirmation_rounds"]==len(z["rounds"])
            and a["unobserved_rounds"]==z["unobserved_scheduled_rounds"],"all slots")
    tx=[]
    accepted=[]
    times=[]
    n=a["observed_rounds"]
    for i,r in enumerate(g["outcomes"]):
        tx.append(r["transaction"])
        require(r["round"]==i and r["scheduled_ns"]==OFFSETS[i],"schedule")
        if i>=n:
            require(r["state"]=="unobserved"and r["started_ns"]is r["ended_ns"]is None,"unobserved")
            continue
        p=z["rounds"][i]
        require(all(p[k]==r[k]for k in ("transaction","scheduled_ns","round","started_ns",
                    "ended_ns","start_delay_ns")) and
                p["round_wall_ns"]==r["ended_ns"]-r["started_ns"] and
                p["scheduled_to_terminal_ns"]==r["round_end_from_schedule_ns"],"same attempt")
        ok=r["state"]=="validated"
        require(ok==p["native_confirmed_inside_pressure_window"]==p["independent_confirmation_fields_verified"]
                and r["state"]in ("validated","unknown"),"confirmation")
        if ok:
            require(r["ended_ns"]<=D,"deadline")
            accepted.append(tx[-1])
        times.append([r["started_ns"],r["ended_ns"],r["state"]])
    hits=len(set(accepted))
    require(len(set(tx))==3 and hits==len(accepted)==g["on_time_validated_rounds"]
            ==z["observed_unique_confirmed_transactions"]==a["unique_validated_business_observed"]
            and sorted(accepted)==sorted(a["unique_validated_transaction_ids"]),"validated count")
    clock=a["observed_validated_business_per_actual_second"]
    require(Fraction(clock["numerator"],clock["denominator"])==Fraction(hits*S,a["actual_parent_phase_wall_ns"])
            and abs(z["observed_confirmed_tps"]-hits/30)<1e-14 and
            a["validated_goodput_per_second"]is None and
            not a["finite_phase_criteria_met"]and g["all_planned_confirmation_p95_ns"]is None,
            "incomplete denominator")
    records=hist["records"]
    check,=[q for q in hist["host_checks"]if q["phase"]=="checkpoint"]
    raw=[next(v for v in x["native_snapshot"]["host_checks"]if v["phase"]=="checkpoint")for x in records]
    require(sum(v["calls_started"]for v in raw)==check["calls_started"]and
            sum(v["thread_cpu_ns"]for v in raw)==check["thread_cpu_ns"]["sum_all_observed"]
            and len(records)==hist["retained_imports"]==hist["imports_with_native_snapshot"]
            and sum(v["caller_thread_cpu_ns"]for v in records)==hist["caller_thread_cpu_ns"]["sum_all_observed"],
            "scoped cost observations")
    require(not b["fixed_parent"]["context"]["independent_administration"]and
            not b["fixed_parent"]["context"]["wan_qualified"]and
            b["physical_network_bytes"]is b["complete_pipeline_cpu_ns"]is None,"limits")
    return dict(mode=a["mode"],identity=tx,times=times,
                submit=[submit["attempts"],submit["acknowledged_on_time"]],
                history=[fetch["attempts"],fetch["acknowledged_on_time"]],
                import_count=len(records),import_cpu=hist["caller_thread_cpu_ns"]["sum_all_observed"],
                check_count=check["calls_started"],check_cpu=check["thread_cpu_ns"]["sum_all_observed"],
                service_cpu_us=b["fixed_parent"]["counter_deltas"]["cpu_usage_usec"],
                cpu=b["phase_process_cpu_ns"],setup=b["setup_process_cpu_ns"],
                wall=b["phase_process_wall_ns"],receiver_records=b["receiver"]["retained_records"])


def assemble(run,counts,primary,details):
    require(not primary["retained_binary_bytes_verified"]and primary["qualification"]=="HOLD_NO_GO"
            and not primary["original_campaign_complete_success"]and
            primary["planned_attempts"]==len(primary["runs"])==3,"historical only")
    output=[]
    for i,(u,c)in enumerate(zip(primary["runs"],details,strict=True),1):
        require(u["report_sha256"]==c["input"]["report_sha256"]and u["number"]==i and
                u["original_process_returncode"]==101 and
                not c["original_finite_experiment_criteria_met"] and
                u["honest_preparation_cpu_ns"]==c["preparation_process_cpu_ns"],"attempt")
        rows=[phase(a,b)for a,b in zip(u["phases"],c["phases"],strict=True)]
        require([z["mode"]for z in rows]==["baseline","from-zero","late-product"],"modes")
        output.append(dict(report=u["report_sha256"],reader=digest(c),phases=rows,
                           wall=u["actual_complete_attempt_wall_ns"],exit=u["original_process_returncode"]))
    return dict(run=run,source=primary["measured_head"],tree=primary["measured_tree"],
                manifest=primary["artifact_manifest_sha256"],counts=counts,reader=digest(primary),
                attempts=output,qualification="HOLD_NO_GO")
