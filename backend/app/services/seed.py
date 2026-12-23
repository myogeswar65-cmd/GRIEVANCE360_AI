"""Database seed data for realistic development demonstration.

All seeded grievances are explicitly flagged with `is_demo_seed = True` so
administrators and reviewers can clearly distinguish development records from
live citizen submissions.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.grievance import (
    AITestCase,
    AuditLog,
    CitizenFeedback,
    Department,
    Grievance,
    PriorityRule,
    ResolutionRecord,
)
from app.services.ai_intelligence import analyze_grievance
from app.services.evaluation_dataset import BUILTIN_TEST_CASES
from app.services.routing_engine import create_routing_recommendation

DEFAULT_DEPARTMENTS = [
    {
        "code": "WATER_SUPPLY",
        "name": "Municipal Water Supply Department",
        "description": "Manages drinking water distribution, pipelines, reservoirs, and emergency tankers.",
        "primary_category": "water_supply",
        "sla_hours_default": 24,
        "contact_email": "watersupply@civic.example.gov",
    },
    {
        "code": "ROADS",
        "name": "Roads & Buildings Department",
        "description": "Handles road resurfacing, pothole repairs, footpaths, and traffic-safe civil works.",
        "primary_category": "roads",
        "sla_hours_default": 72,
        "contact_email": "roads@civic.example.gov",
    },
    {
        "code": "ELECTRICITY",
        "name": "Municipal Electrical & Power Coordination",
        "description": "Coordinates transformer faults, outages, voltage drops, and live wire hazards.",
        "primary_category": "electricity",
        "sla_hours_default": 12,
        "contact_email": "electricity@civic.example.gov",
    },
    {
        "code": "SANITATION",
        "name": "Sanitation & Solid Waste Management Department",
        "description": "Oversees daily garbage collection, street sweeping, bins, and illegal dumping.",
        "primary_category": "sanitation",
        "sla_hours_default": 24,
        "contact_email": "sanitation@civic.example.gov",
    },
    {
        "code": "DRAINAGE",
        "name": "Drainage & Sewerage Department",
        "description": "Clears blocked drains, overflowing sewage, open manholes, and urban waterlogging.",
        "primary_category": "drainage",
        "sla_hours_default": 18,
        "contact_email": "drainage@civic.example.gov",
    },
    {
        "code": "PUBLIC_HEALTH",
        "name": "Public Health & Entomology Department",
        "description": "Addresses vector control, fogging, disease prevention, and stray animal risks.",
        "primary_category": "public_health",
        "sla_hours_default": 24,
        "contact_email": "publichealth@civic.example.gov",
    },
    {
        "code": "STREET_LIGHTING",
        "name": "Street Lighting Department",
        "description": "Maintains public LED lamps, poles, timers, and dark-street safety fixes.",
        "primary_category": "street_lighting",
        "sla_hours_default": 36,
        "contact_email": "streetlights@civic.example.gov",
    },
    {
        "code": "RAILWAYS",
        "name": "Indian Railways / Divisional Railway Manager (DRM) Office",
        "description": "Central railway authority for train halts, station facilities, ticketing, delays, and rail safety.",
        "primary_category": "railways",
        "sla_hours_default": 48,
        "contact_email": "drm@railways.example.gov",
    },
    {
        "code": "PUBLIC_TRANSPORT",
        "name": "State Road Transport Corporation / Metro Rail Authority",
        "description": "Handles city bus frequency, cancelled routes, bus stops, metro services, and transit accessibility.",
        "primary_category": "public_transport",
        "sla_hours_default": 36,
        "contact_email": "transit@transport.example.gov",
    },
    {
        "code": "TRAFFIC_POLICE",
        "name": "City Traffic Police & Road Safety Authority",
        "description": "Manages dangerous junctions, signal failures, wrong-side driving, congestion, and pedestrian safety.",
        "primary_category": "traffic_safety",
        "sla_hours_default": 12,
        "contact_email": "traffic@police.example.gov",
    },
    {
        "code": "GOVT_SERVICES",
        "name": "District Collectorate & Public Service Delivery Cell",
        "description": "Coordinates delays in certificates, ration cards, pensions, e-Seva, and citizen welfare services.",
        "primary_category": "government_services",
        "sla_hours_default": 72,
        "contact_email": "publicservices@district.example.gov",
    },
    {
        "code": "PUBLIC_INFRASTRUCTURE",
        "name": "Public Works Department (PWD) & Civic Engineering",
        "description": "Oversees bridges, flyovers, public buildings, culverts, retaining walls, and structural maintenance.",
        "primary_category": "public_infrastructure",
        "sla_hours_default": 72,
        "contact_email": "pwd@state.example.gov",
    },
    {
        "code": "ENVIRONMENT",
        "name": "State Pollution Control Board & Environment Department",
        "description": "Investigates air, water, and noise pollution, industrial emissions, and illegal waste burning.",
        "primary_category": "environmental",
        "sla_hours_default": 48,
        "contact_email": "pollutioncontrol@env.example.gov",
    },
    {
        "code": "PUBLIC_SAFETY",
        "name": "Police Department & Emergency Safety Authority",
        "description": "Handles unsafe public structures, crime/harassment risks, disaster hazards, and emergency safety.",
        "primary_category": "public_safety",
        "sla_hours_default": 8,
        "contact_email": "safety@police.example.gov",
    },
    {
        "code": "PARKS_RECREATION",
        "name": "Parks, Horticulture & Public Spaces Department",
        "description": "Maintains public parks, playgrounds, benches, walking tracks, green cover, and community spaces.",
        "primary_category": "parks_public_spaces",
        "sla_hours_default": 72,
        "contact_email": "parks@civic.example.gov",
    },
    {
        "code": "GENERAL_ADMIN",
        "name": "General Municipal Grievance Cell (Manual Triage)",
        "description": "Handles unclassified/low-confidence requests and cross-authority escalations requiring manual routing review.",
        "primary_category": "other",
        "sla_hours_default": 96,
        "contact_email": "grievancecell@civic.example.gov",
    },
]

DEFAULT_PRIORITY_RULES = [
    {
        "name": "Safety & Public Hazard Impact",
        "dimension": "safety",
        "max_weight": 40,
        "description": "Weights essential-service criticality plus acute hazard keywords (open manholes, live wires, contamination, disease).",
        "config_json": {"baseline_range": "25-65%", "keyword_boost": "up to +45%"},
    },
    {
        "name": "Disruption Duration",
        "dimension": "duration",
        "max_weight": 30,
        "description": "Scales priority based on how long the civic issue or outage has persisted.",
        "config_json": {"thresholds_hours": [24, 72, 120]},
    },
    {
        "name": "Locality Recurrence Signal",
        "dimension": "recurrence",
        "max_weight": 30,
        "description": "Boosts priority when semantically related complaints appear nearby within the cluster radius.",
        "config_json": {"note": "Recurrence is a triage signal, not proof of failure."},
    },
]


def seed_reference_data(db: Session) -> None:
    for dept_data in DEFAULT_DEPARTMENTS:
        exists = db.query(Department).filter(Department.code == dept_data["code"]).first()
        if not exists:
            db.add(Department(**dept_data))

    for rule_data in DEFAULT_PRIORITY_RULES:
        exists = db.query(PriorityRule).filter(PriorityRule.name == rule_data["name"]).first()
        if not exists:
            db.add(PriorityRule(**rule_data))

    for tc in BUILTIN_TEST_CASES:
        exists = db.query(AITestCase).filter(AITestCase.case_code == tc["case_code"]).first()
        if not exists:
            db.add(
                AITestCase(
                    case_code=tc["case_code"],
                    text=tc["text"],
                    expected_language=tc["expected_language"],
                    expected_category=tc["expected_category"],
                    expected_department_code=tc["expected_department_code"],
                    input_mode=tc.get("input_mode", "text"),
                    notes=tc.get("notes"),
                    is_builtin_seed=True,
                )
            )

    db.commit()


def seed_demo_grievances(db: Session) -> None:
    if db.query(Grievance).count() > 0:
        return

    now = datetime.now(timezone.utc)
    dept_map = {d.code: d for d in db.query(Department).all()}

    samples = [
        {
            "tracking_id": "GRV-2026-1001",
            "citizen_name": "Lakshmi Narayana",
            "original_text": "మా ప్రాంతంలో మూడు రోజులుగా నీటి సరఫరా లేదు. తాగునీటి కోసం ఇబ్బంది పడుతున్నాము.",
            "selected_language": "te",
            "input_mode": "voice",
            "locality": "Kukatpally",
            "ward": "Ward 114",
            "address_landmark": "Near KPHB Phase 3 Bus Stop",
            "latitude": 17.4852,
            "longitude": 78.4141,
            "duration_hours": 72,
            "days_ago": 1.2,
            "lifecycle": "PENDING_REVIEW",
        },
        {
            "tracking_id": "GRV-2026-1002",
            "citizen_name": "Ravi Kiran",
            "original_text": "No drinking water supply in Kukatpally lane 4 for two days. Low pressure in the pipeline.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "Kukatpally",
            "ward": "Ward 114",
            "address_landmark": "Lane 4, Bhagyanagar Colony",
            "latitude": 17.4871,
            "longitude": 78.4162,
            "duration_hours": 48,
            "days_ago": 0.9,
            "lifecycle": "ASSIGNED",
            "dept_code": "WATER_SUPPLY",
            "decision_status": "APPROVED",
        },
        {
            "tracking_id": "GRV-2026-1003",
            "citizen_name": "Anitha Reddy",
            "original_text": "Water tanker did not arrive and water pipeline leak near our apartment in Kukatpally.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "Kukatpally",
            "ward": "Ward 115",
            "address_landmark": "Opposite Rythu Bazaar",
            "latitude": 17.4835,
            "longitude": 78.4119,
            "duration_hours": 60,
            "days_ago": 3.5,
            "lifecycle": "ASSIGNED_OVERDUE",
            "dept_code": "WATER_SUPPLY",
            "decision_status": "APPROVED",
        },
        {
            "tracking_id": "GRV-2026-1004",
            "citizen_name": "Suresh Kumar",
            "original_text": "हमारे इलाके में चार दिन से सड़क पर बहुत बड़े गड्ढे हैं और दुर्घटना का खतरा है।",
            "selected_language": "hi",
            "input_mode": "text",
            "locality": "Ameerpet",
            "ward": "Ward 99",
            "address_landmark": "Behind Metro Station Gate B",
            "latitude": 17.4379,
            "longitude": 78.4488,
            "duration_hours": 96,
            "days_ago": 2.4,
            "lifecycle": "IN_PROGRESS",
            "dept_code": "ROADS",
            "decision_status": "APPROVED",
        },
        {
            "tracking_id": "GRV-2026-1005",
            "citizen_name": "Meena Sharma",
            "original_text": "Damaged road with deep potholes near Ameerpet junction causing school bus delays.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "Ameerpet",
            "ward": "Ward 99",
            "address_landmark": "Maitrivanam Main Road",
            "latitude": 17.4366,
            "longitude": 78.4459,
            "duration_hours": 120,
            "days_ago": 4.2,
            "lifecycle": "RESOLVED",
            "dept_code": "ROADS",
            "decision_status": "APPROVED",
            "resolution_hours": 36,
            "feedback": (5, True, "Cold-mix patch completed quickly.", "NONE"),
        },
        {
            "tracking_id": "GRV-2026-1006",
            "citizen_name": "Prasad Rao",
            "original_text": "Open manhole and sewage overflow on the main road creating health danger for children.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "Dilsukhnagar",
            "ward": "Ward 23",
            "address_landmark": "Near Chaitanyapuri Signal",
            "latitude": 17.3694,
            "longitude": 78.5256,
            "duration_hours": 36,
            "days_ago": 2.8,
            "lifecycle": "REOPENED",
            "dept_code": "DRAINAGE",
            "decision_status": "OVERRIDDEN",
            "override_reason": "Escalated directly to Drainage & Sewerage due to open manhole hazard.",
            "feedback": (2, False, "Sewage overflow started again the next morning.", "REOPEN"),
        },
        {
            "tracking_id": "GRV-2026-1007",
            "citizen_name": "Farhana Begum",
            "original_text": "ड్రైनेज నాలా నిండిపోయి దుర్వాసన వస్తోంది. దోమలు పెరిగి డెంగ్యూ భయం ఉంది.",
            "selected_language": "te",
            "input_mode": "text",
            "locality": "Dilsukhnagar",
            "ward": "Ward 24",
            "address_landmark": "Gaddiannaram Cross Road",
            "latitude": 17.3679,
            "longitude": 78.5228,
            "duration_hours": 96,
            "days_ago": 1.6,
            "lifecycle": "PENDING_REVIEW",
        },
        {
            "tracking_id": "GRV-2026-1008",
            "citizen_name": "Vikram Desai",
            "original_text": "Street lights not working along the dark street stretch near Madhapur park since 5 days.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "Madhapur",
            "ward": "Ward 107",
            "address_landmark": "Image Gardens Road",
            "latitude": 17.4488,
            "longitude": 78.3919,
            "duration_hours": 120,
            "days_ago": 3.0,
            "lifecycle": "RESOLVED",
            "dept_code": "STREET_LIGHTING",
            "decision_status": "APPROVED",
            "resolution_hours": 22,
            "feedback": (4, True, "Three LED fixtures replaced; one pole dimmer than others.", "NONE"),
        },
        {
            "tracking_id": "GRV-2026-1009",
            "citizen_name": "Kavitha Devi",
            "original_text": "कचरा पिछले तीन दिन से नहीं उठाया गया है और बहुत बदबू आ रही है।",
            "selected_language": "hi",
            "input_mode": "voice",
            "locality": "Secunderabad",
            "ward": "Ward 149",
            "address_landmark": "Near Clock Tower Lane",
            "latitude": 17.4404,
            "longitude": 78.4988,
            "duration_hours": 72,
            "days_ago": 2.0,
            "lifecycle": "RESOLVED",
            "dept_code": "SANITATION",
            "decision_status": "APPROVED",
            "resolution_hours": 18,
            "feedback": (5, True, "Garbage cleared and bleaching powder sprinkled.", "NONE"),
        },
        {
            "tracking_id": "GRV-2026-1010",
            "citizen_name": "Harish Goud",
            "original_text": "Transformer fault and exposed live wire hazard near Banjara Hills school gate. Power outage since morning.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "Banjara Hills",
            "ward": "Ward 93",
            "address_landmark": "Road No. 12 School Lane",
            "latitude": 17.4161,
            "longitude": 78.4352,
            "duration_hours": 8,
            "days_ago": 0.4,
            "lifecycle": "PENDING_REVIEW",
        },
        {
            "tracking_id": "GRV-2026-1011",
            "citizen_name": "Srinivasulu M",
            "original_text": "Heavy mosquito breeding and fever cases reported after stagnant rainwater. Requesting fogging immediately.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "LB Nagar",
            "ward": "Ward 19",
            "address_landmark": "Mansoorabad Colony",
            "latitude": 17.3462,
            "longitude": 78.5529,
            "duration_hours": 144,
            "days_ago": 5.0,
            "lifecycle": "ESCALATED",
            "dept_code": "PUBLIC_HEALTH",
            "decision_status": "OVERRIDDEN",
            "override_reason": "Routed to Public Health for immediate fogging alongside vector survey.",
        },
        {
            "tracking_id": "GRV-2026-1012",
            "citizen_name": "Deepika Nair",
            "original_text": "Repeated water supply contamination and dirty water coming from taps in Mehdipatnam block B.",
            "selected_language": "en",
            "input_mode": "text",
            "locality": "Mehdipatnam",
            "ward": "Ward 71",
            "address_landmark": "Rythu Bazaar Back Lane",
            "latitude": 17.3955,
            "longitude": 78.4407,
            "duration_hours": 48,
            "days_ago": 2.6,
            "lifecycle": "ASSIGNED_OVERDUE",
            "dept_code": "WATER_SUPPLY",
            "decision_status": "APPROVED",
        },
    ]

    for sample in samples:
        created_at = now - timedelta(days=sample["days_ago"])
        grievance = Grievance(
            tracking_id=sample["tracking_id"],
            citizen_name=sample["citizen_name"],
            original_text=sample["original_text"],
            selected_language=sample["selected_language"],
            input_mode=sample["input_mode"],
            locality=sample["locality"],
            ward=sample["ward"],
            address_landmark=sample["address_landmark"],
            latitude=sample["latitude"],
            longitude=sample["longitude"],
            duration_hours=sample["duration_hours"],
            status="SUBMITTED",
            is_demo_seed=True,
            created_at=created_at,
            updated_at=created_at,
        )
        db.add(grievance)
        db.flush()

        db.add(
            AuditLog(
                grievance_id=grievance.id,
                actor_role="CITIZEN",
                actor_name=grievance.citizen_name,
                event_type="GRIEVANCE_SUBMITTED",
                previous_status=None,
                new_status="SUBMITTED",
                summary=f"Development seed complaint submitted via {grievance.input_mode} in {grievance.locality}.",
                details_json={"is_demo_seed": True},
                created_at=created_at,
            )
        )

        analysis = analyze_grievance(db, grievance)
        decision = create_routing_recommendation(db, grievance, analysis)

        db.add(
            AuditLog(
                grievance_id=grievance.id,
                actor_role="AI_ENGINE",
                actor_name="Grievance360 MVP Engine",
                event_type="ANALYSIS_AND_ROUTING_RECOMMENDED",
                previous_status="SUBMITTED",
                new_status="PENDING_REVIEW",
                summary=f"Classified as {analysis.predicted_category} ({int(analysis.classification_confidence * 100)}% confidence); Priority {decision.priority_level}.",
                details_json={"is_simulated_mvp": True},
                created_at=created_at + timedelta(minutes=2),
            )
        )

        lc = sample["lifecycle"]
        if lc != "PENDING_REVIEW":
            dept = dept_map[sample["dept_code"]]
            decision.decision_status = sample.get("decision_status", "APPROVED")
            decision.final_department_id = dept.id
            decision.override_reason = sample.get("override_reason")
            decision.reviewed_by = "Admin Commissioner (Demo)"
            decision.reviewed_at = created_at + timedelta(hours=1)
            grievance.assigned_department_id = dept.id
            grievance.status = "ASSIGNED"

            db.add(
                AuditLog(
                    grievance_id=grievance.id,
                    actor_role="ADMIN",
                    actor_name="Admin Commissioner (Demo)",
                    event_type=f"ROUTING_{decision.decision_status}",
                    previous_status="PENDING_REVIEW",
                    new_status="ASSIGNED",
                    summary=f"Routing {decision.decision_status.lower()} to {dept.name}.",
                    details_json={"override_reason": decision.override_reason},
                    created_at=created_at + timedelta(hours=1),
                )
            )

        if lc == "ASSIGNED_OVERDUE":
            grievance.sla_due_at = now - timedelta(hours=14)
        elif lc == "IN_PROGRESS":
            grievance.status = "IN_PROGRESS"
            grievance.sla_due_at = now + timedelta(hours=16)
        elif lc == "ESCALATED":
            grievance.status = "ESCALATED"
            grievance.sla_due_at = now - timedelta(hours=6)
            db.add(
                AuditLog(
                    grievance_id=grievance.id,
                    actor_role="ADMIN",
                    actor_name="Zonal Officer (Demo)",
                    event_type="GRIEVANCE_ESCALATED",
                    previous_status="ASSIGNED",
                    new_status="ESCALATED",
                    summary="Escalated due to recurring public health risk reports.",
                    created_at=now - timedelta(hours=12),
                )
            )
        elif lc in ("RESOLVED", "REOPENED"):
            res_time = created_at + timedelta(hours=sample.get("resolution_hours", 24))
            dept = dept_map[sample["dept_code"]]
            db.add(
                ResolutionRecord(
                    grievance_id=grievance.id,
                    department_id=dept.id,
                    officer_name="Field Engineer (Demo)",
                    action_taken="Field team inspected the site, completed corrective repair work, and verified service restoration.",
                    evidence_summary="Work order log #WO-2026 and post-repair inspection checklist attached.",
                    evidence_reference=f"https://evidence.example.gov/{grievance.tracking_id}/report.pdf",
                    resolution_status="RESOLVED",
                    resolved_at=res_time,
                )
            )
            grievance.status = "RESOLVED"
            db.add(
                AuditLog(
                    grievance_id=grievance.id,
                    actor_role="OFFICER",
                    actor_name="Field Engineer (Demo)",
                    event_type="RESOLUTION_SUBMITTED",
                    previous_status="ASSIGNED",
                    new_status="RESOLVED",
                    summary="Resolution record and supporting evidence submitted.",
                    created_at=res_time,
                )
            )
            if "feedback" in sample:
                rating, satisfied, comment, act = sample["feedback"]
                db.add(
                    CitizenFeedback(
                        grievance_id=grievance.id,
                        rating=rating,
                        is_satisfied=satisfied,
                        comment=comment,
                        action_requested=act,
                        submitted_at=res_time + timedelta(hours=5),
                    )
                )
                if lc == "REOPENED":
                    grievance.status = "REOPENED"
                    grievance.reopen_count = 1
                    grievance.sla_due_at = now - timedelta(hours=4)
                    db.add(
                        AuditLog(
                            grievance_id=grievance.id,
                            actor_role="CITIZEN",
                            actor_name=grievance.citizen_name,
                            event_type="GRIEVANCE_REOPENED",
                            previous_status="RESOLVED",
                            new_status="REOPENED",
                            summary=f"Citizen reported unsatisfactory resolution: {comment}",
                            created_at=res_time + timedelta(hours=5),
                        )
                    )

        db.commit()
