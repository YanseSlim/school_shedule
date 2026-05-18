from collections import defaultdict
import logging
import time
from .models import SubjectLoad, Teacher, ScheduleEntry, BellSchedule, Classroom, DayOfWeek, StudentClass

logger = logging.getLogger(__name__)


class ScheduleSolver:
    def __init__(self):
        self.lessons = []
        self.schedule = {}
        self.teacher_busy = defaultdict(set)
        self.classroom_busy = defaultdict(set)
        self.class_busy = defaultdict(set)
        self.class_lessons_per_day = defaultdict(int)
        self.solution = None
        self.fail_reason = None
        self.diagnostics = []
        self._start_time = 0
        self._max_duration = 10

    def _load_cache(self):
        logger.debug('Loading cache...')
        self._teachers_by_subject = {}
        for t in Teacher.objects.prefetch_related('subjects', 'working_days'):
            for s in t.subjects.all():
                self._teachers_by_subject.setdefault(s.id, []).append(t)
        logger.debug('Teachers by subject: %d subjects', len(self._teachers_by_subject))

        self._classrooms_by_type = defaultdict(list)
        for cr in Classroom.objects.all():
            self._classrooms_by_type[cr.room_type].append(cr)
        logger.debug('Classrooms by type: %d types', len(self._classrooms_by_type))

        self._days = list(DayOfWeek.objects.all().order_by('order'))
        self._bells_by_day = defaultdict(list)
        for b in BellSchedule.objects.all().order_by('lesson_number'):
            self._bells_by_day[b.day_id].append(b)
        logger.debug('Bells by day: %d days', len(self._bells_by_day))

        self._classes = {c.id: c for c in StudentClass.objects.all()}

        self._teacher_total_load = defaultdict(int)
        for load in SubjectLoad.objects.select_related('subject').all():
            for t in self._teachers_by_subject.get(load.subject_id, []):
                self._teacher_total_load[t.id] += load.weekly_hours

        logger.debug('Cache loaded: %d teachers, %d classrooms, %d days, %d classes',
                     Teacher.objects.count(), Classroom.objects.count(),
                     len(self._days), len(self._classes))

    def build_lesson_list(self):
        loads = SubjectLoad.objects.select_related('student_class', 'subject').all()
        for load in loads:
            for _ in range(load.weekly_hours):
                self.lessons.append({
                    'class': load.student_class,
                    'subject': load.subject,
                })

    def get_options_for_lesson(self, lesson):
        subj = lesson['subject']
        cls_ = lesson['class']
        options = []
        for teacher in self._teachers_by_subject.get(subj.id, []):
            for day in teacher.working_days.all():
                classrooms = set()
                if subj.required_room_type == 'regular':
                    if cls_.main_classroom:
                        classrooms.add(cls_.main_classroom)
                else:
                    for cr in self._classrooms_by_type.get(subj.required_room_type, []):
                        classrooms.add(cr)
                for classroom in classrooms:
                    options.append((teacher, classroom, day))
        return options

    def count_options(self, lesson):
        return len(self.get_options_for_lesson(lesson))

    def get_available_lesson_number(self, day, teacher, classroom, class_):
        for bell in self._bells_by_day.get(day.id, []):
            ln = bell.lesson_number
            t_key = (teacher.id, day.id, ln)
            c_key = (classroom.id, day.id, ln)
            cl_key = (class_.id, day.id, ln)
            if t_key not in self.teacher_busy and \
               c_key not in self.classroom_busy and \
               cl_key not in self.class_busy:
                return ln
        return None

    def backtrack(self, index):
        if time.time() - self._start_time > self._max_duration:
            raise RuntimeError(
                f'Превышено время ожидания ({self._max_duration} сек). '
                'Слишком много вариантов для перебора. '
                'Попробуйте уменьшить суммарную учебную нагрузку или '
                'проверить максимальное количество уроков в день для классов.'
            )
        if index >= len(self.lessons):
            return True
        lesson = self.lessons[index]
        options = self.get_options_for_lesson(lesson)
        for teacher, classroom, day in options:
            day_usage_key = (lesson['class'].id, day.id)
            if self.class_lessons_per_day[day_usage_key] >= lesson['class'].max_lessons_per_day:
                continue
            ln = self.get_available_lesson_number(day, teacher, classroom, lesson['class'])
            if ln is None:
                continue
            t_key = (teacher.id, day.id, ln)
            c_key = (classroom.id, day.id, ln)
            cl_key = (lesson['class'].id, day.id, ln)
            self.teacher_busy[t_key] = True
            self.classroom_busy[c_key] = True
            self.class_busy[cl_key] = True
            self.class_lessons_per_day[day_usage_key] += 1
            self.schedule[(lesson['class'].id, day.id, ln)] = {
                'teacher': teacher,
                'classroom': classroom,
                'subject': lesson['subject'],
                'class': lesson['class'],
                'day': day,
                'lesson_number': ln,
            }
            if self.backtrack(index + 1):
                return True
            del self.teacher_busy[t_key]
            del self.classroom_busy[c_key]
            del self.class_busy[cl_key]
            self.class_lessons_per_day[day_usage_key] -= 1
            if (lesson['class'].id, day.id, ln) in self.schedule:
                del self.schedule[(lesson['class'].id, day.id, ln)]
        return False

    def pre_validate(self):
        diagnostics = []

        slots_per_day = max(len(v) for v in self._bells_by_day.values()) if self._bells_by_day else 0
        total_days = len(self._days) if self._days else 0
        lesson_counts = defaultdict(int)
        for lesson in self.lessons:
            lesson_counts[lesson['class'].id] += 1

        for cls_id, total in lesson_counts.items():
            cls_ = self._classes.get(cls_id)
            if not cls_:
                continue
            effective_max = min(cls_.max_lessons_per_day, slots_per_day) if slots_per_day else cls_.max_lessons_per_day
            available = total_days * effective_max
            if total > available:
                diagnostics.append(
                    f'У класса «{cls_}» суммарная нагрузка {total} ч/нед превышает '
                    f'доступные слоты ({available} = {total_days} дн. x {effective_max} ур./день).'
                )

        if slots_per_day and total_days:
            teachers_qs = Teacher.objects.prefetch_related('working_days')
            for t in teachers_qs:
                total_load = self._teacher_total_load.get(t.id, 0)
                if total_load == 0:
                    continue
                working_days_count = t.working_days.count()
                if working_days_count == 0:
                    continue
                teacher_capacity = working_days_count * slots_per_day
                if total_load > teacher_capacity:
                    diagnostics.append(
                        f'Преподаватель «{t}» должен провести {total_load} уроков в неделю, '
                        f'но работает только {working_days_count} дн. ({teacher_capacity} слотов).'
                    )

        for lesson in self.lessons:
            subj = lesson['subject']
            cls_ = lesson['class']
            teachers = self._teachers_by_subject.get(subj.id, [])
            if not teachers:
                diagnostics.append(
                    f'На дисциплину «{subj}» не назначен ни один преподаватель. '
                    f'Добавьте преподавателя для «{subj}» в редакторе знаний.'
                )
                continue

            for teacher in teachers:
                if not teacher.working_days.exists():
                    diagnostics.append(
                        f'У преподавателя «{teacher}» не указаны рабочие дни. '
                        f'Укажите рабочие дни в редакторе знаний.'
                    )

            if subj.required_room_type != 'regular':
                matching = self._classrooms_by_type.get(subj.required_room_type, [])
                if not matching:
                    diagnostics.append(
                        f'Для дисциплины «{subj}» требуется аудитория типа '
                        f'«{subj.get_required_room_type_display()}», '
                        f'но таких аудиторий нет в базе.'
                    )
            else:
                if not cls_.main_classroom:
                    diagnostics.append(
                        f'У класса «{cls_}» не указана основная аудитория. '
                        f'Укажите основную аудиторию для класса в редакторе знаний.'
                    )

        return diagnostics

    def solve(self):
        self._start_time = time.time()
        logger.debug('Starting solver...')
        self._load_cache()
        self.build_lesson_list()
        logger.debug('Lesson list: %d lessons', len(self.lessons))
        if not self.lessons:
            self.fail_reason = 'Нет данных об учебной нагрузке. Добавьте учебную нагрузку в редакторе знаний.'
            return False

        self.diagnostics = self.pre_validate()
        if self.diagnostics:
            self.fail_reason = 'Обнаружены проблемы в исходных данных:'
            logger.warning('Pre-validation failed: %d issues', len(self.diagnostics))
            return False

        try:
            self.lessons.sort(key=lambda x: self.count_options(x))
            logger.debug('Lessons sorted by MRV')
        except Exception as e:
            logger.error('MRV sort failed: %s', e)

        logger.debug('Starting backtracking...')
        if self.backtrack(0):
            self.solution = list(self.schedule.values())
            self.solution.sort(key=lambda x: (x['day'].order, x['lesson_number']))
            logger.debug('Solution found: %d entries', len(self.solution))
            return True

        logger.warning('No solution found')
        first_lesson = self.lessons[0] if self.lessons else None
        if first_lesson:
            cls_name = first_lesson['class'].name
            subj_name = first_lesson['subject'].name
            self.fail_reason = (
                f'Не удалось построить расписание. Проблема возникла при назначении '
                f'урока «{subj_name}» для класса «{cls_name}». Возможные причины:\n'
                f'• Все преподаватели этой дисциплины заняты в каждой допустимой '
                f'комбинации день+урок\n'
                f'• Не хватает свободных аудиторий подходящего типа\n'
                f'• Достигнут лимит max_lessons_per_day для класса\n'
                f'• Проверьте учебную нагрузку: сумма часов может превышать '
                f'количество доступных слотов (дней × уроков)'
            )
        else:
            self.fail_reason = 'Не удалось построить расписание. Проверьте исходные данные.'
        return False
