"""Rule-based Data-Driven Insights engine for payment failures (Master Prompt §6.4.6)."""

from __future__ import annotations

import statistics
from typing import Any


def compute_failure_insights(
    *,
    overall_total: int,
    overall_failed: int,
    hourly_reasons: list[dict[str, Any]],
    provider_stats: list[dict[str, Any]],
    merchant_stats: list[dict[str, Any]],
    category_baselines: dict[str, float],
    daily_trend: list[dict[str, Any]],
    elevated_cfg: dict[str, Any],
) -> list[dict[str, Any]]:
    """Evaluate deterministic rules R1–R4 with associative wording only."""
    insights: list[dict[str, Any]] = []
    if overall_total == 0:
        return insights

    baseline_fail_rate = (overall_failed / overall_total * 100.0) if overall_total else 0.0

    # R1: failure-rate uplift of a reason within an IST 2h time band vs baseline
    best_r1: dict[str, Any] | None = None
    for row in hourly_reasons:
        band_total = int(row.get("total", 0))
        reason_count = int(row.get("count", 0))
        if band_total < 15 or reason_count < 3:
            continue
        band_reason_rate = reason_count / band_total * 100.0
        if baseline_fail_rate > 0 and band_reason_rate >= baseline_fail_rate * 0.6 and band_reason_rate >= 3.0:
            ratio = round(band_reason_rate / max(0.1, baseline_fail_rate), 2)
            if ratio >= 1.25 and (best_r1 is None or band_reason_rate > best_r1["rate"]):
                best_r1 = {
                    "bucket": row["bucket"],
                    "reason": row["reason"],
                    "count": reason_count,
                    "total": band_total,
                    "rate": round(band_reason_rate, 2),
                    "ratio": ratio,
                }
    if best_r1:
        insights.append(
            {
                "rule_id": "R1_TIME_BAND_REASON_UPLIFT",
                "title": f"{best_r1['reason']} elevated during {best_r1['bucket']} IST",
                "statement": (
                    f"{best_r1['reason']} failures coincided with {best_r1['bucket']} IST at "
                    f"{best_r1['rate']}% of band volume ({best_r1['count']}/{best_r1['total']} txns), "
                    f"above the window baseline failure rate of {baseline_fail_rate:.2f}%."
                ),
                "evidence": best_r1,
                "severity": "HIGH" if best_r1["ratio"] >= 2.0 else "MEDIUM",
                "drill_down": {
                    "route": "/transactions",
                    "query": {"status": "FAILED"},
                },
            }
        )

    # R2: provider failure rate >= 2x overall with min volume
    for prov in provider_stats:
        total = int(prov.get("total", 0))
        rate = prov.get("failure_rate")
        if total >= 30 and rate is not None and baseline_fail_rate > 0 and rate >= baseline_fail_rate * 1.8:
            insights.append(
                {
                    "rule_id": "R2_PROVIDER_ELEVATED",
                    "title": f"{prov['provider_name']} failure rate is above baseline",
                    "statement": (
                        f"{prov['provider_name']} recorded a {rate:.2f}% failure rate across "
                        f"{total:,} eligible transactions, compared with {baseline_fail_rate:.2f}% overall."
                    ),
                    "evidence": {
                        "provider": prov["provider_name"],
                        "failure_rate": rate,
                        "baseline_rate": round(baseline_fail_rate, 2),
                        "failed": prov["failed"],
                        "total": total,
                    },
                    "severity": "HIGH",
                    "drill_down": {
                        "route": "/transactions",
                        "query": {"status": "FAILED", "provider": prov["provider_name"]},
                    },
                }
            )
            break

    # R3: merchant failure rate vs category baseline
    min_vol = int(elevated_cfg.get("min_volume", 200))
    delta_pp = float(elevated_cfg.get("delta_pp", 2.0))
    for m in merchant_stats:
        vol = int(m.get("eligible", 0))
        rate = m.get("failure_rate")
        cat = m.get("merchant_category") or ""
        cat_base = category_baselines.get(cat, baseline_fail_rate)
        if vol >= min_vol and rate is not None and rate >= cat_base + delta_pp:
            insights.append(
                {
                    "rule_id": "R3_MERCHANT_ABOVE_CATEGORY",
                    "title": f"{m['merchant_name']} exceeds {cat} failure baseline",
                    "statement": (
                        f"{m['merchant_name']} showed a {rate:.2f}% failure rate ({m['failed']}/{vol} txns), "
                        f"which is {rate - cat_base:.2f} pp above the {cat} category baseline ({cat_base:.2f}%)."
                    ),
                    "evidence": {
                        "merchant_id": m["merchant_id"],
                        "merchant_name": m["merchant_name"],
                        "category": cat,
                        "failure_rate": rate,
                        "category_baseline": round(cat_base, 2),
                        "delta_pp": round(rate - cat_base, 2),
                    },
                    "severity": "MEDIUM",
                    "drill_down": {
                        "route": "/merchants",
                        "query": {"merchant_id": m["merchant_id"]},
                    },
                }
            )
            break

    # R4: day-level failure-rate spike > mean + 2 sigma
    valid_days = [d for d in daily_trend if int(d.get("eligible", 0)) >= 20 and d.get("failure_rate") is not None]
    if len(valid_days) >= 3:
        rates = [float(d["failure_rate"]) for d in valid_days]
        mean_r = statistics.mean(rates)
        stdev_r = statistics.pstdev(rates)
        threshold = mean_r + 2.0 * stdev_r
        spikes = [d for d in valid_days if float(d["failure_rate"]) > threshold and stdev_r > 0]
        if spikes:
            top_spike = max(spikes, key=lambda d: float(d["failure_rate"]))
            insights.append(
                {
                    "rule_id": "R4_DAILY_FAILURE_SPIKE",
                    "title": f"Daily failure spike on {top_spike['date']} (IST)",
                    "statement": (
                        f"On {top_spike['date']} (IST), the failure rate reached {top_spike['failure_rate']:.2f}% "
                        f"({top_spike['failed']}/{top_spike['eligible']} txns), exceeding the mean + 2σ threshold "
                        f"of {threshold:.2f}%."
                    ),
                    "evidence": {
                        "date": top_spike["date"],
                        "failure_rate": top_spike["failure_rate"],
                        "threshold_pct": round(threshold, 2),
                        "mean_pct": round(mean_r, 2),
                    },
                    "severity": "HIGH",
                    "drill_down": {
                        "route": "/transactions",
                        "query": {"status": "FAILED", "date_from": top_spike["date"], "date_to": top_spike["date"]},
                    },
                }
            )

    return insights
