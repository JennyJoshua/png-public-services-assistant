"""Read-only trend analysis of automated source-governance records."""
from __future__ import annotations
import asyncio, json, os, re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any
from psycopg.rows import dict_row
from app.source_store import close_source_store, get_source_pool

WINDOW_DAYS = 90
LIMIT = 5000
QUERIES = (
"""select id,status,started_at from private.source_refresh_runs where started_at >= now()-interval '90 days' order by started_at desc limit 5000""",
"""select r.source_key,x.outcome,x.created_at,x.error_code from private.source_refresh_results x join private.source_registry r on r.id=x.source_id where x.created_at >= now()-interval '90 days' order by x.created_at desc limit 5000""",
"""select r.source_key,e.category,e.severity,e.status,e.attempt_count,e.first_seen_at,e.resolved_at from private.source_exceptions e join private.source_registry r on r.id=e.source_id where e.first_seen_at >= now()-interval '90 days' or e.status in ('open','retrying') order by e.last_seen_at desc limit 5000""",
"""select r.source_key,d.action,d.decided_at,d.reasons,d.assessment_input from private.source_assessment_decisions d join private.source_registry r on r.id=d.source_id where d.decided_at >= now()-interval '90 days' order by d.decided_at desc limit 5000"""
)

def _dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo is not None and value.utcoffset() is not None else None
    if isinstance(value, str):
        try:
            parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
            return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
        except ValueError: return None
    return None

def _safe(value: Any) -> str:
    text=str(value or "unknown").strip().lower()
    if "://" in text or "?" in text or "@" in text: return "omitted"
    return re.sub(r"[^a-z0-9_.:-]+","_",text)[:80] or "unknown"

def analyse_governance_trends(*, runs: list[dict], results: list[dict], exceptions: list[dict], decisions: list[dict], now: datetime) -> dict:
    if not now.tzinfo or now.utcoffset() is None: raise ValueError("now must be timezone-aware")
    cutoff=now.astimezone(timezone.utc)-timedelta(days=WINDOW_DAYS)
    outcomes=Counter(); per_source=defaultdict(Counter); reasons=Counter()
    open_categories=Counter(); open_sources=defaultdict(Counter); aged=[]; recovered=0; conflicts=Counter(); actions=Counter()
    for row in results:
        stamp=_dt(row.get("created_at"))
        if stamp is None or stamp < cutoff: continue
        source=_safe(row.get("source_key")); outcome=_safe(row.get("outcome"))
        outcomes[outcome]+=1; per_source[source][outcome]+=1
        if outcome in {"fetch_failed","processing_failed"}: reasons[_safe(row.get("error_code"))]+=1
    for row in exceptions:
        status=_safe(row.get("status")); category=_safe(row.get("category")); source=_safe(row.get("source_key"))
        resolved=_dt(row.get("resolved_at")); first=_dt(row.get("first_seen_at"))
        if status=="resolved" and resolved and resolved>=cutoff: recovered+=1
        if status in {"open","retrying"}:
            open_categories[category]+=1; open_sources[source][category]+=1
            age=(now.astimezone(timezone.utc)-first).days if first else None
            if age is not None and age>=7:
                aged.append({"source_key":source,"category":category,"severity":_safe(row.get("severity")),"age_days":age,"attempt_count":max(0,int(row.get("attempt_count") or 0))})
    for row in decisions:
        stamp=_dt(row.get("decided_at"))
        if stamp is None or stamp<cutoff: continue
        action=_safe(row.get("action")); actions[action]+=1
        if action in {"hold","exclude"}:
            audit=row.get("assessment_input") if isinstance(row.get("assessment_input"),dict) else {}
            rs=row.get("reasons") if isinstance(row.get("reasons"),list) else []
            if audit.get("cross_document_conflicts") or any("conflict" in str(x).lower() for x in rs):
                conflicts[_safe(row.get("source_key"))]+=1
    recurring=[{"source_key":s,"failure_count":c["fetch_failed"]+c["processing_failed"]} for s,c in sorted(per_source.items()) if c["fetch_failed"]+c["processing_failed"]>=2]
    repeated=[{"source_key":s,"hold_or_exclude_count":c["held"]+c["excluded"]} for s,c in sorted(per_source.items()) if c["held"]+c["excluded"]>=2]
    return {"window_days":WINDOW_DAYS,"run_count":len(runs),"outcome_counts":dict(sorted(outcomes.items())),"decision_counts":dict(sorted(actions.items())),"recovered_exception_count":recovered,"open_exception_counts":dict(sorted(open_categories.items())),"recurring_failures":recurring,"repeated_holds_or_exclusions":repeated,"repeated_conflicts":[{"source_key":s,"conflict_decision_count":n} for s,n in sorted(conflicts.items()) if n>=2],"persistent_exception_sources":[{"source_key":s,"open_exception_count":sum(c.values())} for s,c in sorted(open_sources.items()) if sum(c.values())>=2],"failure_reason_counts":dict(sorted(reasons.items())),"aged_open_exceptions":sorted(aged,key=lambda x:(-x["age_days"],x["source_key"]))}

