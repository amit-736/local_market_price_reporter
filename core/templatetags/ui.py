from decimal import Decimal, InvalidOperation

from django import template
from django.utils.html import format_html

register = template.Library()

REPORT_BADGES = {
    "PENDING": ("badge-soft-warning", "fa-hourglass-half", "Pending review"),
    "ACTIVE": ("badge-soft-success", "fa-circle-check", "Approved"),
    "BLOCKED": ("badge-soft-danger", "fa-ban", "Blocked"),
    "INACTIVE": ("badge-soft-muted", "fa-trash-can", "Removed"),
}
COMPLAINT_BADGES = {
    "OPEN": ("badge-soft-warning", "fa-flag", "Open"),
    "UNDER_REVIEW": ("badge-soft-info", "fa-magnifying-glass", "Under review"),
    "RESOLVED": ("badge-soft-success", "fa-circle-check", "Resolved"),
    "DISMISSED": ("badge-soft-muted", "fa-circle-minus", "Dismissed"),
}
ACCOUNT_BADGES = {
    "ACTIVE": ("badge-soft-success", "fa-circle-check", "Active"),
    "BLOCKED": ("badge-soft-danger", "fa-ban", "Blocked"),
    "INACTIVE": ("badge-soft-muted", "fa-circle-pause", "Inactive"),
}


def _badge(mapping, value):
    css, icon, label = mapping.get(value, ("badge-soft-muted", "fa-circle", value))
    return format_html('<span class="badge-soft {}"><i class="fa-solid {}" aria-hidden="true"></i>{}</span>', css, icon, label)


@register.simple_tag
def report_status(value):
    return _badge(REPORT_BADGES, value)


@register.simple_tag
def complaint_status(value):
    return _badge(COMPLAINT_BADGES, value)


@register.simple_tag
def account_status(value):
    return _badge(ACCOUNT_BADGES, value)


@register.filter
def taka(value):
    """Format a number as BDT: ৳1,234.50 (drops .00)."""
    if value is None or value == "":
        return "—"
    try:
        d = Decimal(value).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return value
    s = f"{d:,.2f}"
    if s.endswith(".00"):
        s = s[:-3]
    return f"৳{s}"


@register.simple_tag(takes_context=True)
def active(context, *prefixes):
    """Return 'active' when the current URL name starts with one of the prefixes (namespace:name)."""
    match = getattr(context.get("request"), "resolver_match", None)
    if not match:
        return ""
    current = match.view_name
    return "active" if any(current == p or current.startswith(p.rstrip("*")) and p.endswith("*") for p in prefixes) else ""


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    """Keep the current querystring but replace some keys (used by pagination and filters)."""
    q = context["request"].GET.copy()
    for k, v in kwargs.items():
        if v in (None, ""):
            q.pop(k, None)
        else:
            q[k] = v
    return q.urlencode()


@register.filter
def pct(part, whole):
    try:
        return round(100 * float(part) / float(whole)) if float(whole) else 0
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


CATEGORY_ICONS = {
    "Rice & Grains": "fa-wheat-awn",
    "Vegetables": "fa-carrot",
    "Lentils & Pulses": "fa-seedling",
    "Cooking Oil": "fa-bottle-droplet",
    "Eggs, Fish & Meat": "fa-egg",
    "Spices": "fa-pepper-hot",
    "Sugar & Salt": "fa-cubes-stacked",
    "Dairy": "fa-cow",
    "Fruits": "fa-apple-whole",
}


@register.filter
def category_icon(category):
    """Icon for a Category object (its own icon) or a category name."""
    icon = getattr(category, "icon", None)
    if icon:
        return icon
    return CATEGORY_ICONS.get(str(category), "fa-basket-shopping")


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None
