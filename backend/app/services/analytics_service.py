"""Server-side MongoDB aggregation analytics for Overview, Failures, Customers, Merchants, and Fraud (§6.5)."""

from __future__ import annotations

import random
import re
import statistics
from datetime import datetime, timedelta
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database

from app.schemas.enums import CaseStatus, DataSource, Disposition, RiskLevel, TransactionStatus
from app.security.permissions import has_permission
from app.services.insights_service import compute_failure_insights
from app.services.settings_service import ensure_default_settings
from app.utils.errors import NotFoundError
from app.utils.filters import CommonFilters, build_transaction_match
from app.utils.pagination import paginated_response, parse_sort
from app.utils.serialization import serialize_doc
from app.utils.timeutils import IST, ensure_utc, ist_now, to_iso_z, utc_now


def _kpi(current: float | int | None, previous: float | int | None) -> dict[str, Any]:
    if current is None:
        return {"value": None, "previous": previous, "delta_pct": None}
    if previous is None or previous == 0:
        return {"value": current, "previous": previous, "delta_pct": None}
    delta = round(((float(current) - float(previous)) / float(previous)) * 100.0, 2)
    return {"value": current, "previous": previous, "delta_pct": delta}


def _scope_payload(db: Database, filters: CommonFilters, match: dict[str, Any]) -> dict[str, Any]:
    sources = sorted([str(s) for s in db["transactions"].distinct("data_source", match) if s])
    scope = filters.to_scope_dict()
    scope["data_sources_present"] = sources
    scope["contains_simulated_data"] = any(
        s in (DataSource.SYNTHETIC_DEMO.value, DataSource.SIMULATOR.value) for s in sources
    )
    scope["rate_formula_note"] = "Success and failure rates exclude PENDING and FLAGGED transactions."
    return scope


def _combine_match(*parts: dict[str, Any]) -> dict[str, Any]:
    non_empty = [p for p in parts if p]
    if not non_empty:
        return {}
    if len(non_empty) == 1:
        return non_empty[0]
    return {"$and": non_empty}


def _summarize_window(db: Database, match: dict[str, Any]) -> dict[str, Any]:
    pipeline = [
        {"$match": match},
        {
            "$group": {
                "_id": "$transaction_status",
                "count": {"$sum": 1},
                "amount": {"$sum": "$transaction_amount"},
            }
        },
    ]
    rows = list(db["transactions"].aggregate(pipeline))
    counts = {s.value: 0 for s in TransactionStatus}
    amounts = {s.value: 0.0 for s in TransactionStatus}
    for row in rows:
        st = row.get("_id")
        if st in counts:
            counts[st] = int(row.get("count", 0))
            amounts[st] = float(row.get("amount", 0.0))

    total = sum(counts.values())
    total_val = round(sum(amounts.values()), 2)
    eligible = counts["SUCCESS"] + counts["FAILED"]
    success_rate = round(counts["SUCCESS"] / eligible * 100.0, 2) if eligible else None
    failure_rate = round(counts["FAILED"] / eligible * 100.0, 2) if eligible else None
    return {
        "total": total,
        "success": counts["SUCCESS"],
        "failed": counts["FAILED"],
        "pending": counts["PENDING"],
        "flagged": counts["FLAGGED"],
        "eligible": eligible,
        "success_rate": success_rate,
        "failure_rate": failure_rate,
        "total_value": total_val,
        "value_success": round(amounts["SUCCESS"], 2),
        "value_failed": round(amounts["FAILED"], 2),
    }


def _alert_count_in_window(db: Database, start_utc: datetime, end_utc: datetime, company_id: str | None = None) -> int:
    match: dict[str, Any] = {"created_at": {"$gte": start_utc, "$lte": end_utc}}
    if company_id:
        match["company_id"] = company_id
    return int(db["fraud_alerts"].count_documents(match))


def _risk_band_for_score(score: int | None, risk_cfg: dict[str, Any]) -> str:
    if score is None:
        return "UNSCORED"
    if score >= int(risk_cfg.get("critical_min", 90)):
        return RiskLevel.CRITICAL.value
    if score >= int(risk_cfg.get("high_min", 70)):
        return RiskLevel.HIGH.value
    if score >= int(risk_cfg.get("medium_min", 40)):
        return RiskLevel.MEDIUM.value
    return RiskLevel.LOW.value


def get_monthly_history(db: Database, *, company_id: str | None = None, year: int | None = None) -> dict[str, Any]:
    """Return IST-bucketed monthly history for one company or an admin scope."""
    txn_match: dict[str, Any] = {}
    if company_id:
        txn_match["company_id"] = company_id
    txns = list(db["transactions"].find(txn_match))
    selected_year = year or ist_now().year
    rows: list[dict[str, Any]] = []
    month_totals: dict[int, dict[str, Any]] = {}

    for txn in txns:
        dt = ensure_utc(txn.get("transaction_time") or utc_now()).astimezone(IST)
        month = dt.month
        if dt.year == selected_year:
            bucket = month_totals.setdefault(month, {"payments": 0, "success": 0, "failed": 0, "failed_value": 0.0, "flagged": 0})
            bucket["payments"] += 1
            status = txn.get("transaction_status")
            if status == TransactionStatus.SUCCESS.value:
                bucket["success"] += 1
            elif status == TransactionStatus.FAILED.value:
                bucket["failed"] += 1
                bucket["failed_value"] += float(txn.get("transaction_amount") or 0.0)
            elif status == TransactionStatus.FLAGGED.value:
                bucket["flagged"] += 1

    case_match: dict[str, Any] = {"disposition": Disposition.CONFIRMED_FRAUD.value}
    if company_id:
        case_match["company_id"] = company_id
    confirmed_txn_ids = [c.get("transaction_id") for c in db["investigation_cases"].find(case_match, {"transaction_id": 1})]
    confirmed_by_month: dict[int, int] = {}
    if confirmed_txn_ids:
        c_match: dict[str, Any] = {"transaction_id": {"$in": confirmed_txn_ids}}
        if company_id:
            c_match["company_id"] = company_id
        for txn in db["transactions"].find(c_match, {"transaction_time": 1}):
            dt = ensure_utc(txn.get("transaction_time") or utc_now()).astimezone(IST)
            if dt.year == selected_year:
                confirmed_by_month[dt.month] = confirmed_by_month.get(dt.month, 0) + 1

    for month in range(1, 13):
        bucket = month_totals.get(month, {"payments": 0, "success": 0, "failed": 0, "failed_value": 0.0, "flagged": 0})
        eligible = bucket["success"] + bucket["failed"]
        success_rate = round(bucket["success"] / eligible * 100.0, 2) if eligible else None
        rows.append({
            "month": f"{selected_year}-{month:02d}",
            "payments": bucket["payments"],
            "went_through": bucket["success"],
            "failed": bucket["failed"],
            "success_rate": success_rate,
            "failed_value": round(bucket["failed_value"], 2),
            "flagged_count": bucket["flagged"],
            "confirmed_fraud": confirmed_by_month.get(month, 0),
        })

    year_txns = [r for r in txns if ensure_utc(r.get("transaction_time") or utc_now()).astimezone(IST).year == selected_year]
    all_time_success = sum(1 for t in txns if t.get("transaction_status") == TransactionStatus.SUCCESS.value)
    all_time_failed = sum(1 for t in txns if t.get("transaction_status") == TransactionStatus.FAILED.value)
    all_time_eligible = all_time_success + all_time_failed
    ytd_success = sum(1 for t in year_txns if t.get("transaction_status") == TransactionStatus.SUCCESS.value)
    ytd_failed = sum(1 for t in year_txns if t.get("transaction_status") == TransactionStatus.FAILED.value)
    ytd_eligible = ytd_success + ytd_failed

    now_ist = ist_now()
    current_month = now_ist.month
    previous_month = current_month - 1 or 12
    this_row = month_totals.get(current_month, {"success": 0, "failed": 0})
    prev_row = month_totals.get(previous_month, {"success": 0, "failed": 0})
    this_eligible = this_row["success"] + this_row["failed"]
    prev_eligible = prev_row["success"] + prev_row["failed"]
    this_rate = round(this_row["success"] / this_eligible * 100.0, 2) if this_eligible else None
    prev_rate = round(prev_row["success"] / prev_eligible * 100.0, 2) if prev_eligible else None

    batch_match: dict[str, Any] = {"status": "COMPLETED"}
    if company_id:
        batch_match["company_id"] = company_id
    uploads_by_month: dict[str, int] = {}
    for batch in db["import_batches"].find(batch_match, {"period_from": 1, "started_at": 1}):
        dt = batch.get("period_from") or batch.get("started_at")
        if dt:
            ist_dt = ensure_utc(dt).astimezone(IST)
            key = f"{ist_dt.year}-{ist_dt.month:02d}"
            uploads_by_month[key] = uploads_by_month.get(key, 0) + 1

    missing_months = [r["month"] for r in rows if r["payments"] == 0]
    return {
        "year": selected_year,
        "months": rows,
        "year_to_date": {
            "payments": len(year_txns),
            "went_through": ytd_success,
            "failed": ytd_failed,
            "success_rate": round(ytd_success / ytd_eligible * 100.0, 2) if ytd_eligible else None,
        },
        "all_time": {
            "payments": len(txns),
            "went_through": all_time_success,
            "failed": all_time_failed,
            "success_rate": round(all_time_success / all_time_eligible * 100.0, 2) if all_time_eligible else None,
        },
        "previous_month_comparison": {
            "current_success_rate": this_rate,
            "previous_success_rate": prev_rate,
            "delta_percentage_points": round(this_rate - prev_rate, 2) if this_rate is not None and prev_rate is not None else None,
        },
        "uploads_by_month": uploads_by_month,
        "missing_months": missing_months,
    }


