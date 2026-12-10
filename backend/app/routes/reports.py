from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.utils.timeutils import utc_now
from app.utils.ids import next_id
from fastapi import Body
from fastapi.responses import Response
import csv
import io

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def reports(
    current_user: dict[str, Any] = Depends(require_permission("reports:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    items = [dict(doc, id=str(doc["_id"])) for doc in db["reports"].find({}).sort("generated_at", -1).limit(100)]
    for item in items:
        item.pop("_id", None)
    return {"items": items, "total": len(items)}


@router.post("")
def generate_report(
    payload: dict[str, Any] = Body(...),
    current_user: dict[str, Any] = Depends(require_permission("reports:generate")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    report_type = payload.get("report_type") or "DAILY_TRANSACTION_SUMMARY"
    docs = list(db["transactions"].find({}))
    failed = [doc for doc in docs if doc.get("transaction_status") == "FAILED"]
    failed_value = round(sum(float(doc.get("transaction_amount") or 0) for doc in failed), 2)
    report_id = next_id(db, "RPT")
    doc = {
        "report_id": report_id,
        "report_type": report_type,
        "title": str(payload.get("title") or report_type.replace("_", " ").title()),
        "generated_by": current_user["id"],
        "generated_by_name": current_user["full_name"],
        "date_range": payload.get("date_range") or {},
        "filters": payload.get("filters") or {},
        "data_sources_summary": {"synthetic_demo": sum(doc.get("data_source") == "synthetic_demo" for doc in docs), "imported": sum(doc.get("data_source") == "imported" for doc in docs), "simulator": sum(doc.get("data_source") == "simulator" for doc in docs)},
        "contains_simulated_data": any(doc.get("data_source") in {"synthetic_demo", "simulator"} for doc in docs),
        "payload": {
            "summary_kpis": [
                {"label": "Total Transactions", "value": len(docs)},
                {"label": "Failed Payments", "value": len(failed)},
                {"label": "Failed Payment Value", "value": failed_value},
            ],
            "key_findings": ["Failure value is calculated independently of fraud risk."],
            "recommended_actions": [{"action": "Suggested operational review", "evidence": "requires human review"}],
            "assumptions": [],
        },
        "status": "COMPLETED",
        "generated_at": utc_now(),
    }
    db["reports"].insert_one(doc)
    return dict(doc, id=str(doc.get("_id"))) if "_id" in doc else dict(doc)


@router.get("/{report_id}/export/csv")
def export_report(
    report_id: str,
    current_user: dict[str, Any] = Depends(require_permission("reports:read")),
    db: Database = Depends(get_db),
) -> Response:
    report = db["reports"].find_one({"report_id": report_id})
    if not report:
        from app.utils.errors import NotFoundError
        raise NotFoundError("Report not found.")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["# synthetic_or_simulated", report.get("contains_simulated_data")])
    writer.writerow(["metric", "value"])
    for kpi in report.get("payload", {}).get("summary_kpis", []):
        writer.writerow([kpi["label"], kpi["value"]])
    return Response(content=output.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{report_id}.csv"'})
