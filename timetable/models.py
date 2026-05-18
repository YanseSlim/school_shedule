from django.db import models
from django.core.exceptions import ValidationError


class DayOfWeek(models.Model):
    name = models.CharField('День недели', max_length=20, unique=True)
    order = models.IntegerField('Порядковый номер', unique=True)

    class Meta:
        verbose_name = 'День недели'
        verbose_name_plural = 'Дни недели'
        ordering = ['order']

    def __str__(self):
        return self.name


class Classroom(models.Model):
    CLASSROOM_TYPES = [
        ('regular', 'Учебный кабинет'),
        ('gym', 'Спортзал'),
        ('computer', 'Компьютерный класс'),
        ('assembly', 'Актовый зал'),
        ('workshop', 'Мастерская'),
    ]
    number = models.CharField('Номер аудитории', max_length=10, unique=True)
    room_type = models.CharField('Тип аудитории', max_length=20, choices=CLASSROOM_TYPES)
    capacity = models.IntegerField('Вместимость')

    class Meta:
        verbose_name = 'Аудитория'
        verbose_name_plural = 'Аудитории'

    def __str__(self):
        return f'{self.number} ({self.get_room_type_display()})'


class Subject(models.Model):
    LESSON_TYPES = [
        ('lecture', 'Лекция'),
        ('practice', 'Практика'),
        ('seminar', 'Семинар'),
        ('lab', 'Лабораторная'),
    ]
    name = models.CharField('Название', max_length=100)
    lesson_type = models.CharField('Тип занятия', max_length=20, choices=LESSON_TYPES)
    required_room_type = models.CharField(
        'Требуемый тип аудитории', max_length=20,
        choices=Classroom.CLASSROOM_TYPES, default='regular'
    )

    class Meta:
        verbose_name = 'Дисциплина'
        verbose_name_plural = 'Дисциплины'

    def __str__(self):
        return f'{self.name} ({self.get_lesson_type_display()})'


class Teacher(models.Model):
    full_name = models.CharField('ФИО', max_length=150)
    subjects = models.ManyToManyField(Subject, verbose_name='Дисциплины')
    working_days = models.ManyToManyField(DayOfWeek, verbose_name='Рабочие дни')

    class Meta:
        verbose_name = 'Преподаватель'
        verbose_name_plural = 'Преподаватели'

    def __str__(self):
        return self.full_name


class StudentClass(models.Model):
    name = models.CharField('Название класса', max_length=50, unique=True)
    max_lessons_per_day = models.PositiveIntegerField(
        'Максимум уроков в день', default=8,
        help_text='Максимальное количество уроков для этого класса в один день'
    )
    main_classroom = models.ForeignKey(
        Classroom, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='Основная аудитория',
        limit_choices_to={'room_type': 'regular'}
    )

    class Meta:
        verbose_name = 'Класс'
        verbose_name_plural = 'Классы'

    def __str__(self):
        return self.name


class SubjectLoad(models.Model):
    student_class = models.ForeignKey(
        StudentClass, on_delete=models.CASCADE, verbose_name='Класс'
    )
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, verbose_name='Дисциплина')
    weekly_hours = models.IntegerField('Часов в неделю')

    class Meta:
        verbose_name = 'Учебная нагрузка'
        verbose_name_plural = 'Учебные нагрузки'
        unique_together = ('student_class', 'subject')

    def __str__(self):
        return f'{self.student_class} — {self.subject} ({self.weekly_hours} ч/н)'


class BellSchedule(models.Model):
    day = models.ForeignKey(DayOfWeek, on_delete=models.CASCADE, verbose_name='День недели')
    lesson_number = models.IntegerField('Номер урока')
    start_time = models.TimeField('Время начала')
    end_time = models.TimeField('Время окончания')

    class Meta:
        verbose_name = 'Расписание звонков'
        verbose_name_plural = 'Расписания звонков'
        unique_together = ('day', 'lesson_number')
        ordering = ['day', 'lesson_number']

    def __str__(self):
        return f'{self.day} — урок {self.lesson_number} ({self.start_time}-{self.end_time})'


class ScheduleEntry(models.Model):
    day = models.ForeignKey(DayOfWeek, on_delete=models.CASCADE, verbose_name='День недели')
    lesson_number = models.IntegerField('Номер урока')
    student_class = models.ForeignKey(
        StudentClass, on_delete=models.CASCADE, verbose_name='Класс'
    )
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, verbose_name='Преподаватель')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, verbose_name='Дисциплина')
    classroom = models.ForeignKey(
        Classroom, on_delete=models.CASCADE, verbose_name='Аудитория'
    )

    class Meta:
        verbose_name = 'Запись расписания'
        verbose_name_plural = 'Записи расписания'
        unique_together = ('day', 'lesson_number', 'student_class')
        ordering = ['day__order', 'lesson_number']

    def clean(self):
        errors = {}

        if self.teacher_id and self.subject_id:
            if not self.teacher.subjects.filter(id=self.subject_id).exists():
                errors['teacher'] = (
                    f'Преподаватель «{self.teacher}» не ведёт дисциплину '
                    f'«{self.subject}». Добавьте дисциплину преподавателю в редакторе знаний.'
                )

        if self.teacher_id and self.day_id:
            if not self.teacher.working_days.filter(id=self.day_id).exists():
                day_names = ', '.join(d.name for d in self.teacher.working_days.all())
                errors['day'] = (
                    f'Преподаватель «{self.teacher}» не работает в '
                    f'«{self.day}». Его рабочие дни: {day_names or "не указаны"}.'
                )

        if self.subject_id and self.classroom_id:
            if self.subject.required_room_type != self.classroom.room_type:
                errors['classroom'] = (
                    f'Дисциплина «{self.subject}» требует тип аудитории '
                    f'«{self.subject.get_required_room_type_display()}», '
                    f'а выбрана аудитория «{self.classroom}» типа '
                    f'«{self.classroom.get_room_type_display()}».'
                )

        if self.day_id and self.lesson_number is not None and self.teacher_id:
            q = ScheduleEntry.objects.filter(
                day=self.day, lesson_number=self.lesson_number, teacher=self.teacher
            )
            if self.pk:
                q = q.exclude(pk=self.pk)
            if q.exists():
                existing = q.first()
                errors['teacher'] = (
                    f'Преподаватель «{self.teacher}» уже занят в {self.day} '
                    f'на {self.lesson_number}-м уроке (класс {existing.student_class}).'
                )

        if self.day_id and self.lesson_number is not None and self.classroom_id:
            q = ScheduleEntry.objects.filter(
                day=self.day, lesson_number=self.lesson_number, classroom=self.classroom
            )
            if self.pk:
                q = q.exclude(pk=self.pk)
            if q.exists():
                existing = q.first()
                errors['classroom'] = (
                    f'Аудитория «{self.classroom}» уже занята в {self.day} '
                    f'на {self.lesson_number}-м уроке (класс {existing.student_class}).'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.student_class} — {self.subject} ({self.day}, ур.{self.lesson_number})'