def get_overview_analytics(db: Database, filters: CommonFilters, current_user: dict[str, Any]) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    risk_cfg = settings_doc.get("risk", {})
    curr_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=False)
    prev_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=True)

    curr = _summarize_window(db, curr_match)
    prev = _summarize_window(db, prev_match)
    curr_alerts = _alert_count_in_window(db, filters.start_utc, filters.end_utc, filters.company_id)
    prev_alerts = _alert_count_in_window(db, filters.prev_start_utc, filters.prev_end_utc, filters.company_id)

    # Volume over time (IST)
    fmt = "%Y-%m-%d %H:00" if filters.range_key == "today" else "%Y-%m-%d"
    vol_pipeline = [
        {"$match": curr_match},
        {
            "$group": {
                "_id": {
                    "bucket": {"$dateToString": {"format": fmt, "date": "$transaction_time", "timezone": "Asia/Kolkata"}},
                    "status": "$transaction_status",
                },
                "count": {"$sum": 1},
                "value": {"$sum": "$transaction_amount"},
            }
        },
        {"$sort": {"_id.bucket": 1}},
    ]
    vol_map: dict[str, dict[str, Any]] = {}
    for row in db["transactions"].aggregate(vol_pipeline):
        b = row["_id"]["bucket"]
        st = row["_id"]["status"]
        entry = vol_map.setdefault(b, {"bucket": b, "successful": 0, "failed": 0, "pending": 0, "flagged": 0, "total": 0, "value": 0.0})
        cnt = int(row.get("count", 0))
        entry["total"] += cnt
        entry["value"] = round(entry["value"] + float(row.get("value", 0.0)), 2)
        if st == "SUCCESS":
            entry["successful"] += cnt
        elif st == "FAILED":
            entry["failed"] += cnt
        elif st == "PENDING":
            entry["pending"] += cnt
        elif st == "FLAGGED":
            entry["flagged"] += cnt
    volume_over_time = sorted(vol_map.values(), key=lambda x: x["bucket"])

    # Failure reasons
    fail_match = _combine_match(curr_match, {"transaction_status": "FAILED"})
    reason_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": fail_match},
                {"$group": {"_id": "$failure_reason", "count": {"$sum": 1}, "value": {"$sum": "$transaction_amount"}}},
                {"$sort": {"count": -1}},
            ]
        )
    )
    failure_reasons = [
        {
            "reason": r["_id"] or "Unspecified",
            "count": int(r["count"]),
            "pct": round(int(r["count"]) / curr["failed"] * 100.0, 2) if curr["failed"] else 0.0,
            "value": round(float(r.get("value", 0.0)), 2),
        }
        for r in reason_rows
    ]

    # Fraud risk distribution over scored transactions
    m_min = int(risk_cfg.get("medium_min", 40))
    h_min = int(risk_cfg.get("high_min", 70))
    c_min = int(risk_cfg.get("critical_min", 90))
    risk_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": {
                            "$cond": [
                                {"$eq": ["$latest_prediction.risk_score", None]},
                                "UNSCORED",
                                {
                                    "$cond": [
                                        {"$gte": ["$latest_prediction.risk_score", c_min]},
                                        "CRITICAL",
                                        {
                                            "$cond": [
                                                {"$gte": ["$latest_prediction.risk_score", h_min]},
                                                "HIGH",
                                                {
                                                    "$cond": [
                                                        {"$gte": ["$latest_prediction.risk_score", m_min]},
                                                        "MEDIUM",
                                                        "LOW",
                                                    ]
                                                },
                                            ]
                                        },
                                    ]
                                },
                            ]
                        },
                        "count": {"$sum": 1},
                    }
                },
            ]
        )
    )
    band_counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0, "UNSCORED": 0}
    for r in risk_rows:
        b = r["_id"] or "UNSCORED"
        if b in band_counts:
            band_counts[b] = int(r["count"])
    scored_count = sum(band_counts[k] for k in ("LOW", "MEDIUM", "HIGH", "CRITICAL"))
    fraud_risk_distribution = {
        "scored_count": scored_count,
        "unscored_count": band_counts["UNSCORED"],
        "bands": [
            {
                "level": lvl,
                "count": band_counts[lvl],
                "pct": round(band_counts[lvl] / scored_count * 100.0, 2) if scored_count else 0.0,
            }
            for lvl in ("LOW", "MEDIUM", "HIGH", "CRITICAL")
        ],
    }

    # Payment method performance
    method_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": "$payment_method",
                        "total": {"$sum": 1},
                        "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "value": {"$sum": "$transaction_amount"},
                    }
                },
                {"$sort": {"total": -1}},
            ]
        )
    )
    payment_method_performance = []
    for m in method_rows:
        elig = int(m["successful"]) + int(m["failed"])
        payment_method_performance.append(
            {
                "payment_method": m["_id"],
                "count": int(m["total"]),
                "successful": int(m["successful"]),
                "failed": int(m["failed"]),
                "success_rate": round(int(m["successful"]) / elig * 100.0, 2) if elig else None,
                "failure_rate": round(int(m["failed"]) / elig * 100.0, 2) if elig else None,
                "value": round(float(m.get("value", 0.0)), 2),
            }
        )

    # Failed hotspots (method x provider, and method x 2h IST band)
    hotspot_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": {"method": "$payment_method", "provider": "$provider_name"},
                        "eligible": {
                            "$sum": {
                                "$cond": [
                                    {"$in": ["$transaction_status", ["SUCCESS", "FAILED"]]},
                                    1,
                                    0,
                                ]
                            }
                        },
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                    }
                },
            ]
        )
    )
    min_hotspot_vol = max(5, min(20, curr["total"] // 100))
    hotspots: list[dict[str, Any]] = []
    for h in hotspot_rows:
        elig = int(h["eligible"])
        if elig < min_hotspot_vol:
            continue
        fail_r = round(int(h["failed"]) / elig * 100.0, 2)
        if fail_r > 0:
            hotspots.append(
                {
                    "label": f"{h['_id'].get('method')} · {h['_id'].get('provider') or 'Unspecified'}",
                    "payment_method": h["_id"].get("method"),
                    "provider": h["_id"].get("provider"),
                    "failed": int(h["failed"]),
                    "total": elig,
                    "failure_rate": fail_r,
                }
            )
    hotspots.sort(key=lambda x: (-x["failure_rate"], -x["failed"]))

    # Top-performing merchants (min volume guarded)
    merch_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": "$merchant_id",
                        "merchant_name": {"$first": "$merchant_name"},
                        "merchant_category": {"$first": "$merchant_category"},
                        "total": {"$sum": 1},
                        "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "value": {"$sum": "$transaction_amount"},
                    }
                },
            ]
        )
    )
    min_merch_vol = max(5, min(30, curr["total"] // 100))
    top_merchants = []
    for mr in merch_rows:
        elig = int(mr["successful"]) + int(mr["failed"])
        if not mr["_id"] or elig < min_merch_vol:
            continue
        top_merchants.append(
            {
                "merchant_id": mr["_id"],
                "merchant_name": mr["merchant_name"],
                "merchant_category": mr["merchant_category"],
                "volume": int(mr["total"]),
                "success_rate": round(int(mr["successful"]) / elig * 100.0, 2) if elig else None,
                "value": round(float(mr.get("value", 0.0)), 2),
            }
        )
    top_merchants.sort(key=lambda x: (-(x["success_rate"] or 0.0), -x["volume"]))

    # Permission-trimmed sections (§6.5.1)
    recent_transactions = None
    if has_permission(current_user, "transactions:read"):
        recent_transactions = [
            serialize_doc(d)
            for d in db["transactions"].find(curr_match).sort("transaction_time", DESCENDING).limit(5)
        ]

    latest_alerts = None
    if has_permission(current_user, "fraud:read"):
        latest_alerts = [
            serialize_doc(d)
            for d in db["fraud_alerts"]
            .find({"created_at": {"$gte": filters.start_utc, "$lte": filters.end_utc}})
            .sort("created_at", DESCENDING)
            .limit(3)
        ]

    return {
        "scope": _scope_payload(db, filters, curr_match),
        "kpis": {
            "total_transactions": _kpi(curr["total"], prev["total"]),
            "successful_payments": _kpi(curr["success"], prev["success"]),
            "failed_payments": _kpi(curr["failed"], prev["failed"]),
            "pending_payments": curr["pending"],
            "flagged_payments": curr["flagged"],
            "success_rate": _kpi(curr["success_rate"], prev["success_rate"]),
            "failure_rate": _kpi(curr["failure_rate"], prev["failure_rate"]),
            "total_transaction_value": {
                **_kpi(curr["total_value"], prev["total_value"]),
                "value_success": curr["value_success"],
                "value_failed": curr["value_failed"],
                "status_scope": "all_statuses",
            },
            "failed_payment_value": _kpi(curr["value_failed"], prev["value_failed"]),
            "potential_fraud_alerts": _kpi(curr_alerts, prev_alerts),
        },
        "kpi_targets": settings_doc.get("kpi_targets", {}),
        "volume_over_time": volume_over_time,
        "status_distribution": [
            {"status": st, "count": curr[st.lower()], "pct": round(curr[st.lower()] / curr["total"] * 100.0, 2) if curr["total"] else 0.0}
            for st in ("SUCCESS", "FAILED", "PENDING", "FLAGGED")
        ],
        "failure_reasons": failure_reasons,
        "fraud_risk_distribution": fraud_risk_distribution,
        "failed_hotspots": hotspots[:3],
        "payment_method_performance": payment_method_performance,
        "top_merchants": top_merchants[:3],
        "recent_transactions": recent_transactions,
        "latest_alerts": latest_alerts,
        "refreshed_at": to_iso_z(utc_now()),
    }


def get_failure_analytics(
    db: Database,
    filters: CommonFilters,
    *,
    failure_reason: str | None = None,
    heatmap_by: str = "hour",
) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    curr_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=False)
    prev_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=True)
    if failure_reason:
        if failure_reason == "Unspecified":
            curr_match = _combine_match(curr_match, {"failure_reason": None})
            prev_match = _combine_match(prev_match, {"failure_reason": None})
        else:
            curr_match = _combine_match(curr_match, {"failure_reason": failure_reason})
            prev_match = _combine_match(prev_match, {"failure_reason": failure_reason})

    curr = _summarize_window(db, curr_match)
    prev = _summarize_window(db, prev_match)
    rate_delta_pp = (
        round(curr["failure_rate"] - prev["failure_rate"], 2)
        if curr["failure_rate"] is not None and prev["failure_rate"] is not None
        else None
    )

    # Daily trend (IST)
    trend_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$transaction_time", "timezone": "Asia/Kolkata"}},
                        "total": {"$sum": 1},
                        "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "failed_value": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, "$transaction_amount", 0]}},
                    }
                },
                {"$sort": {"_id": 1}},
            ]
        )
    )
    trend: list[dict[str, Any]] = []
    for row in trend_rows:
        elig = int(row["successful"]) + int(row["failed"])
        rate = round(int(row["failed"]) / elig * 100.0, 2) if elig else None
        trend.append(
            {
                "date": row["_id"],
                "total": int(row["total"]),
                "eligible": elig,
                "failed": int(row["failed"]),
                "failure_rate": rate,
                "failed_value": round(float(row["failed_value"]), 2),
                "is_spike": False,
            }
        )
    valid_rates = [d["failure_rate"] for d in trend if d["eligible"] >= 20 and d["failure_rate"] is not None]
    if len(valid_rates) >= 3:
        mean_r = statistics.mean(valid_rates)
        stdev_r = statistics.pstdev(valid_rates)
        spike_cutoff = mean_r + 2.0 * stdev_r
        for d in trend:
            if d["eligible"] >= 20 and d["failure_rate"] is not None and stdev_r > 0 and d["failure_rate"] > spike_cutoff:
                d["is_spike"] = True

    days_count = max(1, len(trend))
    avg_daily_failures = round(curr["failed"] / days_count, 2) if curr["failed"] else 0.0
    peak_day = max(trend, key=lambda d: d["failed"]) if trend else None

    # Reason breakdown
    fail_match = _combine_match(curr_match, {"transaction_status": "FAILED"})
    reason_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": fail_match},
                {"$group": {"_id": "$failure_reason", "count": {"$sum": 1}, "value": {"$sum": "$transaction_amount"}}},
                {"$sort": {"count": -1}},
            ]
        )
    )
    reason_breakdown = [
        {
            "reason": r["_id"] or "Unspecified",
            "count": int(r["count"]),
            "pct": round(int(r["count"]) / curr["failed"] * 100.0, 2) if curr["failed"] else 0.0,
            "value": round(float(r.get("value", 0.0)), 2),
        }
        for r in reason_rows
    ]
    top_reason = reason_breakdown[0] if reason_breakdown else None

    # Provider performance
    prov_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": "$provider_name",
                        "total": {"$sum": 1},
                        "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "avg_latency": {"$avg": "$latency_ms"},
                    }
                },
                {"$sort": {"total": -1}},
            ]
        )
    )
    provider_performance = []
    for p in prov_rows:
        elig = int(p["successful"]) + int(p["failed"])
        provider_performance.append(
            {
                "provider_name": p["_id"] or "Unspecified",
                "total": int(p["total"]),
                "eligible": elig,
                "failed": int(p["failed"]),
                "failure_rate": round(int(p["failed"]) / elig * 100.0, 2) if elig else None,
                "avg_latency_ms": round(float(p["avg_latency"]), 1) if p.get("avg_latency") is not None else None,
            }
        )

    # Method & Category breakdown
    by_method = []
    for m in db["transactions"].aggregate(
        [
            {"$match": curr_match},
            {
                "$group": {
                    "_id": "$payment_method",
                    "total": {"$sum": 1},
                    "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                    "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                    "failed_value": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, "$transaction_amount", 0]}},
                }
            },
            {"$sort": {"failed": -1}},
        ]
    ):
        elig = int(m["successful"]) + int(m["failed"])
        by_method.append(
            {
                "payment_method": m["_id"],
                "total": int(m["total"]),
                "failed": int(m["failed"]),
                "failure_rate": round(int(m["failed"]) / elig * 100.0, 2) if elig else None,
                "failed_value": round(float(m["failed_value"]), 2),
            }
        )

    by_category = []
    category_baselines: dict[str, float] = {}
    for c in db["transactions"].aggregate(
        [
            {"$match": curr_match},
            {
                "$group": {
                    "_id": "$merchant_category",
                    "total": {"$sum": 1},
                    "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                    "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                    "failed_value": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, "$transaction_amount", 0]}},
                }
            },
            {"$sort": {"failed": -1}},
        ]
    ):
        elig = int(c["successful"]) + int(c["failed"])
        rate = round(int(c["failed"]) / elig * 100.0, 2) if elig else None
        if c["_id"] and rate is not None:
            category_baselines[c["_id"]] = rate
        by_category.append(
            {
                "merchant_category": c["_id"] or "Unspecified",
                "total": int(c["total"]),
                "failed": int(c["failed"]),
                "failure_rate": rate,
                "failed_value": round(float(c["failed_value"]), 2),
            }
        )

    # Top failed merchants + insights inputs
    merch_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": "$merchant_id",
                        "merchant_name": {"$first": "$merchant_name"},
                        "merchant_category": {"$first": "$merchant_category"},
                        "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "failed_value": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, "$transaction_amount", 0]}},
                    }
                },
                {"$sort": {"failed_value": -1}},
            ]
        )
    )
    merchant_stats = []
    for mr in merch_rows:
        elig = int(mr["successful"]) + int(mr["failed"])
        merchant_stats.append(
            {
                "merchant_id": mr["_id"],
                "merchant_name": mr["merchant_name"],
                "merchant_category": mr["merchant_category"],
                "eligible": elig,
                "failed": int(mr["failed"]),
                "failure_rate": round(int(mr["failed"]) / elig * 100.0, 2) if elig else None,
                "failed_value": round(float(mr["failed_value"]), 2),
            }
        )

    # Heatmap (IST 12 two-hour buckets)
    min_cell = int(settings_doc.get("heatmap", {}).get("min_cell_volume", 20))
    hm_docs = db["transactions"].find(
        curr_match,
        {"transaction_time": 1, "transaction_status": 1, "failure_reason": 1},
    )
    bucket_labels = [f"{h:02d}–{h+2:02d}" for h in range(0, 24, 2)]
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    hour_cells: dict[str, dict[str, int]] = {b: {"total": 0, "failed": 0, "eligible": 0} for b in bucket_labels}
    day_hour_cells: dict[tuple[str, str], dict[str, int]] = {}
    band_reason_counts: dict[tuple[str, str], int] = {}

    for d in hm_docs:
        dt = d.get("transaction_time")
        if not dt:
            continue
        ist_dt = ensure_utc(dt).astimezone(IST)
        b_idx = ist_dt.hour // 2
        b_label = bucket_labels[b_idx]
        d_label = day_names[ist_dt.weekday()]
        st = d.get("transaction_status")
        hour_cells[b_label]["total"] += 1
        dh = day_hour_cells.setdefault((d_label, b_label), {"total": 0, "failed": 0, "eligible": 0})
        dh["total"] += 1
        if st in ("SUCCESS", "FAILED"):
            hour_cells[b_label]["eligible"] += 1
            dh["eligible"] += 1
        if st == "FAILED":
            hour_cells[b_label]["failed"] += 1
            dh["failed"] += 1
            reason = d.get("failure_reason") or "Unspecified"
            band_reason_counts[(b_label, reason)] = band_reason_counts.get((b_label, reason), 0) + 1

    hourly_heatmap = []
    for b_label in bucket_labels:
        c = hour_cells[b_label]
        elig = c["eligible"]
        insufficient = c["total"] < min_cell or elig == 0
        hourly_heatmap.append(
            {
                "bucket": b_label,
                "failed": c["failed"],
                "total": c["total"],
                "eligible": elig,
                "rate": round(c["failed"] / elig * 100.0, 2) if elig else None,
                "insufficient": insufficient,
            }
        )

    day_hour_heatmap = []
    if heatmap_by == "day_hour":
        for d_label in day_names:
            for b_label in bucket_labels:
                c = day_hour_cells.get((d_label, b_label), {"total": 0, "failed": 0, "eligible": 0})
                elig = c["eligible"]
                day_hour_heatmap.append(
                    {
                        "day": d_label,
                        "bucket": b_label,
                        "failed": c["failed"],
                        "total": c["total"],
                        "eligible": elig,
                        "rate": round(c["failed"] / elig * 100.0, 2) if elig else None,
                        "insufficient": c["total"] < min_cell or elig == 0,
                    }
                )

    hourly_reasons_for_insights = [
        {
            "bucket": b,
            "reason": r,
            "count": cnt,
            "total": hour_cells[b]["total"],
        }
        for (b, r), cnt in band_reason_counts.items()
    ]
    insights = compute_failure_insights(
        overall_total=curr["eligible"],
        overall_failed=curr["failed"],
        hourly_reasons=hourly_reasons_for_insights,
        provider_stats=provider_performance,
        merchant_stats=merchant_stats,
        category_baselines=category_baselines,
        daily_trend=trend,
        elevated_cfg=settings_doc.get("elevated_failure", {}),
    )

    return {
        "scope": _scope_payload(db, filters, curr_match),
        "kpis": {
            "total_failed": _kpi(curr["failed"], prev["failed"]),
            "failure_rate": {**_kpi(curr["failure_rate"], prev["failure_rate"]), "delta_pp": rate_delta_pp},
            "estimated_failed_value": {
                **_kpi(curr["value_failed"], prev["value_failed"]),
                "avg_per_failed_txn": round(curr["value_failed"] / curr["failed"], 2) if curr["failed"] else None,
            },
            "top_failure_reason": top_reason,
            "avg_daily_failures": avg_daily_failures,
            "peak_day": peak_day,
        },
        "trend": trend,
        "insights": insights,
        "heatmap": {
            "by": heatmap_by,
            "min_cell_volume": min_cell,
            "cells": day_hour_heatmap if heatmap_by == "day_hour" else hourly_heatmap,
            "hourly": hourly_heatmap,
        },
        "provider_performance": provider_performance,
        "reason_breakdown": reason_breakdown,
        "by_method": by_method,
        "by_category": by_category,
        "top_failed_merchants": merchant_stats[:10],
    }


