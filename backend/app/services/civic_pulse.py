"""CivicPulse Geo-Intelligence Service.

Groups geographically close and semantically/category-related complaints to
highlight recurring civic issue hotspots as *signals for investigation* —
explicitly NOT proof of infrastructure failure.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.grievance import Grievance
from app.services.ai_intelligence import CATEGORY_LABELS, haversine_km


def build_civic_pulse_overview(db: Session) -> dict[str, Any]:
    settings = get_settings()
    radius_km = settings.cluster_radius_km

    grievances = db.query(Grievance).order_by(Grievance.created_at.desc()).all()

    points: list[dict[str, Any]] = []
    category_counts: Counter[str] = Counter()
    locality_counts: Counter[str] = Counter()
    locality_categories: dict[str, Counter[str]] = defaultdict(Counter)

    for g in grievances:
        cat = (
            g.analysis.predicted_category
            if g.analysis
            else (g.citizen_selected_category or "other")
        )
        category_counts[cat] += 1
        locality_counts[g.locality] += 1
        locality_categories[g.locality][cat] += 1

        points.append(
            {
                "id": g.id,
                "tracking_id": g.tracking_id,
                "locality": g.locality,
                "ward": g.ward,
                "category": cat,
                "category_label": CATEGORY_LABELS.get(cat, cat),
                "status": g.status,
                "priority_level": g.priority_level,
                "priority_score": g.priority_score,
                "latitude": g.latitude,
                "longitude": g.longitude,
                "language": g.analysis.detected_language if g.analysis else g.selected_language,
                "summary": (g.english_summary or g.original_text)[:160],
                "is_demo_seed": g.is_demo_seed,
                "created_at": g.created_at.isoformat() if g.created_at else None,
            }
        )

    # Spatial + category clustering (single-linkage greedy grouping)
    visited: set[int] = set()
    clusters: list[dict[str, Any]] = []

    for i, g in enumerate(grievances):
        if g.id in visited:
            continue
        cat_i = (
            g.analysis.predicted_category
            if g.analysis
            else (g.citizen_selected_category or "other")
        )
        group = [g]
        visited.add(g.id)

        for j in range(i + 1, len(grievances)):
            cand = grievances[j]
            if cand.id in visited:
                continue
            cat_j = (
                cand.analysis.predicted_category
                if cand.analysis
                else (cand.citizen_selected_category or "other")
            )
            if cat_i != cat_j:
                continue
            dist = haversine_km(g.latitude, g.longitude, cand.latitude, cand.longitude)
            if dist <= radius_km:
                group.append(cand)
                visited.add(cand.id)

        if len(group) >= 2:
            avg_lat = round(sum(x.latitude for x in group) / len(group), 5)
            avg_lng = round(sum(x.longitude for x in group) / len(group), 5)
            localities = sorted({x.locality for x in group})
            open_count = sum(1 for x in group if x.status not in ("RESOLVED", "CLOSED"))
            severity = (
                "HIGH_SIGNAL"
                if len(group) >= 3 and open_count >= 2
                else "MODERATE_SIGNAL"
            )
            cat_label = CATEGORY_LABELS.get(cat_i, cat_i)
            clusters.append(
                {
                    "cluster_id": f"CL-{cat_i[:3].upper()}-{len(clusters) + 1:02d}",
                    "category": cat_i,
                    "category_label": cat_label,
                    "complaint_count": len(group),
                    "open_count": open_count,
                    "localities": localities,
                    "center_lat": avg_lat,
                    "center_lng": avg_lng,
                    "radius_km": radius_km,
                    "signal_strength": severity,
                    "tracking_ids": [x.tracking_id for x in group],
                    "summary": (
                        f"{len(group)} {cat_label.lower()} complaints ({open_count} active) "
                        f"reported within {radius_km} km across {', '.join(localities)}."
                    ),
                    "investigation_notice": (
                        "Potential recurring issue signal for field investigation — "
                        "not confirmed proof of infrastructure failure."
                    ),
                }
            )

    clusters.sort(key=lambda c: (c["complaint_count"], c["open_count"]), reverse=True)

    category_breakdown = [
        {
            "category": cat,
            "label": CATEGORY_LABELS.get(cat, cat),
            "count": count,
        }
        for cat, count in category_counts.most_common()
    ]

    locality_breakdown = []
    for loc, count in locality_counts.most_common():
        top_cat, top_cnt = locality_categories[loc].most_common(1)[0]
        locality_breakdown.append(
            {
                "locality": loc,
                "count": count,
                "dominant_category": top_cat,
                "dominant_category_label": CATEGORY_LABELS.get(top_cat, top_cat),
                "dominant_count": top_cnt,
            }
        )

    return {
        "disclaimer": (
            "Hotspots and clusters represent statistical signals derived from citizen complaint records "
            "to guide field investigation. They are NOT verified proof of infrastructure failure."
        ),
        "cluster_radius_km": radius_km,
        "total_mapped_complaints": len(points),
        "hotspot_signal_count": len(clusters),
        "points": points,
        "clusters": clusters,
        "category_breakdown": category_breakdown,
        "locality_breakdown": locality_breakdown,
    }
