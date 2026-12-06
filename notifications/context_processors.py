def notification_badge(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    qs = user.notifications.all()
    return {"unread_notifications": qs.filter(is_read=False).count(), "latest_notifications": qs[:5]}