def get_customer_analytics(
    db: Database,
    filters: CommonFilters,
    *,
    search: str | None = None,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    risk_cfg = settings_doc.get("risk", {})
    ub_cfg = settings_doc.get("unusual_behaviour", {})
    max_devices_thr = int(ub_cfg.get("max_devices", 3))
    vel_count_thr = int(ub_cfg.get("velocity_count", 5))
    vel_win_min = int(ub_cfg.get("velocity_window_min", 10))
    amt_mult_thr = float(ub_cfg.get("amount_multiple", 4.0))

    curr_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=False)
    prev_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=True)

    # First-ever transaction per customer across entire history for new-vs-returning definition
    first_seen_map: dict[str, datetime] = {}
    for row in db["transactions"].aggregate(
        [{"$group": {"_id": "$customer_id", "first_time": {"$min": "$transaction_time"}}}]
    ):
        if row.get("_id") and row.get("first_time"):
            first_seen_map[row["_id"]] = ensure_utc(row["first_time"])

    prev_active = len(db["transactions"].distinct("customer_id", prev_match))

    # Gather customer stats in window
    cust_agg = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": "$customer_id",
                        "total_txns": {"$sum": 1},
                        "total_value": {"$sum": "$transaction_amount"},
                        "failed_count": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "devices": {"$addToSet": "$device_id"},
                        "max_risk_score": {"$max": "$latest_prediction.risk_score"},
                    }
                },
            ]
        )
    )

    # Device distribution & unusual behaviour scan over window
    seven_day_start = filters.end_utc - timedelta(days=7)
    device_dist_counts: dict[str, int] = {}
    cust_times_amounts: dict[str, list[tuple[datetime, float]]] = {}
    cust_7d_failures: dict[str, int] = {}
    total_txns = 0
    total_value = 0.0

    for d in db["transactions"].find(
        curr_match,
        {"customer_id": 1, "device_type": 1, "transaction_time": 1, "transaction_amount": 1, "transaction_status": 1},
    ):
        total_txns += 1
        amt = float(d.get("transaction_amount") or 0.0)
        total_value += amt
        dt = ensure_utc(d["transaction_time"])
        dtype = d.get("device_type") or "UNKNOWN"
        device_dist_counts[dtype] = device_dist_counts.get(dtype, 0) + 1
        cid = d.get("customer_id")
        if cid:
            cust_times_amounts.setdefault(cid, []).append((dt, amt))
            if d.get("transaction_status") == "FAILED" and dt >= seven_day_start:
                cust_7d_failures[cid] = cust_7d_failures.get(cid, 0) + 1

    # Also include 7-day failures ending at window end even if window < 7d
    if filters.start_utc > seven_day_start:
        cust_7d_failures = {}
        for d in db["transactions"].find(
            {"transaction_time": {"$gte": seven_day_start, "$lte": filters.end_utc}, "transaction_status": "FAILED"},
            {"customer_id": 1},
        ):
            cid = d.get("customer_id")
            if cid:
                cust_7d_failures[cid] = cust_7d_failures.get(cid, 0) + 1

    active_ids = {r["_id"] for r in cust_agg if r.get("_id")}
    repeated_failure_customers = sum(1 for cid in active_ids if cust_7d_failures.get(cid, 0) >= 3)

    unusual_count = 0
    new_customers = 0
    returning_customers = 0
    risk_seg = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0, "UNSCORED": 0}
    customer_rows: list[dict[str, Any]] = []

    for r in cust_agg:
        cid = r["_id"]
        if not cid:
            continue
        t_cnt = int(r["total_txns"])
        val = round(float(r["total_value"]), 2)
        dev_cnt = len([x for x in (r.get("devices") or []) if x])
        max_score = r.get("max_risk_score")
        band = _risk_band_for_score(int(max_score) if max_score is not None else None, risk_cfg)
        risk_seg[band] = risk_seg.get(band, 0) + 1

        first_t = first_seen_map.get(cid)
        is_new = bool(first_t and ensure_utc(filters.start_utc) <= first_t <= ensure_utc(filters.end_utc))
        if is_new:
            new_customers += 1
        else:
            returning_customers += 1

        # Unusual behaviour check
        is_unusual = dev_cnt >= max_devices_thr
        if not is_unusual:
            events = sorted(cust_times_amounts.get(cid, []), key=lambda x: x[0])
            if len(events) >= vel_count_thr:
                win_sec = vel_win_min * 60
                for idx in range(len(events) - vel_count_thr + 1):
                    if (events[idx + vel_count_thr - 1][0] - events[idx][0]).total_seconds() <= win_sec:
                        is_unusual = True
                        break
            if not is_unusual and len(events) >= 3:
                med = statistics.median(a for _, a in events)
                if med > 0 and any(a > med * amt_mult_thr for _, a in events):
                    is_unusual = True
        if is_unusual:
            unusual_count += 1

        customer_rows.append(
            {
                "customer_id": cid,
                "total_txns": t_cnt,
                "total_value": val,
                "failed_count": int(r["failed_count"]),
                "device_count": dev_cnt,
                "avg_amount": round(val / t_cnt, 2) if t_cnt else 0.0,
                "max_risk_score": int(max_score) if max_score is not None else None,
                "risk_level": band,
                "is_new": is_new,
                "unusual_behaviour": is_unusual,
            }
        )

    if search and search.strip():
        q = search.strip().lower()
        customer_rows = [c for c in customer_rows if q in c["customer_id"].lower()]

    sort_field, sort_dir = parse_sort(
        sort,
        {
            "total_txns": "total_txns",
            "total_value": "total_value",
            "failed_count": "failed_count",
            "device_count": "device_count",
            "avg_amount": "avg_amount",
            "risk_score": "max_risk_score",
        },
        ("total_txns", -1),
    )
    customer_rows.sort(
        key=lambda row: (row.get(sort_field) is None, row.get(sort_field) or 0),
        reverse=(sort_dir == -1),
    )
    total_filtered = len(customer_rows)
    start_idx = (page - 1) * page_size
    paged = paginated_response(customer_rows[start_idx : start_idx + page_size], page, page_size, total_filtered)

    active_count = len(active_ids)
    device_distribution = [
        {
            "device_type": dtype,
            "count": cnt,
            "share_pct": round(cnt / total_txns * 100.0, 2) if total_txns else 0.0,
        }
        for dtype, cnt in sorted(device_dist_counts.items(), key=lambda x: -x[1])
    ]

    return {
        "scope": _scope_payload(db, filters, curr_match),
        "kpis": {
            "active_customers": _kpi(active_count, prev_active),
            "repeated_failure_customers": repeated_failure_customers,
            "unusual_behaviour_customers": unusual_count,
            "unusual_rules_caption": f"≥{max_devices_thr} devices, ≥{vel_count_thr} txns/{vel_win_min}m, or >{amt_mult_thr}× median",
            "avg_txns_per_customer": round(total_txns / active_count, 2) if active_count else None,
            "avg_ticket": round(total_value / total_txns, 2) if total_txns else None,
        },
        "risk_segmentation": [
            {
                "level": lvl,
                "count": risk_seg.get(lvl, 0),
                "pct": round(risk_seg.get(lvl, 0) / active_count * 100.0, 2) if active_count else 0.0,
            }
            for lvl in ("LOW", "MEDIUM", "HIGH", "CRITICAL", "UNSCORED")
        ],
        "device_distribution": device_distribution,
        "new_vs_returning": {
            "new": new_customers,
            "returning": returning_customers,
            "new_pct": round(new_customers / active_count * 100.0, 2) if active_count else 0.0,
            "returning_pct": round(returning_customers / active_count * 100.0, 2) if active_count else 0.0,
        },
        "customers": paged,
    }


