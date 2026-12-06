"""checkValidity(): the evidence the staff/admin decision is based on (Recheck Information and
Remove Incorrect Info sequences). It only advises; the person decides."""
from datetime import timedelta

from django.db.models import Avg, Count

from .models import PriceReport

NEAR, FAR = 20, 40  # percent difference from the recent approved average


def check_validity(report):
    counts = report.get_verification_count()
    evidence_n = report.evidence.count()
    window_start = report.report_date - timedelta(days=30)
    ref = (
        PriceReport.objects.approved()
        .filter(product=report.product, report_date__gte=window_start, report_date__lte=report.report_date + timedelta(days=7))
        .exclude(pk=report.pk)
        .aggregate(avg=Avg("price"), n=Count("id"))
    )
    checks = []

    deviation = None
    if ref["n"]:
        deviation = round(100 * (float(report.price) - float(ref["avg"])) / float(ref["avg"]), 1)
        d = abs(deviation)
        level = "ok" if d <= NEAR else ("warn" if d <= FAR else "bad")
        direction = "above" if deviation > 0 else "below"
        checks.append((level, f"Price is {d}% {direction} the approved average of ৳{ref['avg']:.2f} "
                              f"({ref['n']} report{'s' if ref['n'] != 1 else ''} around that date)."))
    else:
        checks.append(("warn", "No approved prices around this date to compare with."))

    if report.status == PriceReport.Status.PENDING:
        pass  # votes open only after approval, so a pending report has none yet
    elif counts["total"] == 0:
        checks.append(("warn", "No community votes yet."))
    elif counts["accurate"] >= counts["inaccurate"]:
        checks.append(("ok", f"{counts['accurate']} of {counts['total']} votes say the price is accurate."))
    else:
        checks.append(("bad", f"{counts['inaccurate']} of {counts['total']} votes say the price is inaccurate."))

    if evidence_n:
        checks.append(("ok", f"{evidence_n} evidence photo{'s' if evidence_n != 1 else ''} attached. Compare the price on the photo."))
    else:
        checks.append(("warn", "No evidence photo attached."))

    open_complaints = report.complaints.filter(status__in=("OPEN", "UNDER_REVIEW")).count()
    if open_complaints:
        checks.append(("bad", f"{open_complaints} open complaint{'s' if open_complaints != 1 else ''} about this report."))

    bad = sum(1 for lvl, _ in checks if lvl == "bad")
    warn = sum(1 for lvl, _ in checks if lvl == "warn")
    if bad:
        verdict = ("bad", "Likely incorrect", "One or more checks failed. Reject or remove unless the evidence clearly shows the price.")
    elif warn >= 2:
        verdict = ("warn", "Needs a closer look", "There isn't much to confirm this price yet. Check the photo and description.")
    else:
        verdict = ("ok", "Looks valid", "The price is in line with other reports and the community agrees.")
    return {"checks": checks, "verdict": verdict, "deviation": deviation, "reference": ref, "counts": counts,
            "evidence_count": evidence_n}
