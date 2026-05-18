from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from .models import (
    DayOfWeek,
    Classroom,
    Subject,
    Teacher,
    StudentClass,
    SubjectLoad,
    BellSchedule,
    ScheduleEntry,
)
from .forms import (
    DayOfWeekForm,
    ClassroomForm,
    SubjectForm,
    TeacherForm,
    StudentClassForm,
    SubjectLoadForm,
    BellScheduleForm,
    ScheduleEntryForm,
)
from .decorators import admin_required
from .solver import ScheduleSolver


@login_required
def dashboard(request):
    stats = {
        "classes": StudentClass.objects.count(),
        "teachers": Teacher.objects.count(),
        "subjects": Subject.objects.count(),
        "classrooms": Classroom.objects.count(),
        "schedule_entries": ScheduleEntry.objects.count(),
        "subject_loads": SubjectLoad.objects.count(),
    }
    schedule = ScheduleEntry.objects.select_related(
        "day", "student_class", "teacher", "subject", "classroom"
    ).all()[:50]
    return render(
        request,
        "timetable/dashboard.html",
        {
            "stats": stats,
            "schedule": schedule,
            "title": "Главная",
        },
    )


ENTITY_CONFIG = {
    "dayofweek": {
        "model": DayOfWeek,
        "form": DayOfWeekForm,
        "name": "дня недели",
        "plural": "Дни недели",
    },
    "classroom": {
        "model": Classroom,
        "form": ClassroomForm,
        "name": "аудитории",
        "plural": "Аудитории",
    },
    "subject": {
        "model": Subject,
        "form": SubjectForm,
        "name": "дисциплины",
        "plural": "Дисциплины",
    },
    "teacher": {
        "model": Teacher,
        "form": TeacherForm,
        "name": "преподавателя",
        "plural": "Преподаватели",
    },
    "studentclass": {
        "model": StudentClass,
        "form": StudentClassForm,
        "name": "класса",
        "plural": "Классы",
    },
    "subjectload": {
        "model": SubjectLoad,
        "form": SubjectLoadForm,
        "name": "нагрузки",
        "plural": "Учебная нагрузка",
    },
    "bellschedule": {
        "model": BellSchedule,
        "form": BellScheduleForm,
        "name": "звонка",
        "plural": "Расписание звонков",
    },
    "scheduleentry": {
        "model": ScheduleEntry,
        "form": ScheduleEntryForm,
        "name": "записи расписания",
        "plural": "Расписание",
    },
}


@login_required
def entity_list(request, entity_type):
    cfg = ENTITY_CONFIG.get(entity_type)
    if not cfg:
        messages.error(request, "Неизвестный тип сущности")
        return redirect("dashboard")
    model = cfg["model"]
    objects_list = model.objects.all()
    if entity_type == "scheduleentry":
        objects_list = objects_list.select_related(
            "day", "student_class", "teacher", "subject", "classroom"
        )
    if entity_type == "teacher":
        objects_list = objects_list.prefetch_related(
            "subjects", "working_days"
        )
    if entity_type == "subjectload":
        objects_list = objects_list.select_related("student_class", "subject")
    paginator = Paginator(objects_list, 25)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    return render(
        request,
        "timetable/entity_list.html",
        {
            "page_obj": page_obj,
            "entity_type": entity_type,
            "title": cfg["plural"],
        },
    )


@login_required
@admin_required
def entity_create(request, entity_type):
    cfg = ENTITY_CONFIG.get(entity_type)
    if not cfg:
        messages.error(request, "Неизвестный тип сущности")
        return redirect("dashboard")
    if request.method == "POST":
        form = cfg["form"](request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request, f'{cfg["name"].capitalize()} успешно добавлен(а)'
            )
            return redirect("entity_list", entity_type=entity_type)
    else:
        form = cfg["form"]()
    return render(
        request,
        "timetable/entity_form.html",
        {
            "form": form,
            "entity_type": entity_type,
            "title": f'Добавление {cfg["name"]}',
        },
    )