def get_customer_profile(db: Database, customer_id: str, filters: CommonFilters) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    risk_cfg = settings_doc.get("risk", {})
    all_txns = list(db["transactions"].find({"customer_id": customer_id}).sort("transaction_time", DESCENDING))
    if not all_txns:
        raise NotFoundError(f"Customer {customer_id} not found.")

    window_txns = [
        t for t in all_txns
        if ensure_utc(filters.start_utc) <= ensure_utc(t["transaction_time"]) <= ensure_utc(filters.end_utc)
    ]
    prior_devices = {
        t.get("device_id") for t in all_txns
        if ensure_utc(t["transaction_time"]) < ensure_utc(filters.start_utc) and t.get("device_id")
    }
    window_devices = {t.get("device_id") for t in window_txns if t.get("device_id")}
    new_devices_in_window = len(window_devices - prior_devices)

    state_counts: dict[str, tuple[int, str | None]] = {}
    max_risk = None
    total_val = 0.0
    failed_cnt = 0
    for t in all_txns:
        total_val += float(t.get("transaction_amount") or 0.0)
        if t.get("transaction_status") == "FAILED":
            failed_cnt += 1
        loc = t.get("transaction_location") or {}
        st = loc.get("state")
        if st:
            prev_c, prev_city = state_counts.get(st, (0, loc.get("city")))
            state_counts[st] = (prev_c + 1, prev_city or loc.get("city"))
        lp = t.get("latest_prediction") or {}
        if lp.get("risk_score") is not None:
            sc = int(lp["risk_score"])
            max_risk = sc if max_risk is None else max(max_risk, sc)

    primary_state, primary_city = max(state_counts.items(), key=lambda x: x[1][0]) if state_counts else ("Unknown", None)
    if isinstance(primary_city, tuple):
        primary_city = primary_city[1]

    txn_ids = [t["transaction_id"] for t in all_txns]
    open_cases = [
        serialize_doc(c)
        for c in db["investigation_cases"].find(
            {"transaction_id": {"$in": txn_ids}, "status": {"$in": [CaseStatus.OPEN.value, CaseStatus.UNDER_REVIEW.value]}, **({"company_id": filters.company_id} if filters.company_id else {})}
        )
    ]

    recent = [
        {
            "transaction_id": t["transaction_id"],
            "merchant_name": t.get("merchant_name"),
            "transaction_amount": t.get("transaction_amount"),
            "transaction_status": t.get("transaction_status"),
            "payment_method": t.get("payment_method"),
            "transaction_time": to_iso_z(t.get("transaction_time")),
            "risk_score": (t.get("latest_prediction") or {}).get("risk_score"),
        }
        for t in all_txns[:10]
    ]

    return {
        "customer_id": customer_id,
        "account_age_days": all_txns[0].get("account_age_days"),
        "primary_region": {"state": primary_state, "city": primary_city},
        "total_transactions": len(all_txns),
        "window_transactions": len(window_txns),
        "total_value": round(total_val, 2),
        "failed_transactions": failed_cnt,
        "linked_devices": {
            "total": len({t.get("device_id") for t in all_txns if t.get("device_id")}),
            "in_window": len(window_devices),
            "new_in_window": new_devices_in_window,
        },
        "max_risk_score": max_risk,
        "risk_level": _risk_band_for_score(max_risk, risk_cfg),
        "open_cases": [c for c in open_cases if c is not None],
        "recent_transactions": recent,
    }


