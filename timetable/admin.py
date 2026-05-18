from django.contrib import admin
from .models import (
    DayOfWeek, Classroom, Subject, Teacher, StudentClass,
    SubjectLoad, BellSchedule, ScheduleEntry
)


@admin.register(DayOfWeek)
class DayOfWeekAdmin(admin.ModelAdmin):
    list_display = ['name', 'order']


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ['number', 'room_type', 'capacity']
    list_filter = ['room_type']


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'lesson_type', 'required_room_type']


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'subjects_list', 'working_days_list']
    filter_horizontal = ['subjects', 'working_days']

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('subjects', 'working_days')

    def subjects_list(self, obj):
        return ', '.join(s.name for s in obj.subjects.all())
    subjects_list.short_description = 'Дисциплины'

    def working_days_list(self, obj):
        return ', '.join(d.name for d in obj.working_days.all())
    working_days_list.short_description = 'Рабочие дни'


@admin.register(StudentClass)
class StudentClassAdmin(admin.ModelAdmin):
    list_display = ['name', 'main_classroom']


@admin.register(SubjectLoad)
class SubjectLoadAdmin(admin.ModelAdmin):
    list_display = ['student_class', 'subject', 'weekly_hours']
    list_filter = ['student_class']


@admin.register(BellSchedule)
class BellScheduleAdmin(admin.ModelAdmin):
    list_display = ['day', 'lesson_number', 'start_time', 'end_time']
    list_filter = ['day']


@admin.register(ScheduleEntry)
class ScheduleEntryAdmin(admin.ModelAdmin):
    list_display = ['day', 'lesson_number', 'student_class', 'teacher', 'subject', 'classroom']
    list_filter = ['day', 'student_class']