def build_governance_intelligence_report(data: dict) -> str:
    lines=["## Automated source-governance intelligence","",f"- **Analysis window:** {int(data.get('window_days',90))} days",f"- **Refresh runs analysed:** {int(data.get('run_count',0))}",f"- **Exceptions recovered:** {int(data.get('recovered_exception_count',0))}","","### Refresh outcomes","","| Outcome | Count |","|---|---:|"]
    for key,value in sorted(data.get("outcome_counts",{}).items()): lines.append(f"| `{_safe(key)}` | {int(value)} |")
    for heading,key,metric in [("Recurring failures","recurring_failures","failure_count"),("Repeated holds or exclusions","repeated_holds_or_exclusions","hold_or_exclude_count"),("Repeated conflict decisions","repeated_conflicts","conflict_decision_count"),("Sources with multiple open exceptions","persistent_exception_sources","open_exception_count")]:
        lines += ["",f"### {heading}"]
        items=data.get(key,[])
        lines += ([f"- `{_safe(x.get('source_key'))}`: {int(x.get(metric,0))}" for x in items] if items else ["- None detected in the available window"])
    lines += ["","### Long-running open exceptions","","| Source | Category | Severity | Age (days) | Attempts |","|---|---|---|---:|---:|"]
    aged=data.get("aged_open_exceptions",[])
    if aged:
        for x in aged: lines.append(f"| `{_safe(x.get('source_key'))}` | `{_safe(x.get('category'))}` | `{_safe(x.get('severity'))}` | {int(x.get('age_days',0))} | {int(x.get('attempt_count',0))} |")
    else: lines.append("| — | — | — | — | — |")
    lines += ["","Read-only diagnostics only. No source approval, activation, exclusion, status change, exception mutation, active-version change, or live retrieval change. Records are limited to the most recent 90 days and bounded samples.",""]
    return "\n".join(lines)

async def run_governance_intelligence_monitor() -> dict:
    pool=await get_source_pool()
    try:
        streams=[]
        async with pool.connection(timeout=10) as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                for query in QUERIES:
                    await cur.execute(query); streams.append(await cur.fetchall())
        summary=analyse_governance_trends(runs=streams[0],results=streams[1],exceptions=streams[2],decisions=streams[3],now=datetime.now(timezone.utc))
        report=build_governance_intelligence_report(summary)
        path=os.getenv("GITHUB_STEP_SUMMARY")
        if path:
            with open(path,"a",encoding="utf-8") as handle: handle.write(report)
        return {"summary":summary,"report":report}
    finally: await close_source_store()

async def _main():
    result=await run_governance_intelligence_monitor()
    print(json.dumps(result["summary"],sort_keys=True))
if __name__=="__main__": asyncio.run(_main())