def get_merchant_analytics(
    db: Database,
    filters: CommonFilters,
    *,
    search: str | None = None,
    category: str | None = None,
    elevated_only: bool = False,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    ef_cfg = settings_doc.get("elevated_failure", {})
    min_vol = int(ef_cfg.get("min_volume", 200))
    delta_pp = float(ef_cfg.get("delta_pp", 2.0))

    curr_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=False)
    merchant_scope: dict[str, Any] = {"company_id": filters.company_id} if filters.company_id else {}
    total_merchants = int(db["merchants"].count_documents(merchant_scope))

    # Category baselines in current window
    cat_rows = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": "$merchant_category",
                        "total": {"$sum": 1},
                        "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "value": {"$sum": "$transaction_amount"},
                    }
                },
            ]
        )
    )
    category_baselines: dict[str, float] = {}
    category_summary = []
    for c in cat_rows:
        elig = int(c["successful"]) + int(c["failed"])
        fail_r = round(int(c["failed"]) / elig * 100.0, 2) if elig else 0.0
        succ_r = round(int(c["successful"]) / elig * 100.0, 2) if elig else None
        if c["_id"]:
            category_baselines[c["_id"]] = fail_r
        category_summary.append(
            {
                "category": c["_id"] or "Unspecified",
                "volume": int(c["total"]),
                "value": round(float(c["value"]), 2),
                "success_rate": succ_r,
                "failure_rate": fail_r if elig else None,
            }
        )

    # Alerts mapped by transaction_id in window
    alerted_txn_ids = set(
        a["transaction_id"]
        for a in db["fraud_alerts"].find(
            {"created_at": {"$gte": filters.start_utc, "$lte": filters.end_utc}, **({"company_id": filters.company_id} if filters.company_id else {})},
            {"transaction_id": 1},
        )
    )

    merch_agg = list(
        db["transactions"].aggregate(
            [
                {"$match": curr_match},
                {
                    "$group": {
                        "_id": "$merchant_id",
                        "merchant_name": {"$first": "$merchant_name"},
                        "merchant_category": {"$first": "$merchant_category"},
                        "volume": {"$sum": 1},
                        "successful": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "SUCCESS"]}, 1, 0]}},
                        "failed": {"$sum": {"$cond": [{"$eq": ["$transaction_status", "FAILED"]}, 1, 0]}},
                        "value": {"$sum": "$transaction_amount"},
                        "scored_count": {"$sum": {"$cond": [{"$ne": ["$latest_prediction.risk_score", None]}, 1, 0]}},
                        "txn_ids": {"$addToSet": "$transaction_id"},
                    }
                },
            ]
        )
    )

    directory: list[dict[str, Any]] = []
    total_value = 0.0
    pooled_succ = 0
    pooled_fail = 0
    elevated_count = 0

    for m in merch_agg:
        mid = m.get("_id")
        if not mid:
            continue
        vol = int(m["volume"])
        succ = int(m["successful"])
        fail = int(m["failed"])
        elig = succ + fail
        val = round(float(m["value"]), 2)
        total_value += val
        pooled_succ += succ
        pooled_fail += fail
        succ_rate = round(succ / elig * 100.0, 2) if elig else None
        fail_rate = round(fail / elig * 100.0, 2) if elig else None
        scored = int(m["scored_count"])
        alerted = sum(1 for tid in (m.get("txn_ids") or []) if tid in alerted_txn_ids)
        alert_rate = round(alerted / scored * 100.0, 2) if scored else None
        cat = m.get("merchant_category") or "Unspecified"
        cat_base = category_baselines.get(cat, 0.0)
        is_elevated = bool(fail_rate is not None and elig >= min_vol and fail_rate >= cat_base + delta_pp)
        if is_elevated:
            elevated_count += 1

        directory.append(
            {
                "merchant_id": mid,
                "merchant_name": m.get("merchant_name"),
                "merchant_category": cat,
                "volume": vol,
                "value": val,
                "successful": succ,
                "failed": fail,
                "success_rate": succ_rate,
                "failure_rate": fail_rate,
                "fraud_alert_rate": alert_rate,
                "alerted_count": alerted,
                "scored_count": scored,
                "avg_ticket": round(val / vol, 2) if vol else 0.0,
                "elevated_failure": is_elevated,
            }
        )

    filtered = directory
    if category and category.strip():
        filtered = [d for d in filtered if d["merchant_category"] == category.strip()]
    if elevated_only:
        filtered = [d for d in filtered if d["elevated_failure"]]
    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            d for d in filtered
            if q in str(d["merchant_id"]).lower() or q in str(d.get("merchant_name") or "").lower()
        ]

    sort_field, sort_dir = parse_sort(
        sort,
        {
            "volume": "volume",
            "value": "value",
            "success_rate": "success_rate",
            "failure_rate": "failure_rate",
            "fraud_alert_rate": "fraud_alert_rate",
            "avg_ticket": "avg_ticket",
        },
        ("volume", -1),
    )
    filtered.sort(
        key=lambda row: (row.get(sort_field) is None, row.get(sort_field) or 0),
        reverse=(sort_dir == -1),
    )
    start_idx = (page - 1) * page_size
    paged = paginated_response(filtered[start_idx : start_idx + page_size], page, page_size, len(filtered))

    pooled_elig = pooled_succ + pooled_fail
    pooled_success_rate = round(pooled_succ / pooled_elig * 100.0, 2) if pooled_elig else None

    comparison_series = sorted(directory, key=lambda d: -d["volume"])[:10]

    return {
        "scope": _scope_payload(db, filters, curr_match),
        "kpis": {
            "total_merchants": total_merchants or len(directory),
            "active_merchants": len(directory),
            "merchant_value": round(total_value, 2),
            "pooled_success_rate": pooled_success_rate,
            "elevated_failure_merchants": elevated_count,
            "elevated_rule_caption": f"Failure rate ≥ category baseline + {delta_pp} pp (min {min_vol} txns)",
        },
        "category_summary": category_summary,
        "comparison_series": comparison_series,
        "directory": paged,
    }


