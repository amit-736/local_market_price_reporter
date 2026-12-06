import csv
import io
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Avg, Count, Max, Min, Q
from django.utils import timezone


class ReportSummary(models.Model):
    """Class diagram: ReportSummary (summaryId, startDate, endDate, totalReports, approvedReports,
    averageReportedPrice, generatedAt) with exportPDF() and exportCSV()."""

    start_date = models.DateField()
    end_date = models.DateField()
    total_reports = models.PositiveIntegerField(default=0)
    approved_reports = models.PositiveIntegerField(default=0)
    blocked_reports = models.PositiveIntegerField(default=0)
    pending_reports = models.PositiveIntegerField(default=0)
    removed_reports = models.PositiveIntegerField(default=0)
    average_reported_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    generated_at = models.DateTimeField(default=timezone.now)
    generated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self):
        return f"Report {self.start_date} to {self.end_date}"

    @property
    def summary_id(self):
        return self.pk

    # ---- data ------------------------------------------------------------
    def _reports(self):
        from price_reports.models import PriceReport

        return PriceReport.objects.filter(report_date__gte=self.start_date, report_date__lte=self.end_date)

    @classmethod
    def build(cls, start_date, end_date, generated_by=None):
        from price_reports.models import PriceReport

        summary = cls(start_date=start_date, end_date=end_date, generated_by=generated_by)
        qs = summary._reports()
        S = PriceReport.Status
        agg = qs.aggregate(
            total=Count("id"),
            approved=Count("id", filter=Q(status=S.ACTIVE)),
            blocked=Count("id", filter=Q(status=S.BLOCKED)),
            pending=Count("id", filter=Q(status=S.PENDING)),
            removed=Count("id", filter=Q(status=S.INACTIVE)),
            avg=Avg("price", filter=Q(status=S.ACTIVE)),
        )
        summary.total_reports = agg["total"]
        summary.approved_reports = agg["approved"]
        summary.blocked_reports = agg["blocked"]
        summary.pending_reports = agg["pending"]
        summary.removed_reports = agg["removed"]
        summary.average_reported_price = Decimal(agg["avg"]).quantize(Decimal("0.01")) if agg["avg"] is not None else None
        summary.save()
        return summary

    def product_breakdown(self):
        return (
            self._reports()
            .approved()
            .values("product__id", "product__name", "product__brand", "product__unit")
            .annotate(reports=Count("id"), avg=Avg("price"), low=Min("price"), high=Max("price"))
            .order_by("product__name")
        )

    def market_breakdown(self):
        return (
            self._reports()
            .approved()
            .values("market__id", "market__name", "market__area__name")
            .annotate(reports=Count("id"), avg=Avg("price"))
            .order_by("market__name")
        )

    # ---- exports ---------------------------------------------------------
    def export_csv(self):
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Local Market Price Reporter - Summary report"])
        w.writerow(["Period", f"{self.start_date} to {self.end_date}"])
        w.writerow(["Generated at", timezone.localtime(self.generated_at).strftime("%Y-%m-%d %H:%M")])
        w.writerow([])
        w.writerow(["Total price reports", self.total_reports])
        w.writerow(["Approved reports", self.approved_reports])
        w.writerow(["Blocked reports", self.blocked_reports])
        w.writerow(["Pending reports", self.pending_reports])
        w.writerow(["Removed reports", self.removed_reports])
        w.writerow(["Average approved price (BDT)", self.average_reported_price or ""])
        w.writerow([])
        w.writerow(["Product-wise prices (approved reports)"])
        w.writerow(["Product", "Brand", "Unit", "Reports", "Average (BDT)", "Lowest (BDT)", "Highest (BDT)"])
        for r in self.product_breakdown():
            w.writerow([r["product__name"], r["product__brand"], r["product__unit"], r["reports"],
                        f"{r['avg']:.2f}", f"{r['low']:.2f}", f"{r['high']:.2f}"])
        w.writerow([])
        w.writerow(["Market-wise prices (approved reports)"])
        w.writerow(["Market", "Area", "Reports", "Average (BDT)"])
        for r in self.market_breakdown():
            w.writerow([r["market__name"], r["market__area__name"], r["reports"], f"{r['avg']:.2f}"])
        return buf.getvalue()

    def export_pdf(self):
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
                                bottomMargin=18 * mm, title="Local Market Price Reporter - Summary report")
        styles = getSampleStyleSheet()
        green = colors.HexColor("#15803d")
        grid = colors.HexColor("#d4d8d4")
        story = [
            Paragraph("Local Market Price Reporter", styles["Title"]),
            Paragraph(f"Summary report: {self.start_date:%d %b %Y} to {self.end_date:%d %b %Y}", styles["Heading2"]),
            Paragraph(f"Generated {timezone.localtime(self.generated_at):%d %b %Y, %H:%M}. "
                      "Prices are community-reported, indicative prices in BDT, not official government prices.",
                      styles["Normal"]),
            Spacer(1, 6 * mm),
        ]

        def table(rows, widths):
            t = Table(rows, colWidths=widths, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), green),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, grid),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7f4")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            return t

        avg = f"{self.average_reported_price:.2f}" if self.average_reported_price is not None else "No data"
        story.append(table([
            ["Measure", "Value"],
            ["Total price reports", self.total_reports],
            ["Approved reports", self.approved_reports],
            ["Blocked reports", self.blocked_reports],
            ["Pending reports", self.pending_reports],
            ["Removed reports", self.removed_reports],
            ["Average approved price (BDT)", avg],
        ], [90 * mm, 60 * mm]))
        story += [Spacer(1, 6 * mm), Paragraph("Product-wise prices (approved reports)", styles["Heading3"])]
        rows = [["Product", "Unit", "Reports", "Avg", "Low", "High"]]
        for r in self.product_breakdown():
            name = r["product__name"] + (f" ({r['product__brand']})" if r["product__brand"] else "")
            rows.append([Paragraph(name, styles["BodyText"]), r["product__unit"], r["reports"],
                         f"{r['avg']:.2f}", f"{r['low']:.2f}", f"{r['high']:.2f}"])
        if len(rows) == 1:
            rows.append(["No approved reports in this period", "", "", "", "", ""])
        story.append(table(rows, [62 * mm, 24 * mm, 18 * mm, 22 * mm, 22 * mm, 22 * mm]))
        story += [Spacer(1, 6 * mm), Paragraph("Market-wise prices (approved reports)", styles["Heading3"])]
        rows = [["Market", "Area", "Reports", "Avg price"]]
        for r in self.market_breakdown():
            rows.append([Paragraph(r["market__name"], styles["BodyText"]), r["market__area__name"], r["reports"], f"{r['avg']:.2f}"])
        if len(rows) == 1:
            rows.append(["No approved reports in this period", "", "", ""])
        story.append(table(rows, [70 * mm, 50 * mm, 24 * mm, 26 * mm]))
        doc.build(story)
        return buf.getvalue()


class ActivityLog(models.Model):
    """Recent system activities shown on the admin dashboard."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=40)
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.description

    @classmethod
    def log(cls, actor, action, description):
        return cls.objects.create(actor=actor if getattr(actor, "pk", None) else None, action=action, description=description[:255])
