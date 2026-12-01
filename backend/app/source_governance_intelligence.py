"""Read-only trend and risk prioritisation for source-governance records."""
from __future__ import annotations
import asyncio, json, os, re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any
from psycopg.rows import dict_row
from app.source_store import close_source_store, get_source_pool
from app.source_monitoring_health import write_step_outputs
WINDOW_DAYS=90
QUERIES=(
"""select count(*) over() as total_matching_count, id,status,started_at from private.source_refresh_runs where started_at >= now()-interval '90 days' order by started_at desc limit 5000""",
"""select count(*) over() as total_matching_count, r.source_key,r.source_class,r.status as registry_status,x.outcome,x.created_at,x.error_code from private.source_refresh_results x join private.source_registry r on r.id=x.source_id where x.created_at >= now()-interval '90 days' order by x.created_at desc limit 5000""",
"""select count(*) over() as total_matching_count, r.source_key,r.source_class,r.status as registry_status,e.category,e.severity,e.status as exception_status,e.attempt_count,e.first_seen_at,e.last_seen_at,e.resolved_at,e.details from private.source_exceptions e join private.source_registry r on r.id=e.source_id where e.first_seen_at >= now()-interval '90 days' or e.status in ('open','retrying') order by e.last_seen_at desc limit 5000""",
"""select count(*) over() as total_matching_count, r.source_key,r.source_class,r.status as registry_status,d.action,d.decided_at,d.reasons,d.assessment_input from private.source_assessment_decisions d join private.source_registry r on r.id=d.source_id where d.decided_at >= now()-interval '90 days' order by d.decided_at desc limit 5000"""
)
def _dt(value:Any)->datetime|None:
    if isinstance(value,datetime): return value.astimezone(timezone.utc) if value.tzinfo is not None and value.utcoffset() is not None else None
    if isinstance(value,str):
        try:
            parsed=datetime.fromisoformat(value.replace("Z","+00:00")); return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
        except ValueError:return None
    return None
def _safe(value:Any)->str:
    text=str(value or "unknown").strip().lower()
    if "://" in text or "?" in text or "@" in text:return "omitted"
    return re.sub(r"[^a-z0-9_.:-]+","_",text)[:80] or "unknown"
def _risk_level(score:int)->str:
    if score>=70:return "high"
    if score>=40:return "elevated"
    if score>=15:return "watch"
    return "low"
def prioritise_source_risks(*,source_metrics:dict[str,dict],now:datetime)->list[dict[str,Any]]:
    """Score investigation priority; exposure proxies are not legal judgements."""
    if now.tzinfo is None or now.utcoffset() is None:raise ValueError("now must be timezone-aware")
    authority={"approved_authoritative":20,"recognised_institutional":12,"general_web":5,"unverified_unsafe":0}
    severity={"critical":25,"warning":15,"info":5,"unknown":0}
    priorities=[]
    for source,m in source_metrics.items():
        factors=[]; score=0; cls=_safe(m.get("source_class")); status=_safe(m.get("registry_status"))
        points=authority.get(cls,0)
        if points:score+=points;factors.append(f"source_class_{cls}+{points}")
        if status=="active":score+=10;factors.append("active_source_exposure+10")
        count=max(0,int(m.get("open_exception_count",0))); sev=_safe(m.get("max_open_severity"))
        if count:
            points=10+min(15,max(0,count-1)*5);score+=points;factors.append(f"open_exceptions_{count}+{points}")
            points=severity.get(sev,0)
            if points:score+=points;factors.append(f"severity_{sev}+{points}")
        age=max(0,int(m.get("oldest_open_age_days") or 0))
        if age>=30:score+=20;factors.append("open_30_days_or_more+20")
        elif age>=14:score+=12;factors.append("open_14_days_or_more+12")
        elif age>=7:score+=6;factors.append("open_7_days_or_more+6")
        attempts=max(0,int(m.get("max_attempt_count",0)))
        if attempts>=5:score+=15;factors.append("five_or_more_attempts+15")
        elif attempts>=3:score+=10;factors.append("three_or_more_attempts+10")
        elif attempts>=2:score+=5;factors.append("two_or_more_attempts+5")
        failures=max(0,int(m.get("failure_count",0)))
        if failures>=5:score+=15;factors.append("five_or_more_fetch_failures+15")
        elif failures>=2:score+=8;factors.append("recurring_fetch_failures+8")
        holds=max(0,int(m.get("hold_or_exclude_count",0)))
        if holds>=2:score+=8;factors.append("repeated_holds_or_exclusions+8")
        conflicts=max(0,int(m.get("conflict_decision_count",0)))
        if conflicts>=2:score+=8;factors.append("repeated_conflict_decisions+8")
        priorities.append({"source_key":_safe(source),"priority":_risk_level(score),"score":score,"source_class":cls,"registry_status":status,"open_exception_count":count,"max_open_severity":sev,"oldest_open_age_days":age,"max_attempt_count":attempts,"failure_count":failures,"hold_or_exclude_count":holds,"conflict_decision_count":conflicts,"factors":factors})
    return sorted(priorities,key=lambda x:(-x["score"],x["source_key"]))

