# GRIEVANCE360 AI — n8n Integration Setup

## 1. Import the workflow
1. Open n8n and choose **Workflows → Import from File**.
2. Select [`grievance360_approval_workflow.json`](./grievance360_approval_workflow.json).
3. Configure SMTP credentials on the **Email Department** and **Email Citizen Notification** nodes (or replace with Slack/Teams/Webhook).
4. Copy the Production Webhook URL (e.g. `http://localhost:5678/webhook/grievance360-routing-approved`).
5. Activate the workflow.

## 2. Configure GRIEVANCE360 AI backend (`backend/.env`)
```env
N8N_WEBHOOK_URL=http://localhost:5678/webhook/grievance360-routing-approved
N8N_WEBHOOK_SECRET=your_shared_hmac_secret
PUBLIC_API_BASE_URL=http://localhost:8000/api/v1

# Optional: send citizen emails directly from FastAPI instead of n8n
EMAIL_ENABLED=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=you@example.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=you@example.com
SMTP_USE_TLS=true
```
Restart FastAPI after updating `.env`.

## 3. Event payload & signature
- Header `X-Grievance360-Event`: `grievance.routing.approved`, `grievance.routing.overridden`, or `grievance.routing.forwarded_retry`
- Header `X-Grievance360-Signature`: `sha256=<HMAC-SHA256 hex digest of raw body>`

## 4. Acknowledgement callback
n8n reports department receipt back to:
`POST /api/v1/integrations/n8n/acknowledge`
```json
{
  "tracking_id": "GRV-2026-1001",
  "status": "ACKNOWLEDGED",
  "acknowledged_by": "n8n Department Automation",
  "department_reference": "DEPT-REF-42",
  "note": "Email delivered to department inbox.",
  "email_sent": true,
  "email_recipient": "citizen@example.com"
}
```
If `N8N_WEBHOOK_SECRET` is configured, include either `X-Grievance360-Signature` (HMAC-SHA256) or `X-Admin-Token`.