@login_required
@admin_required
def entity_update(request, entity_type, pk):
    cfg = ENTITY_CONFIG.get(entity_type)
    if not cfg:
        messages.error(request, "Неизвестный тип сущности")
        return redirect("dashboard")
    obj = get_object_or_404(cfg["model"], pk=pk)
    if request.method == "POST":
        form = cfg["form"](request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(
                request, f'{cfg["name"].capitalize()} успешно изменён(а)'
            )
            return redirect("entity_list", entity_type=entity_type)
    else:
        form = cfg["form"](instance=obj)
    return render(
        request,
        "timetable/entity_form.html",
        {
            "form": form,
            "entity_type": entity_type,
            "title": f'Редактирование {cfg["name"]}',
        },
    )


@login_required
@admin_required
def entity_delete(request, entity_type, pk):
    cfg = ENTITY_CONFIG.get(entity_type)
    if not cfg:
        messages.error(request, "Неизвестный тип сущности")
        return redirect("dashboard")
    obj = get_object_or_404(cfg["model"], pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(
            request, f'{cfg["name"].capitalize()} успешно удалён(а)'
        )
        return redirect("entity_list", entity_type=entity_type)
    return render(
        request,
        "timetable/entity_confirm_delete.html",
        {
            "object": obj,
            "entity_type": entity_type,
            "title": f'Удаление {cfg["name"]}',
        },
    )


@login_required
def run_solver(request):
    existing_count = ScheduleEntry.objects.count()
    if request.method == "POST":
        solver = ScheduleSolver()
        try:
            success = solver.solve()
        except RuntimeError as e:
            return render(
                request,
                "timetable/solver_error.html",
                {
                    "fail_reason": "Решатель не уложился в отведённое время.",
                    "diagnostics": [str(e)],
                    "title": "Ошибка построения расписания",
                },
            )
        except Exception as e:
            return render(
                request,
                "timetable/solver_error.html",
                {
                    "fail_reason": "Внутренняя ошибка решателя.",
                    "diagnostics": [f"{type(e).__name__}: {e}"],
                    "title": "Ошибка построения расписания",
                },
            )
        if success:
            ScheduleEntry.objects.all().delete()
            entries = []
            for item in solver.solution:
                entries.append(
                    ScheduleEntry(
                        day=item["day"],
                        lesson_number=item["lesson_number"],
                        student_class=item["class"],
                        teacher=item["teacher"],
                        subject=item["subject"],
                        classroom=item["classroom"],
                    )
                )
            ScheduleEntry.objects.bulk_create(entries)
            messages.success(
                request,
                f"Расписание успешно построено! Создано {len(entries)} записей.",
            )
            return redirect("schedule_view")
        else:
            return render(
                request,
                "timetable/solver_error.html",
                {
                    "fail_reason": solver.fail_reason,
                    "diagnostics": solver.diagnostics,
                    "title": "Ошибка построения расписания",
                },
            )
    return render(
        request,
        "timetable/solver_confirm.html",
        {
            "existing_count": existing_count,
            "title": "Подтверждение запуска",
        },
    )


@login_required
def schedule_view(request):
    days = list(DayOfWeek.objects.all().order_by("order"))
    classes = list(StudentClass.objects.all())
    entries = ScheduleEntry.objects.select_related(
        "day", "student_class", "teacher", "subject", "classroom"
    ).all()
    lesson_numbers = list(
        BellSchedule.objects.values_list("lesson_number", flat=True)
        .distinct()
        .order_by("lesson_number")
    )
    if not lesson_numbers:
        lesson_numbers = list(range(1, 7))

    schedule_matrix = {}
    for entry in entries:
        cid = entry.student_class.id
        did = entry.day.id
        ln = entry.lesson_number
        if cid not in schedule_matrix:
            schedule_matrix[cid] = {}
        if did not in schedule_matrix[cid]:
            schedule_matrix[cid][did] = {}
        schedule_matrix[cid][did][ln] = entry

    return render(
        request,
        "timetable/schedule_view.html",
        {
            "days": days,
            "classes": classes,
            "schedule_matrix": schedule_matrix,
            "lesson_numbers": lesson_numbers,
            "title": "Просмотр расписания",
        },
    )