def get_merchant_detail(db: Database, merchant_id: str, filters: CommonFilters) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    match = _combine_match(
        build_transaction_match(filters, settings_doc, include_time=True),
        {"merchant_id": merchant_id},
    )
    txns = list(db["transactions"].find(match).sort("transaction_time", 1))
    if not txns:
        merchant_match: dict[str, Any] = {"merchant_id": merchant_id}
        if filters.company_id:
            merchant_match["company_id"] = filters.company_id
        m_doc = db["merchants"].find_one(merchant_match)
        if not m_doc:
            raise NotFoundError(f"Merchant {merchant_id} not found.")
        return {
            "merchant": serialize_doc(m_doc),
            "trend": [],
            "failure_reasons": [],
            "top_methods": [],
            "fraud_alert_rate": None,
        }

    daily: dict[str, dict[str, Any]] = {}
    reasons: dict[str, int] = {}
    methods: dict[str, dict[str, int]] = {}
    scored = 0
    txn_ids = []
    for t in txns:
        txn_ids.append(t["transaction_id"])
        ist_day = ensure_utc(t.get("transaction_time") or utc_now()).astimezone(IST).strftime("%Y-%m-%d")
        d = daily.setdefault(ist_day, {"date": ist_day, "successful": 0, "failed": 0, "total": 0})
        d["total"] += 1
        st = t.get("transaction_status")
        if st == "SUCCESS":
            d["successful"] += 1
        elif st == "FAILED":
            d["failed"] += 1
            r = t.get("failure_reason") or "Unspecified"
            reasons[r] = reasons.get(r, 0) + 1
        pm = t.get("payment_method") or "UNKNOWN"
        m_entry = methods.setdefault(pm, {"payment_method": pm, "count": 0, "failed": 0})
        m_entry["count"] += 1
        if st == "FAILED":
            m_entry["failed"] += 1
        if (t.get("latest_prediction") or {}).get("risk_score") is not None:
            scored += 1

    alerted_match: dict[str, Any] = {"transaction_id": {"$in": txn_ids}}
    if filters.company_id:
        alerted_match["company_id"] = filters.company_id
    alerted = db["fraud_alerts"].count_documents(alerted_match)
    return {
        "merchant": {
            "merchant_id": merchant_id,
            "merchant_name": txns[0].get("merchant_name"),
            "merchant_category": txns[0].get("merchant_category"),
        },
        "trend": sorted(daily.values(), key=lambda x: x["date"]),
        "failure_reasons": [{"reason": k, "count": v} for k, v in sorted(reasons.items(), key=lambda x: -x[1])],
        "top_methods": sorted(methods.values(), key=lambda x: -x["count"]),
        "fraud_alert_rate": round(alerted / scored * 100.0, 2) if scored else None,
        "alerted_count": alerted,
        "scored_count": scored,
    }


