from collections import defaultdict
from .models import SubjectLoad, Teacher, ScheduleEntry, BellSchedule, Classroom


class ScheduleSolver:
    def __init__(self):
        self.lessons = []
        self.schedule = {}
        self.teacher_busy = defaultdict(set)
        self.classroom_busy = defaultdict(set)
        self.class_busy = defaultdict(set)
        self.solution = None
        self.fail_reason = None
        self.diagnostics = []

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
        teachers = Teacher.objects.filter(subjects=subj).prefetch_related('working_days')
        for teacher in teachers:
            for day in teacher.working_days.all():
                classrooms = set()
                if subj.required_room_type == 'regular':
                    if cls_.main_classroom:
                        classrooms.add(cls_.main_classroom)
                else:
                    for cr in Classroom.objects.filter(room_type=subj.required_room_type):
                        classrooms.add(cr)
                for classroom in classrooms:
                    options.append((teacher, classroom, day))
        return options

    def count_options(self, lesson):
        return len(self.get_options_for_lesson(lesson))

    def get_available_lesson_number(self, day, teacher, classroom, class_):
        bells = BellSchedule.objects.filter(day=day).order_by('lesson_number')
        for bell in bells:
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
        if index >= len(self.lessons):
            return True
        lesson = self.lessons[index]
        options = self.get_options_for_lesson(lesson)
        for teacher, classroom, day in options:
            ln = self.get_available_lesson_number(day, teacher, classroom, lesson['class'])
            if ln is None:
                continue
            t_key = (teacher.id, day.id, ln)
            c_key = (classroom.id, day.id, ln)
            cl_key = (lesson['class'].id, day.id, ln)
            self.teacher_busy[t_key] = True
            self.classroom_busy[c_key] = True
            self.class_busy[cl_key] = True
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
            if (lesson['class'].id, day.id, ln) in self.schedule:
                del self.schedule[(lesson['class'].id, day.id, ln)]
        return False

    def pre_validate(self):
        diagnostics = []

        for lesson in self.lessons:
            subj = lesson['subject']
            cls_ = lesson['class']
            teachers = Teacher.objects.filter(subjects=subj)
            if not teachers.exists():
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
                matching = Classroom.objects.filter(room_type=subj.required_room_type)
                if not matching.exists():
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
        self.build_lesson_list()
        if not self.lessons:
            self.fail_reason = 'Нет данных об учебной нагрузке. Добавьте учебную нагрузку в редакторе знаний.'
            return False

        self.diagnostics = self.pre_validate()
        if self.diagnostics:
            self.fail_reason = 'Обнаружены проблемы в исходных данных:'
            return False

        try:
            self.lessons.sort(key=lambda x: self.count_options(x))
        except Exception:
            pass

        if self.backtrack(0):
            self.solution = list(self.schedule.values())
            self.solution.sort(key=lambda x: (x['day'].order, x['lesson_number']))
            return True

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
                f'• Проверьте учебную нагрузку: сумма часов может превышать '
                f'количество доступных слотов (дней × уроков)'
            )
        else:
            self.fail_reason = 'Не удалось построить расписание. Проверьте исходные данные.'
        return False
