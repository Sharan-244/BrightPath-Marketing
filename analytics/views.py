import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from analytics.forms import CampaignMetricForm, MetricCSVImportForm
from analytics.models import CampaignMetric
from analytics.services import build_analytics_report
from analytics.suggestions import generate_suggestions
from campaigns.models import CHANNEL_CHOICES, Campaign
from core.mixins import workspace_required
from core.utils import record_audit_log, safe_download_filename, sanitize_csv_cell


def _parse_date(raw: str) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


@workspace_required
def analytics_report(request):
    """Render full analytics report with date/campaign/channel filters and real vs demo isolation."""
    workspace = request.workspace
    start_date_str = request.GET.get("start_date", "").strip()
    end_date_str = request.GET.get("end_date", "").strip()
    campaign_param = request.GET.get("campaign", "").strip()
    channel = request.GET.get("channel", "").strip()
    requested_mode = request.GET.get("mode", "").strip()

    start_date = _parse_date(start_date_str)
    end_date = _parse_date(end_date_str)
    if start_date and end_date and end_date < start_date:
        messages.warning(
            request,
            "End date was earlier than start date; showing all dates instead.",
        )
        start_date = None
        end_date = None
        start_date_str = ""
        end_date_str = ""

    has_demo_records = CampaignMetric.objects.filter(
        workspace=workspace, is_demo=True
    ).exists() or Campaign.objects.filter(workspace=workspace, is_demo=True).exists()
    is_demo_view = requested_mode == "demo" and has_demo_records

    campaign_id = None
    if campaign_param.isdigit():
        candidate = Campaign.objects.filter(
            pk=int(campaign_param),
            workspace=workspace,
            is_demo=is_demo_view,
        ).first()
        if candidate:
            campaign_id = candidate.pk

    valid_channels = {c[0] for c in CHANNEL_CHOICES}
    if channel not in valid_channels:
        channel = ""

    report = build_analytics_report(
        workspace,
        start_date=start_date,
        end_date=end_date,
        campaign_id=campaign_id,
        channel=channel,
        is_demo_view=is_demo_view,
    )
    suggestions = generate_suggestions(
        workspace,
        report,
        is_demo_view=is_demo_view,
    )

    filter_campaigns = Campaign.objects.filter(
        workspace=workspace, is_demo=is_demo_view
    ).order_by("name")

    return render(
        request,
        "analytics/report.html",
        {
            "report": report,
            "suggestions": suggestions,
            "start_date": start_date_str,
            "end_date": end_date_str,
            "selected_campaign": campaign_id,
            "selected_channel": channel,
            "filter_campaigns": filter_campaigns,
            "channel_choices": CHANNEL_CHOICES,
            "has_demo_records": has_demo_records,
            "is_demo_view": is_demo_view,
        },
    )


@workspace_required
def metric_create(request):
    """Manually record performance metrics for a real workspace campaign."""
    workspace = request.workspace
    initial = {}
    campaign_param = request.GET.get("campaign")
    if campaign_param and campaign_param.isdigit():
        camp = Campaign.objects.filter(
            pk=int(campaign_param), workspace=workspace, is_demo=False
        ).first()
        if camp:
            initial["campaign"] = camp
            initial["channel"] = camp.channel

    if request.method == "POST":
        form = CampaignMetricForm(request.POST, workspace=workspace)
        if form.is_valid():
            metric = form.save(commit=False)
            metric.workspace = workspace
            metric.source_type = "manual"
            metric.is_demo = False
            metric.save()
            record_audit_log(
                workspace,
                request.user,
                "metric.created",
                f"Recorded manual metrics for campaign '{metric.campaign.name}' on {metric.date}.",
                target_type="CampaignMetric",
                target_id=metric.pk,
            )
            messages.success(
                request,
                f"Recorded manual metrics for '{metric.campaign.name}' ({metric.date}).",
            )
            return redirect("analytics:report")
    else:
        form = CampaignMetricForm(initial=initial, workspace=workspace)

    real_campaigns_exist = Campaign.objects.filter(
        workspace=workspace, is_demo=False
    ).exists()

    return render(
        request,
        "analytics/metric_form.html",
        {"form": form, "real_campaigns_exist": real_campaigns_exist},
    )


