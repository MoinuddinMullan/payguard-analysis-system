"""Report generation (7 builders), CSV-injection-safe export, and ReportLab PDF export (§6.6, D-10)."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import get_settings
from app.schemas.enums import CaseStatus, DataSource, Disposition, ReportType
from app.services import analytics_service
from app.services.audit_service import log_audit
from app.services.settings_service import ensure_default_settings
from app.utils.csv_safe import sanitize_csv_cell
from app.utils.errors import NotFoundError, ValidationAppError
from app.utils.filters import CommonFilters, build_transaction_match
from app.utils.ids import next_id
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import parse_ist_date_bounds, to_iso_z, to_ist_display, utc_now

UTC = timezone.utc


def _resolve_report_filters(db: Database, date_range: dict[str, Any] | None, filters_in: dict[str, Any] | None, company_id: str | None = None) -> CommonFilters:
    settings_doc = ensure_default_settings(db)
    dr = date_range or {}
    flt = filters_in or {}
    range_key = str(dr.get("range") or settings_doc.get("display", {}).get("default_range", "30d")).lower()
    date_from = dr.get("from") or dr.get("date_from")
    date_to = dr.get("to") or dr.get("date_to")
    if date_from and isinstance(date_from, str) and "T" in date_from:
        date_from = date_from[:10]
    if date_to and isinstance(date_to, str) and "T" in date_to:
        date_to = date_to[:10]
    try:
        start_utc, end_utc, prev_start_utc, prev_end_utc = parse_ist_date_bounds(
            date_from,
            date_to,
            range_key="custom" if (date_from and date_to) else range_key,
        )
    except ValueError as exc:
        raise ValidationAppError(str(exc), [{"field": "date_range", "message": str(exc)}]) from exc

    pm = flt.get("payment_method")
    if isinstance(pm, str):
        pm = [pm] if pm.strip() else None
    st = flt.get("status")
    if isinstance(st, str):
        st = [st] if st.strip() else None

    return CommonFilters(
        range_key="custom" if (date_from and date_to) else range_key,
        date_from=date_from,
        date_to=date_to,
        start_utc=start_utc,
        end_utc=end_utc,
        prev_start_utc=prev_start_utc,
        prev_end_utc=prev_end_utc,
        payment_method=pm or None,
        status=st or None,
        merchant_id=flt.get("merchant_id") or None,
        merchant_category=flt.get("merchant_category") or None,
        provider=flt.get("provider") or None,
        state=flt.get("state") or None,
        risk_level=None,
        data_source=None,
        model=None,
        company_id=company_id,
    )


def _compute_common_findings(
    db: Database,
    docs: list[dict[str, Any]],
    settings_doc: dict[str, Any],
    company_id: str | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    rep_cfg = settings_doc.get("reports", {})
    retry_rate = float(rep_cfg.get("retry_recovery_rate", 0.30))
    rec_reasons = set(rep_cfg.get("recoverable_reasons") or ["NETWORK_ERROR", "TIMEOUT", "BANK_SERVER_ERROR"])

    failed_docs = [d for d in docs if d.get("transaction_status") == "FAILED"]
    failed_value = round(sum(float(d.get("transaction_amount") or 0.0) for d in failed_docs), 2)
    recoverable_base = round(
        sum(
            float(d.get("transaction_amount") or 0.0)
            for d in failed_docs
            if d.get("failure_reason") in rec_reasons
        ),
        2,
    )
    recoverable_scenario = round(recoverable_base * retry_rate, 2)

    txn_map = {d["transaction_id"]: d for d in docs if d.get("transaction_id")}
    alert_match: dict[str, Any] = {"status": {"$in": ["OPEN", "UNDER_REVIEW"]}}
    if company_id:
        alert_match["company_id"] = company_id
    open_alerts = list(db["fraud_alerts"].find(alert_match, {"transaction_id": 1}))
    alert_exposure = round(
        sum(
            float((txn_map.get(a["transaction_id"]) or {}).get("transaction_amount") or 0.0)
            for a in open_alerts
        ),
        2,
    )

    case_match: dict[str, Any] = {"disposition": Disposition.CONFIRMED_FRAUD.value}
    if company_id:
        case_match["company_id"] = company_id
    confirmed_cases = list(db["investigation_cases"].find(case_match, {"transaction_id": 1}))
    confirmed_ids = [c["transaction_id"] for c in confirmed_cases]
    confirmed_value = 0.0
    if confirmed_ids:
        txn_match: dict[str, Any] = {"transaction_id": {"$in": confirmed_ids}}
        if company_id:
            txn_match["company_id"] = company_id
        for t in db["transactions"].find(txn_match, {"transaction_amount": 1}):
            confirmed_value += float(t.get("transaction_amount") or 0.0)
    confirmed_value = round(confirmed_value, 2)

    findings = [
        {
            "title": "Failed-Payment Value",
            "value": failed_value,
            "formula": "Sum of transaction_amount where transaction_status = FAILED",
            "statement": f"Total failed payment volume is ₹{failed_value:,.2f} across {len(failed_docs):,} failed transactions.",
        },
        {
            "title": "Recoverable-Failure Scenario (Assumption)",
            "value": recoverable_scenario,
            "formula": f"Sum(FAILED amounts with reason in {sorted(rec_reasons)}) × {retry_rate:.0%}",
            "assumption": f"Assumes {retry_rate:.0%} retry recovery rate on transient technical failures (assumption, not a measurement).",
            "statement": (
                f"Estimated recoverable failure scenario is ₹{recoverable_scenario:,.2f} "
                f"(₹{recoverable_base:,.2f} transient-failure value × {retry_rate:.0%} assumed retry recovery)."
            ),
        },
        {
            "title": "Open Alert Exposure (Under Review)",
            "value": alert_exposure,
            "formula": "Sum of transaction_amount on OPEN / UNDER_REVIEW fraud_alerts in window",
            "statement": f"₹{alert_exposure:,.2f} across {len(open_alerts):,} open alerts is currently flagged for human review.",
        },
        {
            "title": "Analyst-Confirmed Fraud Value",
            "value": confirmed_value,
            "formula": "Sum of transaction_amount on investigation_cases with disposition = CONFIRMED_FRAUD",
            "statement": f"Analyst-confirmed fraud cases account for ₹{confirmed_value:,.2f} across {len(confirmed_cases):,} confirmed cases.",
        },
    ]
    assumptions = [
        f"Retry recovery scenario uses configured retry_recovery_rate={retry_rate:.0%} over {sorted(rec_reasons)} (assumption, not a measured outcome).",
        "Success and failure rates exclude PENDING and FLAGGED transactions.",
        "Fraud scores and alerts are risk indicators; confirmed fraud reflects human analyst dispositions only.",
    ]
    return findings, assumptions


def _build_report_payload(
    db: Database,
    *,
    report_type: str,
    filters: CommonFilters,
    current_user: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, int], bool]:
    settings_doc = ensure_default_settings(db)
    match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=False)
    docs = list(db["transactions"].find(match))

    sources_summary: dict[str, int] = {}
    for d in docs:
        src = str(d.get("data_source") or "unknown")
        sources_summary[src] = sources_summary.get(src, 0) + 1
    contains_sim = any(s in (DataSource.SYNTHETIC_DEMO.value, DataSource.SIMULATOR.value) for s in sources_summary)

    findings, assumptions = _compute_common_findings(db, docs, settings_doc, filters.company_id)

    # Insight-based recommended actions
    fail_data = analytics_service.get_failure_analytics(db, filters)
    recommended_actions = [
        {
            "action": ins["title"],
            "evidence": ins["statement"],
            "severity": ins["severity"],
            "label": "Suggested · requires human review",
        }
        for ins in fail_data.get("insights", [])
    ]
    if not recommended_actions:
        recommended_actions.append(
            {
                "action": "No anomalous operational spike rules fired in this window",
                "evidence": "All evaluated failure-rate rules remained below configured alert thresholds.",
                "severity": "INFO",
                "label": "Suggested · requires human review",
            }
        )

    summary_kpis: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []

    if report_type in (ReportType.DAILY_TRANSACTION_SUMMARY.value, ReportType.MONTHLY_PAYMENT_PERFORMANCE.value):
        ov = analytics_service.get_overview_analytics(db, filters, current_user)
        k = ov["kpis"]
        summary_kpis = [
            {"label": "Total Transactions", "value": k["total_transactions"]["value"]},
            {"label": "Successful Payments", "value": k["successful_payments"]["value"]},
            {"label": "Failed Payments", "value": k["failed_payments"]["value"]},
            {"label": "Success Rate (%)", "value": k["success_rate"]["value"]},
            {"label": "Total Transaction Value (INR)", "value": k["total_transaction_value"]["value"]},
            {"label": "Failed Payment Value (INR)", "value": k["failed_payment_value"]["value"]},
            {"label": "Potential Fraud Alerts", "value": k["potential_fraud_alerts"]["value"]},
        ]
        tables = [
            {
                "title": "Payment Method Performance",
                "columns": ["Method", "Volume", "Successful", "Failed", "Success Rate (%)", "Value (INR)"],
                "rows": [
                    [m["payment_method"], m["count"], m["successful"], m["failed"], m["success_rate"], m["value"]]
                    for m in ov["payment_method_performance"]
                ],
            },
            {
                "title": "Failure Reasons",
                "columns": ["Reason", "Count", "Share (%)", "Value (INR)"],
                "rows": [[r["reason"], r["count"], r["pct"], r["value"]] for r in ov["failure_reasons"]],
            },
        ]
    elif report_type == ReportType.PAYMENT_FAILURE_ANALYSIS.value:
        fk = fail_data["kpis"]
        summary_kpis = [
            {"label": "Total Failed Payments", "value": fk["total_failed"]["value"]},
            {"label": "Failure Rate (%)", "value": fk["failure_rate"]["value"]},
            {"label": "Estimated Failed Value (INR)", "value": fk["estimated_failed_value"]["value"]},
            {"label": "Avg Daily Failures", "value": fk["avg_daily_failures"]},
        ]
        tables = [
            {
                "title": "Provider Performance",
                "columns": ["Provider", "Total", "Failed", "Failure Rate (%)", "Avg Latency (ms)"],
                "rows": [
                    [p["provider_name"], p["total"], p["failed"], p["failure_rate"], p["avg_latency_ms"]]
                    for p in fail_data["provider_performance"]
                ],
            },
            {
                "title": "Failure Reason Breakdown",
                "columns": ["Reason", "Count", "Share (%)", "Value (INR)"],
                "rows": [[r["reason"], r["count"], r["pct"], r["value"]] for r in fail_data["reason_breakdown"]],
            },
        ]
    elif report_type == ReportType.FRAUD_INVESTIGATION_SUMMARY.value:
        fr = analytics_service.get_fraud_analytics(db, filters)
        fk = fr["kpis"]
        summary_kpis = [
            {"label": "Flagged / Alerted Transactions", "value": fk["flagged_transactions"]["value"]},
            {"label": "High-Risk Transactions", "value": fk["high_risk_transactions"]["value"]},
            {"label": "Avg Risk Score", "value": fk["avg_risk_score"]},
            {"label": "Analyst-Confirmed Fraud Cases", "value": fk["confirmed_fraud_cases"]},
            {"label": "Pending Investigations", "value": fk["pending_investigations"]["value"]},
        ]
        cases_sample = list(db["investigation_cases"].find({}).sort("created_at", DESCENDING).limit(20))
        tables = [
            {
                "title": "Recent Investigation Cases",
                "columns": ["Case ID", "Transaction ID", "Priority", "Status", "Disposition"],
                "rows": [
                    [c.get("case_id"), c.get("transaction_id"), c.get("priority"), c.get("status"), c.get("disposition") or "—"]
                    for c in cases_sample
                ],
            }
        ]
    elif report_type == ReportType.MERCHANT_PERFORMANCE.value:
        ma = analytics_service.get_merchant_analytics(db, filters, page=1, page_size=25)
        mk = ma["kpis"]
        summary_kpis = [
            {"label": "Total Merchants", "value": mk["total_merchants"]},
            {"label": "Active Merchants", "value": mk["active_merchants"]},
            {"label": "Merchant Value (INR)", "value": mk["merchant_value"]},
            {"label": "Pooled Success Rate (%)", "value": mk["pooled_success_rate"]},
            {"label": "Elevated Failure Merchants", "value": mk["elevated_failure_merchants"]},
        ]
        tables = [
            {
                "title": "Merchant Directory (Top 25 by Volume)",
                "columns": ["Merchant ID", "Name", "Category", "Volume", "Success Rate (%)", "Fraud Alert Rate (%)", "Avg Ticket (INR)"],
                "rows": [
                    [m["merchant_id"], m["merchant_name"], m["merchant_category"], m["volume"], m["success_rate"], m["fraud_alert_rate"], m["avg_ticket"]]
                    for m in ma["directory"]["items"]
                ],
            }
        ]
    elif report_type == ReportType.CUSTOMER_BEHAVIOUR.value:
        ca = analytics_service.get_customer_analytics(db, filters, page=1, page_size=25)
        ck = ca["kpis"]
        summary_kpis = [
            {"label": "Active Customers", "value": ck["active_customers"]["value"]},
            {"label": "Repeated Failure Customers (7d)", "value": ck["repeated_failure_customers"]},
            {"label": "Unusual Behaviour Customers", "value": ck["unusual_behaviour_customers"]},
            {"label": "Avg Txns / Customer", "value": ck["avg_txns_per_customer"]},
            {"label": "Avg Ticket (INR)", "value": ck["avg_ticket"]},
        ]
        tables = [
            {
                "title": "Top Active Customers (Anonymized)",
                "columns": ["Customer ID", "Total TXNs", "Total Value (INR)", "Failed", "Devices", "Max Risk Score"],
                "rows": [
                    [c["customer_id"], c["total_txns"], c["total_value"], c["failed_count"], c["device_count"], c["max_risk_score"] if c["max_risk_score"] is not None else "—"]
                    for c in ca["customers"]["items"]
                ],
            }
        ]
    elif report_type == ReportType.ML_MODEL_EVALUATION.value:
        metrics = list(db["model_metrics"].find({}).sort("created_at", DESCENDING).limit(20))
        summary_kpis = [
            {"label": "Evaluated Model Runs", "value": len(metrics)},
            {"label": "Supervised Runs", "value": sum(1 for m in metrics if m.get("model_family") == "supervised")},
            {"label": "Anomaly Runs", "value": sum(1 for m in metrics if m.get("model_family") == "anomaly")},
        ]
        tables = [
            {
                "title": "Measured Model Evaluation Results",
                "columns": ["Model", "Family", "Version", "Precision", "Recall", "F1", "ROC-AUC", "PR-AUC"],
                "rows": [
                    [
                        m.get("model_name"),
                        m.get("model_family"),
                        m.get("model_version"),
                        m.get("precision"),
                        m.get("recall"),
                        m.get("f1_score"),
                        m.get("roc_auc"),
                        m.get("pr_auc"),
                    ]
                    for m in metrics
                ],
            }
        ]
    else:
        raise ValidationAppError(
            f"Unsupported report_type '{report_type}'.",
            [{"field": "report_type", "message": f"Allowed: {[r.value for r in ReportType]}"}],
        )

    payload = {
        "summary_kpis": summary_kpis,
        "key_findings": findings,
        "recommended_actions": recommended_actions,
        "assumptions": assumptions,
        "tables": tables,
    }
    return payload, sources_summary, contains_sim


def _render_csv_report(report_doc: dict[str, Any]) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    dr = report_doc.get("date_range") or {}
    writer.writerow(["# PayGuard Report", sanitize_csv_cell(report_doc.get("title"))])
    writer.writerow(["# report_id", sanitize_csv_cell(report_doc.get("report_id"))])
    writer.writerow(["# report_type", sanitize_csv_cell(report_doc.get("report_type"))])
    writer.writerow(["# generated_at_utc", sanitize_csv_cell(to_iso_z(report_doc.get("generated_at")))])
    writer.writerow(["# generated_at_ist", sanitize_csv_cell(to_ist_display(report_doc.get("generated_at")))])
    writer.writerow(["# date_range", sanitize_csv_cell(f"{dr.get('from')} to {dr.get('to')}")])
    writer.writerow(["# data_sources", sanitize_csv_cell(str(report_doc.get("data_sources_summary")))])
    writer.writerow(["# contains_simulated_data", sanitize_csv_cell(str(report_doc.get("contains_simulated_data")))])
    if report_doc.get("contains_simulated_data"):
        writer.writerow(["# NOTICE", "Includes synthetic/simulated demo data — not real production bank/gateway metrics."])
    writer.writerow([])

    payload = report_doc.get("payload") or {}
    writer.writerow(["Summary KPIs"])
    writer.writerow(["Metric", "Value"])
    for kpi in payload.get("summary_kpis", []):
        writer.writerow([sanitize_csv_cell(kpi.get("label")), sanitize_csv_cell(kpi.get("value"))])
    writer.writerow([])

    writer.writerow(["Key Findings & Financial Impact"])
    writer.writerow(["Title", "Value", "Statement", "Formula", "Assumption"])
    for f in payload.get("key_findings", []):
        writer.writerow([
            sanitize_csv_cell(f.get("title")),
            sanitize_csv_cell(f.get("value")),
            sanitize_csv_cell(f.get("statement")),
            sanitize_csv_cell(f.get("formula")),
            sanitize_csv_cell(f.get("assumption") or ""),
        ])
    writer.writerow([])

    for tbl in payload.get("tables", []):
        writer.writerow([sanitize_csv_cell(tbl.get("title"))])
        writer.writerow([sanitize_csv_cell(c) for c in tbl.get("columns", [])])
        for r in tbl.get("rows", []):
            writer.writerow([sanitize_csv_cell(cell) for cell in r])
        writer.writerow([])

    return output.getvalue()


def _render_pdf_report(report_doc: dict[str, Any], out_path: Path) -> bytes:
    buf = io.BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("PgTitle", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#243B3A"))
    h2_style = ParagraphStyle("PgH2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#243B3A"), spaceBefore=10)
    body_style = ParagraphStyle("PgBody", parent=styles["BodyText"], fontSize=9.5, leading=13, textColor=colors.HexColor("#34413F"))
    banner_style = ParagraphStyle(
        "PgBanner",
        parent=styles["BodyText"],
        fontSize=9,
        textColor=colors.HexColor("#735320"),
        backColor=colors.HexColor("#F8F1E3"),
        borderPadding=6,
    )

    story: list[Any] = []
    story.append(Paragraph(f"PayGuard — {report_doc.get('title')}", title_style))
    gen_ist = to_ist_display(report_doc.get("generated_at")) or ""
    dr = report_doc.get("date_range") or {}
    story.append(
        Paragraph(
            f"Report ID: {report_doc.get('report_id')} | Generated: {gen_ist} | By: {report_doc.get('generated_by_name')}<br/>"
            f"Range: {dr.get('from')} to {dr.get('to')} | Sources: {report_doc.get('data_sources_summary')}",
            body_style,
        )
    )
    story.append(Spacer(1, 6))

    if report_doc.get("contains_simulated_data"):
        story.append(
            Paragraph(
                "DEMO / SIMULATED DATA NOTICE: This report contains synthetic or simulated PayGuard data and does not represent real bank, UPI, or gateway operations.",
                banner_style,
            )
        )
        story.append(Spacer(1, 8))

    payload = report_doc.get("payload") or {}
    story.append(Paragraph("KPI Summary", h2_style))
    kpi_rows = [["Metric", "Value"]] + [
        [str(k.get("label")), str(k.get("value") if k.get("value") is not None else "—")]
        for k in payload.get("summary_kpis", [])
    ]
    kpi_tbl = Table(kpi_rows, colWidths=[110 * mm, 60 * mm])
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243B3A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5EAE5")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(kpi_tbl)

    story.append(Paragraph("Key Findings & Financial Impact", h2_style))
    for f in payload.get("key_findings", []):
        story.append(Paragraph(f"<b>{f.get('title')}:</b> {f.get('statement')}", body_style))
        if f.get("assumption"):
            story.append(Paragraph(f"<i>Assumption: {f.get('assumption')}</i>", body_style))
        story.append(Spacer(1, 3))

    story.append(Paragraph("Recommended Operational Actions", h2_style))
    for idx, act in enumerate(payload.get("recommended_actions", []), start=1):
        story.append(
            Paragraph(
                f"{idx}. <b>{act.get('action')}</b> ({act.get('label')}) — {act.get('evidence')}",
                body_style,
            )
        )

    for tbl in payload.get("tables", []):
        rows = tbl.get("rows") or []
        if not rows:
            continue
        story.append(Paragraph(str(tbl.get("title")), h2_style))
        data = [tbl.get("columns", [])] + [[str(c if c is not None else "—")[:36] for c in r] for r in rows[:15]]
        t = Table(data)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F9FAF8")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#34413F")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5EAE5")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t)

    def _footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#5B6762"))
        canvas.drawString(18 * mm, 12 * mm, "Fraud scores are risk indicators, not proof.")
        canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=20 * mm)
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    pdf_bytes = buf.getvalue()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(pdf_bytes)
    return pdf_bytes


def generate_report(
    db: Database,
    *,
    company_id: str | None = None,
    report_type: str,
    title: str | None,
    date_range: dict[str, Any] | None,
    filters_in: dict[str, Any] | None,
    current_user: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    if report_type not in {r.value for r in ReportType}:
        raise ValidationAppError(
            f"Unsupported report_type '{report_type}'.",
            [{"field": "report_type", "message": f"Allowed: {[r.value for r in ReportType]}"}],
        )

    filters = _resolve_report_filters(db, date_range, filters_in, company_id)
    payload, sources_summary, contains_sim = _build_report_payload(
        db,
        report_type=report_type,
        filters=filters,
        current_user=current_user,
    )

    report_id = next_id(db, "RPT")
    now = utc_now()
    report_doc = {
        "company_id": company_id,
        "report_id": report_id,
        "report_type": report_type,
        "title": (title or report_type.replace("_", " ").title()).strip(),
        "generated_by": current_user["id"],
        "generated_by_name": current_user["full_name"],
        "date_range": {
            "from": to_iso_z(filters.start_utc),
            "to": to_iso_z(filters.end_utc),
            "range": filters.range_key,
        },
        "filters": filters.to_scope_dict().get("filters", {}),
        "data_sources_summary": sources_summary,
        "contains_simulated_data": contains_sim,
        "payload": payload,
        "file_references": None,
        "status": "COMPLETED",
        "error": None,
        "generated_at": now,
    }

    settings = get_settings()
    rep_dir = settings.upload_dir_path / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    csv_rel = f"reports/{uuid.uuid4().hex}.csv"
    pdf_rel = f"reports/{uuid.uuid4().hex}.pdf"
    (settings.upload_dir_path / csv_rel).write_text(_render_csv_report(report_doc), encoding="utf-8")
    _render_pdf_report(report_doc, settings.upload_dir_path / pdf_rel)
    report_doc["file_references"] = {"csv": csv_rel, "pdf": pdf_rel}

    res = db["reports"].insert_one(report_doc)
    report_doc["_id"] = res.inserted_id
    log_audit(
        db,
        actor=current_user,
        action="report.generated",
        entity_type="report",
        entity_id=report_id,
        after_summary={"report_type": report_type, "contains_simulated_data": contains_sim},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    out = serialize_doc(report_doc)
    assert out is not None
    return out


def list_reports(db: Database, *, page: int = 1, page_size: int = 25, company_id: str | None = None) -> dict[str, Any]:
    match = {"company_id": company_id} if company_id else {}
    total = int(db["reports"].count_documents(match))
    docs = db["reports"].find(match).sort("generated_at", DESCENDING).skip((page - 1) * page_size).limit(page_size)
    return paginated_response([serialize_doc(d) for d in docs], page, page_size, total)


def get_report(db: Database, report_id: str, *, company_id: str | None = None) -> dict[str, Any]:
    match: dict[str, Any] = {"report_id": report_id}
    if company_id:
        match["company_id"] = company_id
    doc = db["reports"].find_one(match)
    if not doc:
        raise NotFoundError("Report not found.")
    out = serialize_doc(doc)
    assert out is not None
    return out


def download_report_bytes(
    db: Database,
    *,
    company_id: str | None = None,
    report_id: str,
    fmt: str,
    current_user: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> tuple[bytes, str, str]:
    fmt_clean = fmt.strip().lower()
    if fmt_clean not in ("csv", "pdf"):
        raise ValidationAppError("format must be 'csv' or 'pdf'.", [{"field": "format", "message": "Allowed: csv, pdf"}])
    match: dict[str, Any] = {"report_id": report_id}
    if company_id:
        match["company_id"] = company_id
    doc = db["reports"].find_one(match)
    if not doc:
        raise NotFoundError("Report not found.")

    settings = get_settings()
    refs = doc.get("file_references") or {}
    rel = refs.get(fmt_clean)
    if rel and (settings.upload_dir_path / rel).exists():
        content = (settings.upload_dir_path / rel).read_bytes()
    else:
        if fmt_clean == "csv":
            content = _render_csv_report(doc).encode("utf-8")
        else:
            tmp_path = settings.upload_dir_path / "reports" / f"{uuid.uuid4().hex}.pdf"
            content = _render_pdf_report(doc, tmp_path)

    log_audit(
        db,
        actor=current_user,
        action="report.exported",
        entity_type="report",
        entity_id=report_id,
        after_summary={"format": fmt_clean},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    media_type = "text/csv" if fmt_clean == "csv" else "application/pdf"
    filename = f"{report_id}.{fmt_clean}"
    return content, media_type, filename