def build_remediation_recommendations(*,source_metrics:dict[str,dict],risk_priorities:list[dict])->list[dict[str,Any]]:
    """Return safe, deterministic next-step guidance; never execute remediation."""
    recommendations=[]
    for priority in risk_priorities:
        metrics=source_metrics.get(priority["source_key"], {})
        categories=metrics.get("open_exception_categories", {})
        reasons=metrics.get("open_exception_reason_codes", {})
        actions=[]
        if categories.get("fetch_failed"):
            transient=any(code.startswith(("transient_http_", "transient_network_", "transient_fetch_")) for code in reasons)
            permanent=any(code.startswith(("permanent_http_", "permanent_content_")) for code in reasons)
            if transient:
                actions.append("retry_when_existing_schedule_is_due")
            elif permanent:
                actions.append("retain_exception_and_recheck_on_existing_monthly_schedule")
            else:
                actions.append("follow_existing_fetch_retry_policy")
        if categories.get("assessment_hold") or categories.get("assessment_excluded"):
            actions.append("preserve_assessment_hold_and_reassess_with_existing_evidence_gates")
        if categories.get("assessment_hold") and any("conflict" in code for code in reasons):
            actions.append("keep_conflict_blocked_until_official_documents_resolve_it")
        if not actions:
            actions.append("continue_existing_scheduled_revalidation")
        recommendations.append({"source_key":priority["source_key"],"priority":priority["priority"],"score":priority["score"],"open_exception_count":priority["open_exception_count"],"actions":actions,"automatic_state_change":False})
    return recommendations

def assess_governance_data_integrity(*,runs:list[dict],results:list[dict],exceptions:list[dict],decisions:list[dict])->dict[str,Any]:
    streams={'runs':runs,'results':results,'exceptions':exceptions,'decisions':decisions}
    required={'runs':('id','status','started_at','total_matching_count'),'results':('source_key','outcome','created_at','total_matching_count'),'exceptions':('source_key','category','severity','exception_status','first_seen_at','attempt_count','total_matching_count'),'decisions':('source_key','action','decided_at','total_matching_count')}
    sampled={}; totals={}; missing={}; flags=[]
    for name,rows in streams.items():
        sampled[name]=len(rows); totals[name]=max((max(0,int(row.get('total_matching_count') or 0)) for row in rows),default=0)
        absent=sorted({field for row in rows for field in required[name] if field not in row or row.get(field) is None})
        if absent: missing[name]=absent; flags.append({'code':'required_metadata_missing','stream':name,'fields':absent})
        if totals[name]>sampled[name]: flags.append({'code':'sample_truncated','stream':name,'sampled':sampled[name],'total':totals[name]})
        time_fields={'runs':('started_at',),'results':('created_at',),'exceptions':('first_seen_at','last_seen_at'),'decisions':('decided_at',)}[name]
        for index,row in enumerate(rows):
            for field in time_fields:
                if row.get(field) is not None and _dt(row.get(field)) is None: flags.append({'code':'invalid_timestamp','stream':name,'row':index,'field':field})
            if name=='exceptions':
                status=_safe(row.get('exception_status',row.get('status'))); resolved=row.get('resolved_at'); attempts=row.get('attempt_count')
                if status=='resolved' and resolved is None: flags.append({'code':'resolved_exception_missing_resolved_at','stream':name,'row':index})
                if status in {'open','retrying'} and resolved is not None: flags.append({'code':'open_exception_has_resolved_at','stream':name,'row':index})
                try:
                    if attempts is not None and int(attempts)<0: flags.append({'code':'negative_exception_attempt_count','stream':name,'row':index})
                except (TypeError,ValueError): flags.append({'code':'invalid_exception_attempt_count','stream':name,'row':index})
    return {'status':'degraded' if flags else 'healthy','sampled_record_counts':sampled,'total_matching_counts':totals,'missing_metadata_fields':missing,'flags':flags}

