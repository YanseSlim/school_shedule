from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import redirect
from django.contrib import messages


def admin_required(view_func):
    decorated = user_passes_test(
        lambda u: u.is_active and u.is_staff,
        login_url='/login/'
    )(view_func)
    return decorated


def admin_or_teacher_required(view_func):
    decorated = user_passes_test(
        lambda u: u.is_active,
        login_url='/login/'
    )(view_func)
    return decorated
