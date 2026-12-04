# ICU Capacity Intelligence — Demo Roles & Access Policy

The application uses three backend-enforced roles. These are designed for a hospital capacity-planning workflow while keeping the project within its actual data boundary: the current dataset is historical, state-level Texas data, not live hospital census and not patient-level information.

## 1. System Administrator (`super_admin`)

**Hospital-system responsibility:** platform ownership, access governance and audit oversight.

Can:
- View the overall dashboard, forecast lab and model evaluation.
- Create accounts and assign one of the three supported roles.
- Review the security/audit trail for important system actions.
- Oversee approved aggregate dataset imports.
- View all team forecast runs and reports.
- Generate and download operational reports and bulk CSV exports.

Cannot use the application to make patient-care decisions. The role administers the software platform, not clinical treatment.

## 2. ICU Operations Manager (`staff`)

**Hospital-system responsibility:** operational capacity monitoring and planning.

Can:
- View utilization history, model evaluation and seven-day planning forecasts.
- Generate personal forecasts and review forecast runs created by the operations team.
- Upload and validate approved aggregate CSV datasets.
- Generate and download forecast-history reports.
- Export the aggregate source history and held-out backtest results.
- Review their own notifications.

Cannot create or promote accounts, view the security audit trail, or change system access policy.

## 3. Clinical Viewer (`user`)

**Hospital-system responsibility:** read access for clinicians, department leads or other authorized viewers who need capacity context.

Can:
- View the aggregate dashboard and model evaluation evidence.
- Run a personal historical planning simulation and save that user's own run.
- Review only their own forecast history and notifications.

Cannot:
- Upload or alter source datasets.
- Bulk-export source data or model backtest files.
- Generate operational report jobs.
- View other users' forecast runs or reports.
- Access Data & Operations, account administration or the audit trail.

Self-registration creates this role only. A System Administrator creates elevated roles from the Data & Operations workspace.

## 4. Demo credentials

| Role | Email | Password |
|---|---|---|
| System Administrator | `admin@icuinsight.com` | `Admin@ICU2026!` |
| ICU Operations Manager | `staff@icuinsight.com` | `Staff@ICU2026!` |
| Clinical Viewer | `user@icuinsight.com` | `User@ICU2026!` |

These credentials are seeded for local coursework demonstration only. Replace them, rotate the JWT secret, and configure secure cookies before any public deployment.

## 5. Defense demonstration sequence

1. Sign in as Clinical Viewer: show dashboard, model evaluation and personal forecast history; demonstrate that Data & Operations is not shown and that bulk export/report/upload requests are rejected by the API.
2. Sign in as ICU Operations Manager: show dataset explorer, server-side filters, CSV validation/import, team forecast history and background report generation.
3. Sign in as System Administrator: show account creation/role assignment and audit history; demonstrate that the API rejects user-management and audit requests from the other roles.

The roles operate over aggregate historical research data only. They do not provide access to individual patient records, current bed census or clinical decision workflows.
