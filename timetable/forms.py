from django import forms
from .models import (
    DayOfWeek, Classroom, Subject, Teacher, StudentClass,
    SubjectLoad, BellSchedule, ScheduleEntry
)


class DayOfWeekForm(forms.ModelForm):
    class Meta:
        model = DayOfWeek
        fields = '__all__'
        labels = {'name': 'Название', 'order': 'Порядковый номер'}


class ClassroomForm(forms.ModelForm):
    class Meta:
        model = Classroom
        fields = '__all__'
        labels = {'number': 'Номер', 'room_type': 'Тип', 'capacity': 'Вместимость'}


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = '__all__'
        labels = {
            'name': 'Название', 'lesson_type': 'Тип занятия',
            'required_room_type': 'Требуемый тип аудитории'
        }


class TeacherForm(forms.ModelForm):
    class Meta:
        model = Teacher
        fields = '__all__'
        labels = {'full_name': 'ФИО', 'subjects': 'Дисциплины', 'working_days': 'Рабочие дни'}
        widgets = {
            'subjects': forms.SelectMultiple(attrs={'size': 10}),
            'working_days': forms.CheckboxSelectMultiple,
        }


class StudentClassForm(forms.ModelForm):
    class Meta:
        model = StudentClass
        fields = '__all__'
        labels = {
            'name': 'Название',
            'max_lessons_per_day': 'Максимум уроков в день',
            'main_classroom': 'Основная аудитория',
        }


class SubjectLoadForm(forms.ModelForm):
    class Meta:
        model = SubjectLoad
        fields = '__all__'
        labels = {'student_class': 'Класс', 'subject': 'Дисциплина', 'weekly_hours': 'Часов в неделю'}


class BellScheduleForm(forms.ModelForm):
    class Meta:
        model = BellSchedule
        fields = '__all__'
        labels = {
            'day': 'День недели', 'lesson_number': 'Номер урока',
            'start_time': 'Время начала', 'end_time': 'Время окончания'
        }
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }


class ScheduleEntryForm(forms.ModelForm):
    class Meta:
        model = ScheduleEntry
        fields = '__all__'
        labels = {
            'day': 'День недели', 'lesson_number': 'Номер урока',
            'student_class': 'Класс', 'teacher': 'Преподаватель',
            'subject': 'Дисциплина', 'classroom': 'Аудитория'
        }
        widgets = {
            'subject': forms.Select(),
        }

    def clean(self):
        cleaned_data = super().clean()
        teacher = cleaned_data.get('teacher')
        subject = cleaned_data.get('subject')
        day = cleaned_data.get('day')
        classroom = cleaned_data.get('classroom')

        if teacher and subject and not teacher.subjects.filter(id=subject.id).exists():
            self.add_error('subject',
                f'Преподаватель «{teacher}» не ведёт дисциплину «{subject}». '
                f'Добавьте дисциплину преподавателю в редакторе знаний.'
            )

        if teacher and day and not teacher.working_days.filter(id=day.id).exists():
            days_list = ', '.join(d.name for d in teacher.working_days.all()) or 'не указаны'
            self.add_error('day',
                f'Преподаватель «{teacher}» не работает в «{day}». '
                f'Его рабочие дни: {days_list}.'
            )

        if subject and classroom and subject.required_room_type != classroom.room_type:
            self.add_error('classroom',
                f'Дисциплина «{subject}» требует тип аудитории '
                f'«{subject.get_required_room_type_display()}», а выбрана '
                f'«{classroom}» типа «{classroom.get_room_type_display()}».'
            )

        return cleaned_data
