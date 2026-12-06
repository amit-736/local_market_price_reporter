from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import Role


def role_required(*roles):
    """Allow only signed-in users whose role is in `roles`. Admin passes every check."""

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.user.role == Role.ADMIN or request.user.role in roles:
                return view(request, *args, **kwargs)
            raise PermissionDenied("You do not have permission to open this page.")

        return wrapper

    return decorator


staff_required = role_required(Role.STAFF)
admin_required = role_required(Role.ADMIN)
