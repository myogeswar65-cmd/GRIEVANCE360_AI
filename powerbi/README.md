# GRIEVANCE360 AI — Power BI Live Data Setup

Connect Power BI Desktop directly to live application data in under 2 minutes.

## Live REST / CSV Endpoints
Start the FastAPI backend (`uvicorn app.main:app --reload --port 8000`) and use:

| Table | CSV (Recommended — 1-click) | JSON |
| --- | --- | --- |
| Grievances (with forwarding/ack/email) | `http://localhost:8000/api/v1/export/grievances.csv` | `http://localhost:8000/api/v1/export/grievances` |
| Resolutions | `http://localhost:8000/api/v1/export/resolutions.csv` | `http://localhost:8000/api/v1/export/resolutions` |
| Forwarding & Ack Audit | `http://localhost:8000/api/v1/export/forwarding.csv` | — |
| KPI Summary | — | `http://localhost:8000/api/v1/export/summary` |

## Connect in Power BI Desktop
1. Open **Power BI Desktop → Home → Get Data → Web**.
2. Paste `http://localhost:8000/api/v1/export/grievances.csv` and click **OK → Load**.
   - Alternatively paste [`grievance360_powerbi_query.pq`](./grievance360_powerbi_query.pq) into **Get Data → Blank Query → Advanced Editor** for automatic data types.
3. Repeat for `resolutions.csv` and `forwarding.csv`.
4. Create a relationship on `tracking_id` (`grievances` 1:* `resolutions`, 1:1 `forwarding`).
5. Click **Refresh** anytime after approving/resolving grievances in GRIEVANCE360 AI to pull live updates.

## Recommended Hackathon Visuals
- **KPI Cards:** Total Grievances, Overdue, Forwarded (`forwarding_status` IN `FORWARDED`/`ACKNOWLEDGED`), Dept. Acknowledged, Citizen Emails Sent
- **Bar Chart:** Complaints by `assigned_department` (legend: `status`)
- **Map:** Plot `latitude` / `longitude` colored by `priority_level`
- **Donut Chart:** Intake by `detected_language` (`te`, `hi`, `en`)
- **Funnel / Matrix:** `status` vs `forwarding_status` vs `acknowledgement_status`