@workspace_required
def metric_import_csv(request):
    """Import campaign performance metrics from a validated CSV file."""
    workspace = request.workspace
    if request.method == "POST":
        form = MetricCSVImportForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded = form.cleaned_data["csv_file"]
            try:
                text = uploaded.read().decode("utf-8-sig")
            except UnicodeDecodeError:
                form.add_error("csv_file", "File must be UTF-8 encoded text.")
                return render(request, "analytics/metric_import.html", {"form": form})

            reader = csv.DictReader(io.StringIO(text))
            required_cols = {
                "campaign_name",
                "date",
                "channel",
                "spend",
                "impressions",
                "clicks",
                "visits",
                "leads",
                "conversions",
            }
            if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
                form.add_error(
                    "csv_file",
                    "Missing required CSV headers: " + ", ".join(sorted(required_cols)),
                )
                return render(request, "analytics/metric_import.html", {"form": form})

            campaigns_by_name = {
                c.name.strip().lower(): c
                for c in Campaign.objects.filter(workspace=workspace, is_demo=False)
            }
            valid_channels = {c[0] for c in CHANNEL_CHOICES}
            to_create = []
            errors = []

            for idx, row in enumerate(reader, start=2):
                if idx > 502:
                    errors.append("CSV import is limited to 500 rows per upload.")
                    break

                camp_name = (row.get("campaign_name") or "").strip().lower()
                campaign = campaigns_by_name.get(camp_name)
                if not campaign:
                    errors.append(
                        f"Row {idx}: Real campaign '{row.get('campaign_name', '')}' not found in your workspace."
                    )
                    continue

                metric_date = _parse_date(row.get("date") or "")
                if not metric_date:
                    errors.append(f"Row {idx}: Invalid date '{row.get('date', '')}' (expected YYYY-MM-DD).")
                    continue

                row_channel = (row.get("channel") or campaign.channel).strip().lower()
                if row_channel not in valid_channels:
                    errors.append(f"Row {idx}: Unsupported channel '{row_channel}'.")
                    continue

                try:
                    spend = Decimal((row.get("spend") or "0").strip())
                    if spend < Decimal("0.00"):
                        raise ValueError("negative spend")
                    impressions = int((row.get("impressions") or "0").strip())
                    clicks = int((row.get("clicks") or "0").strip())
                    visits = int((row.get("visits") or "0").strip())
                    leads = int((row.get("leads") or "0").strip())
                    conversions = int((row.get("conversions") or "0").strip())
                    if min(impressions, clicks, visits, leads, conversions) < 0:
                        raise ValueError("negative count")
                except (InvalidOperation, ValueError):
                    errors.append(f"Row {idx}: Numeric fields must be zero or positive numbers.")
                    continue

                to_create.append(
                    CampaignMetric(
                        workspace=workspace,
                        campaign=campaign,
                        date=metric_date,
                        channel=row_channel,
                        source_type="imported",
                        spend=spend,
                        impressions=impressions,
                        clicks=clicks,
                        visits=visits,
                        leads=leads,
                        conversions=conversions,
                        notes=(row.get("notes") or "")[:255],
                        is_demo=False,
                    )
                )

            if errors:
                for err in errors[:5]:
                    form.add_error("csv_file", err)
            elif not to_create:
                form.add_error("csv_file", "The CSV file contained no data rows.")
            else:
                with transaction.atomic():
                    CampaignMetric.objects.bulk_create(to_create)
                record_audit_log(
                    workspace,
                    request.user,
                    "metric.imported",
                    f"Imported {len(to_create)} campaign metric row(s) from CSV.",
                    target_type="CampaignMetric",
                )
                messages.success(
                    request,
                    f"Successfully imported {len(to_create)} metric row(s) labelled 'Imported CSV'.",
                )
                return redirect("analytics:report")
    else:
        form = MetricCSVImportForm()

    return render(
        request,
        "analytics/metric_import.html",
        {
            "form": form,
            "real_campaigns": Campaign.objects.filter(workspace=workspace, is_demo=False),
        },
    )


@workspace_required
def metric_delete(request, pk):
    """Confirm and delete a single metric entry owned by the workspace."""
    metric = get_object_or_404(CampaignMetric, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        metric_id = metric.pk
        camp_name = metric.campaign.name
        metric.delete()
        record_audit_log(
            request.workspace,
            request.user,
            "metric.deleted",
            f"Deleted metric entry #{metric_id} for '{camp_name}'.",
            target_type="CampaignMetric",
            target_id=metric_id,
        )
        messages.success(request, "Metric entry deleted.")
        return redirect("analytics:report")

    return render(
        request,
        "analytics/metric_confirm_delete.html",
        {"metric": metric},
    )


@workspace_required
def report_export_csv(request):
    """Export filtered analytics report safely as CSV with data source labels."""
    workspace = request.workspace
    start_date = _parse_date(request.GET.get("start_date", ""))
    end_date = _parse_date(request.GET.get("end_date", ""))
    campaign_param = request.GET.get("campaign", "").strip()
    channel = request.GET.get("channel", "").strip()
    is_demo_view = request.GET.get("mode", "").strip() == "demo"

    campaign_id = int(campaign_param) if campaign_param.isdigit() else None
    if channel not in {c[0] for c in CHANNEL_CHOICES}:
        channel = ""

    report = build_analytics_report(
        workspace,
        start_date=start_date,
        end_date=end_date,
        campaign_id=campaign_id,
        channel=channel,
        is_demo_view=is_demo_view,
    )

    filename = safe_download_filename(
        f"{workspace.name}-analytics-{'demo' if is_demo_view else 'real'}",
        fallback="analytics-report",
        ext="csv",
    )
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow(
        [
            "Workspace",
            "Data Scope",
            "Date Range Start",
            "Date Range End",
            "Currency",
        ]
    )
    writer.writerow(
        [
            sanitize_csv_cell(workspace.name),
            sanitize_csv_cell(report["data_origin_label"]),
            sanitize_csv_cell(start_date.isoformat() if start_date else "All dates"),
            sanitize_csv_cell(end_date.isoformat() if end_date else "All dates"),
            sanitize_csv_cell(workspace.currency),
        ]
    )
    writer.writerow([])
    writer.writerow(
        [
            "Date",
            "Campaign",
            "Channel",
            "Source Type",
            "Spend",
            "Impressions",
            "Clicks",
            "Visits",
            "Leads",
            "Conversions",
        ]
    )
    for m in report["metric_entries"]:
        writer.writerow(
            [
                sanitize_csv_cell(m.date.isoformat()),
                sanitize_csv_cell(m.campaign.name),
                sanitize_csv_cell(m.get_channel_display()),
                sanitize_csv_cell(m.get_source_type_display()),
                sanitize_csv_cell(str(m.spend)),
                sanitize_csv_cell(m.impressions),
                sanitize_csv_cell(m.clicks),
                sanitize_csv_cell(m.visits),
                sanitize_csv_cell(m.leads),
                sanitize_csv_cell(m.conversions),
            ]
        )

    record_audit_log(
        workspace,
        request.user,
        "analytics.exported",
        f"Exported analytics CSV ({'demo' if is_demo_view else 'real'} data).",
        target_type="AnalyticsExport",
    )
    return response
