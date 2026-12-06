import json

from django.conf import settings


def maps_settings(request):
    return {
        "GOOGLE_MAPS_API_KEY": settings.GOOGLE_MAPS_API_KEY,
        "DHAKA_BOUNDS_JSON": json.dumps(settings.DHAKA_DIVISION_BOUNDS),
        "DHAKA_CENTER_JSON": json.dumps(settings.DHAKA_DIVISION_CENTER),
    }
