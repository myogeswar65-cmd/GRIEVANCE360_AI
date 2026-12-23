// Power Query M script for Power BI Desktop — GRIEVANCE360 AI Live Data
// Usage: Power BI Desktop -> Home -> Get Data -> Blank Query -> Advanced Editor -> Paste

let
    BaseUrl = "http://localhost:8000/api/v1/export",
    Source = Csv.Document(
        Web.Contents(BaseUrl & "/grievances.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(
        PromotedHeaders,
        {
            {"tracking_id", type text},
            {"locality", type text},
            {"ward", type text},
            {"latitude", type number},
            {"longitude", type number},
            {"status", type text},
            {"priority_level", type text},
            {"priority_score", type number},
            {"predicted_category", type text},
            {"classification_confidence", type number},
            {"detected_language", type text},
            {"input_mode", type text},
            {"department_code", type text},
            {"assigned_department", type text},
            {"forwarding_status", type text},
            {"acknowledgement_status", type text},
            {"acknowledged_by", type text},
            {"acknowledged_at", type text},
            {"department_reference", type text},
            {"citizen_email_status", type text},
            {"is_overdue", type logical},
            {"reopen_count", Int64.Type},
            {"is_demo_seed", type logical},
            {"created_at", type text},
            {"sla_due_at", type text}
        }
    )
in
    TypedTable
