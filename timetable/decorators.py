from functools import wraps
from django.core.exceptions import PermissionDenied
from django.contrib import messages



def admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_superuser:
            messages.error(request, 'Доступ запрещён. Требуются права администратора.')
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return _wrapped