def analyse_governance_trends(*,runs:list[dict],results:list[dict],exceptions:list[dict],decisions:list[dict],now:datetime)->dict:
    if not now.tzinfo or now.utcoffset() is None:raise ValueError("now must be timezone-aware")
    cutoff=now.astimezone(timezone.utc)-timedelta(days=WINDOW_DAYS)
    outcomes=Counter();per_source=defaultdict(Counter);reasons=Counter();open_categories=Counter();open_sources=defaultdict(Counter);aged=[];recovered=0;conflicts=Counter();actions=Counter()
    metrics=defaultdict(lambda:{"source_class":"unknown","registry_status":"unknown","open_exception_count":0,"max_open_severity":"unknown","oldest_open_age_days":0,"max_attempt_count":0,"failure_count":0,"hold_or_exclude_count":0,"conflict_decision_count":0})
    def identity(source,row):
        if row.get("source_class"):metrics[source]["source_class"]=_safe(row["source_class"])
        if row.get("registry_status"):metrics[source]["registry_status"]=_safe(row["registry_status"])
    for row in results:
        stamp=_dt(row.get("created_at"))
        if stamp is None or stamp<cutoff:continue
        source=_safe(row.get("source_key"));identity(source,row);outcome=_safe(row.get("outcome"))
        outcomes[outcome]+=1;per_source[source][outcome]+=1
        if outcome in {"fetch_failed","processing_failed"}:reasons[_safe(row.get("error_code"))]+=1;metrics[source]["failure_count"]+=1
    severity_rank={"info":1,"warning":2,"critical":3}
    for row in exceptions:
        source=_safe(row.get("source_key"));identity(source,row);status=_safe(row.get("exception_status",row.get("status")));category=_safe(row.get("category"))
        resolved=_dt(row.get("resolved_at"));first=_dt(row.get("first_seen_at"))
        if status=="resolved" and resolved and resolved>=cutoff:recovered+=1
        if status in {"open","retrying"}:
            open_categories[category]+=1;open_sources[source][category]+=1;m=metrics[source];m["open_exception_count"]+=1
            sev=_safe(row.get("severity"))
            if severity_rank.get(sev,0)>severity_rank.get(m["max_open_severity"],0):m["max_open_severity"]=sev
            attempts=max(0,int(row.get("attempt_count") or 0));m["max_attempt_count"]=max(m["max_attempt_count"],attempts)
            categories=m.setdefault("open_exception_categories", {})
            categories[category]=categories.get(category, 0)+1
            details=row.get("details") if isinstance(row.get("details"),dict) else {}
            reason_values=[details.get("reason_code")] + (details.get("reasons", []) if isinstance(details.get("reasons"), list) else [])
            codes=m.setdefault("open_exception_reason_codes", {})
            for raw_reason in reason_values:
                reason=_safe(raw_reason)
                if reason != "unknown":
                    codes[reason]=codes.get(reason, 0)+1
            age=(now.astimezone(timezone.utc)-first).days if first else None
            if age is not None:
                m["oldest_open_age_days"]=max(m["oldest_open_age_days"],max(0,age))
                if age>=7:aged.append({"source_key":source,"category":category,"severity":sev,"age_days":age,"attempt_count":attempts})
    for row in decisions:
        stamp=_dt(row.get("decided_at"))
        if stamp is None or stamp<cutoff:continue
        source=_safe(row.get("source_key"));identity(source,row);action=_safe(row.get("action"));actions[action]+=1
        if action in {"hold","exclude"}:
            metrics[source]["hold_or_exclude_count"]+=1
            audit=row.get("assessment_input") if isinstance(row.get("assessment_input"),dict) else {};rs=row.get("reasons") if isinstance(row.get("reasons"),list) else []
            if audit.get("cross_document_conflicts") or any("conflict" in str(x).lower() for x in rs):conflicts[source]+=1;metrics[source]["conflict_decision_count"]+=1
    recurring=[{"source_key":s,"failure_count":c["fetch_failed"]+c["processing_failed"]} for s,c in sorted(per_source.items()) if c["fetch_failed"]+c["processing_failed"]>=2]
    repeated=[{"source_key":s,"hold_or_exclude_count":c["held"]+c["excluded"]} for s,c in sorted(per_source.items()) if c["held"]+c["excluded"]>=2]
    return {"window_days":WINDOW_DAYS,"run_count":len(runs),"data_integrity":assess_governance_data_integrity(runs=runs,results=results,exceptions=exceptions,decisions=decisions),"outcome_counts":dict(sorted(outcomes.items())),"decision_counts":dict(sorted(actions.items())),"recovered_exception_count":recovered,"open_exception_counts":dict(sorted(open_categories.items())),"recurring_failures":recurring,"repeated_holds_or_exclusions":repeated,"repeated_conflicts":[{"source_key":s,"conflict_decision_count":n} for s,n in sorted(conflicts.items()) if n>=2],"persistent_exception_sources":[{"source_key":s,"open_exception_count":sum(c.values())} for s,c in sorted(open_sources.items()) if sum(c.values())>=2],"failure_reason_counts":dict(sorted(reasons.items())),"aged_open_exceptions":sorted(aged,key=lambda x:(-x["age_days"],x["source_key"])),"risk_priorities":prioritise_source_risks(source_metrics=dict(metrics),now=now),"remediation_recommendations":build_remediation_recommendations(source_metrics=dict(metrics),risk_priorities=prioritise_source_risks(source_metrics=dict(metrics),now=now))}
