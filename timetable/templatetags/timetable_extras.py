from django import template
from django.db import models
from django.core.paginator import Page

register = template.Library()


SKIP_FIELDS = {'id', 'classroom_ptr', 'studentclass_ptr'}


@register.filter
def get_fields_info(obj):
    if isinstance(obj, Page):
        object_list = obj.paginator.object_list
        if hasattr(object_list, 'model'):
            obj = object_list
        else:
            return []
    if not obj:
        return []
    model = obj.model
    result = []
    for field in model._meta.get_fields():
        if field.name in SKIP_FIELDS:
            continue
        if not field.concrete:
            continue
        if field.auto_created and not field.is_relation:
            continue
        if field.name.endswith('_ptr'):
            continue
        verbose = getattr(field, 'verbose_name', None) or field.name
        result.append((field.name, verbose))
    return result


@register.filter
def get_field_value(obj, field_name):
    field = obj._meta.get_field(field_name)
    if field.many_to_many:
        return ', '.join(str(x) for x in getattr(obj, field_name).all())
    if isinstance(field, models.ForeignKey):
        related = getattr(obj, field_name)
        return str(related) if related else '—'
    value = getattr(obj, field_name)
    if value is None:
        return '—'
    if hasattr(field, 'choices') and field.choices:
        return dict(field.choices).get(value, value)
    return value


@register.filter
def get_item(d, key):
    if d is None:
        return None
    return d.get(key)