def get_fraud_analytics(db: Database, filters: CommonFilters) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    risk_cfg = settings_doc.get("risk", {})
    high_min = int(risk_cfg.get("high_min", 70))
    curr_match = build_transaction_match(filters, settings_doc, include_time=True, prev_period=False)

    total_vol = int(db["transactions"].count_documents(curr_match))
    alert_match: dict[str, Any] = {"created_at": {"$gte": filters.start_utc, "$lte": filters.end_utc}}
    if filters.company_id:
        alert_match["company_id"] = filters.company_id
    alerts = list(db["fraud_alerts"].find(alert_match))
    flagged_count = len(alerts)

    # Scored transactions in window
    scored_docs = list(
        db["transactions"].find(
            _combine_match(curr_match, {"latest_prediction.risk_score": {"$ne": None}}),
            {
                "transaction_id": 1,
                "transaction_amount": 1,
                "payment_method": 1,
                "merchant_category": 1,
                "latest_prediction": 1,
            },
        )
    )
    high_risk_docs = [
        d for d in scored_docs if int((d.get("latest_prediction") or {}).get("risk_score") or 0) >= high_min
    ]
    avg_risk = (
        round(
            sum(int((d.get("latest_prediction") or {}).get("risk_score") or 0) for d in scored_docs) / len(scored_docs),
            2,
        )
        if scored_docs
        else None
    )

    # Confirmed fraud cases = human dispositions ONLY (D-06)
    confirmed_cases = int(
        db["investigation_cases"].count_documents(
            {"disposition": Disposition.CONFIRMED_FRAUD.value, **({"company_id": filters.company_id} if filters.company_id else {})}
        )
    )
    pending_match: dict[str, Any] = {"status": {"$in": [CaseStatus.OPEN.value, CaseStatus.UNDER_REVIEW.value]}}
    if filters.company_id:
        pending_match["company_id"] = filters.company_id
    pending_cases = list(
        db["investigation_cases"].find(pending_match)
    )
    now = utc_now()
    breaching_sla = sum(
        1 for c in pending_cases if c.get("sla_due_at") and ensure_utc(c["sla_due_at"]) < now
    )

    # Sampled scatter (all HIGH/CRITICAL + seeded random sample up to 1,500 total)
    low_med = [
        d for d in scored_docs if int((d.get("latest_prediction") or {}).get("risk_score") or 0) < high_min
    ]
    remaining_budget = max(0, 1500 - len(high_risk_docs))
    rng = random.Random(42)
    sampled_low_med = (
        rng.sample(low_med, remaining_budget) if len(low_med) > remaining_budget else low_med
    )
    scatter_pool = high_risk_docs[:1500] + sampled_low_med
    scatter_points = [
        {
            "transaction_id": d["transaction_id"],
            "risk_score": int((d.get("latest_prediction") or {}).get("risk_score") or 0),
            "risk_level": _risk_band_for_score((d.get("latest_prediction") or {}).get("risk_score"), risk_cfg),
            "amount": float(d.get("transaction_amount") or 0.0),
            "payment_method": d.get("payment_method"),
        }
        for d in scatter_pool
    ]

    # Risk breakdown by payment method and merchant category (from alerted transactions)
    alert_txn_ids = [a["transaction_id"] for a in alerts]
    by_method: dict[str, int] = {}
    by_category: dict[str, int] = {}
    if alert_txn_ids:
        txn_match: dict[str, Any] = {"transaction_id": {"$in": alert_txn_ids}}
        if filters.company_id:
            txn_match["company_id"] = filters.company_id
        for t in db["transactions"].find(
            txn_match,
            {"payment_method": 1, "merchant_category": 1},
        ):
            pm = t.get("payment_method") or "UNKNOWN"
            cat = t.get("merchant_category") or "Unspecified"
            by_method[pm] = by_method.get(pm, 0) + 1
            by_category[cat] = by_category.get(cat, 0) + 1

    # Anomaly score histogram (10 bins, separate from supervised probability)
    bins = [{"bin": f"{i/10:.1f}–{(i+1)/10:.1f}", "count": 0} for i in range(10)]
    pred_match: dict[str, Any] = {"prediction_type": "unsupervised_anomaly", "anomaly_score": {"$ne": None}}
    split_match: dict[str, Any] = {}
    if filters.company_id:
        pred_match["company_id"] = filters.company_id
        split_match["company_id"] = filters.company_id
    anom_preds = db["fraud_predictions"].find(
        pred_match,
        {"anomaly_score": 1, "eval_split": 1},
    )
    for p in anom_preds:
        sc = float(p.get("anomaly_score") or 0.0)
        idx = min(9, max(0, int(sc * 10)))
        bins[idx]["count"] += 1

    # Split disclosure (D-27)
    split_counts: dict[str, int] = {}
    for p in db["fraud_predictions"].find(split_match, {"eval_split": 1}):
        sp = p.get("eval_split") or "live"
        split_counts[sp] = split_counts.get(sp, 0) + 1

    return {
        "scope": _scope_payload(db, filters, curr_match),
        "kpis": {
            "flagged_transactions": {
                "value": flagged_count,
                "pct_of_volume": round(flagged_count / total_vol * 100.0, 2) if total_vol else 0.0,
            },
            "high_risk_transactions": {
                "value": len(high_risk_docs),
                "threshold": high_min,
                "caption": f"Risk Score ≥ {high_min}",
            },
            "avg_risk_score": avg_risk,
            "confirmed_fraud_cases": confirmed_cases,
            "pending_investigations": {
                "value": len(pending_cases),
                "breaching_sla": breaching_sla,
                "sla_hours": settings_doc.get("sla_hours", {}),
            },
        },
        "scatter": {
            "points": scatter_points,
            "sampled": len(scored_docs) > len(scatter_points),
            "shown": len(scatter_points),
            "total": len(scored_docs),
        },
        "risk_breakdown": {
            "by_payment_method": [{"label": k, "count": v} for k, v in sorted(by_method.items(), key=lambda x: -x[1])],
            "by_merchant_category": [{"label": k, "count": v} for k, v in sorted(by_category.items(), key=lambda x: -x[1])],
        },
        "anomaly_histogram": bins,
        "split_disclosure": split_counts,
        "risk_bands": risk_cfg,
    }