def build_governance_intelligence_report(data:dict)->str:
    lines=["## Automated source-governance intelligence","",f"- **Analysis window:** {int(data.get('window_days',90))} days",f"- **Refresh runs analysed:** {int(data.get('run_count',0))}",f"- **Exceptions recovered:** {int(data.get('recovered_exception_count',0))}","","### Refresh outcomes","","| Outcome | Count |","|---|---:|"]
    integrity=data.get('data_integrity',{})
    lines += ['', '### Monitoring data integrity', '', '- **Integrity status:** `{}`'.format(_safe(integrity.get('status','unknown')))]
    for name in ('runs','results','exceptions','decisions'):
        sampled=int(integrity.get('sampled_record_counts',{}).get(name,0)); total=int(integrity.get('total_matching_counts',{}).get(name,0))
        lines.append('- **{}:** {} sampled / {} matching records'.format(name,sampled,total))
    flags=integrity.get('flags',[])
    if flags:
        for flag in flags[:50]: lines.append('- `{}` in `{}`'.format(_safe(flag.get('code')),_safe(flag.get('stream'))))
    else: lines.append('- No truncation or metadata inconsistencies detected in the retrieved samples.')
    for key,value in sorted(data.get("outcome_counts",{}).items()):lines.append(f"| `{_safe(key)}` | {int(value)} |")
    lines+=["","### Source risk priorities","","Scores are diagnostic investigation priorities, not legal or source-approval judgements.","","| Priority | Score | Source key | Main signals |","|---|---:|---|---|"]
    priorities=data.get("risk_priorities",[])
    if priorities:
        for x in priorities[:25]:
            factors=", ".join(_safe(v) for v in x.get("factors",[])) or "no elevated signals";lines.append(f"| **{_safe(x.get('priority'))}** | {int(x.get('score',0))} | `{_safe(x.get('source_key'))}` | {factors} |")
    else:lines.append("| low | 0 | — | No source risk signals available |")
    for heading,key,metric in [("Recurring failures","recurring_failures","failure_count"),("Repeated holds or exclusions","repeated_holds_or_exclusions","hold_or_exclude_count"),("Repeated conflict decisions","repeated_conflicts","conflict_decision_count"),("Sources with multiple open exceptions","persistent_exception_sources","open_exception_count")]:
        lines+=["",f"### {heading}"];items=data.get(key,[]);lines+=([f"- `{_safe(x.get('source_key'))}`: {int(x.get(metric,0))}" for x in items] if items else ["- None detected in the available window"])

    lines+=["","### Safe remediation recommendations","","Recommendations are guidance only. Existing retry schedules and assessment gates remain in force; no state change is performed.","","| Priority | Source key | Recommended next step | Automatic state change |","|---|---|---|---|"]
    recommendations=data.get("remediation_recommendations",[])
    if recommendations:
        for item in recommendations[:25]: lines.append("| {} | `{}` | {} | no |".format(_safe(item.get("priority")),_safe(item.get("source_key")),_safe(";".join(item.get("actions",[])))))
    else: lines.append("| low | — | Continue existing scheduled revalidation | no |")
    lines+=["","### Long-running open exceptions","","| Source | Category | Severity | Age (days) | Attempts |","|---|---|---|---:|---:|"]
    aged=data.get("aged_open_exceptions",[])
    if aged:
        for x in aged:lines.append(f"| `{_safe(x.get('source_key'))}` | `{_safe(x.get('category'))}` | `{_safe(x.get('severity'))}` | {int(x.get('age_days',0))} | {int(x.get('attempt_count',0))} |")
    else:lines.append("| — | — | — | — | — |")
    lines+=["","Risk scores use persisted metadata only. Active status and source class are exposure proxies; they do not establish service criticality, legal validity, or factual correctness. The report is read-only and does not approve, activate, exclude, deactivate, or change retrieval eligibility. Records are limited to the most recent 90 days and bounded samples. A degraded integrity status means the report may be incomplete or internally inconsistent and must not be treated as a complete governance picture.",""]
    return "\n".join(lines)
async def run_governance_intelligence_monitor()->dict:
    pool=await get_source_pool()
    try:
        streams=[]
        async with pool.connection(timeout=10) as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                for query in QUERIES:await cur.execute(query);streams.append(await cur.fetchall())
        summary=analyse_governance_trends(runs=streams[0],results=streams[1],exceptions=streams[2],decisions=streams[3],now=datetime.now(timezone.utc));report=build_governance_intelligence_report(summary)
        priorities=summary.get("risk_priorities",[])
        write_step_outputs({"governance_integrity_status": summary.get("data_integrity",{}).get("status","unknown"), "governance_high_priority_count": sum(1 for item in priorities if item.get("priority")=="high"), "governance_elevated_priority_count": sum(1 for item in priorities if item.get("priority")=="elevated"), "governance_watch_priority_count": sum(1 for item in priorities if item.get("priority")=="watch")})
        path=os.getenv("GITHUB_STEP_SUMMARY")
        if path:
            with open(path,"a",encoding="utf-8") as handle:handle.write(report)
        return {"summary":summary,"report":report}
    finally:await close_source_store()
async def _main():
    result=await run_governance_intelligence_monitor();print(json.dumps(result["summary"],sort_keys=True))
if __name__=="__main__":asyncio.run(_main())
