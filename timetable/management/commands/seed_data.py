from django.core.management.base import BaseCommand
from timetable.models import DayOfWeek, Classroom, Subject, Teacher, StudentClass, SubjectLoad, BellSchedule


class Command(BaseCommand):
    help = 'Заполняет БД тестовыми данными'

    def handle(self, *args, **options):
        days_data = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота']
        days = []
        for i, name in enumerate(days_data, 1):
            d, _ = DayOfWeek.objects.get_or_create(name=name, defaults={'order': i})
            days.append(d)
        self.stdout.write(f'Создано {len(days)} дней недели')

        classrooms_data = [
            ('101', 'regular', 30), ('102', 'regular', 30), ('103', 'regular', 25),
            ('201', 'regular', 30), ('202', 'regular', 28), ('203', 'regular', 25),
            ('Спортзал', 'gym', 60), ('Компьютерный класс', 'computer', 20),
            ('Актовый зал', 'assembly', 100), ('Мастерская', 'workshop', 20),
        ]
        classrooms = []
        for num, rtype, cap in classrooms_data:
            c, _ = Classroom.objects.get_or_create(
                number=num, defaults={'room_type': rtype, 'capacity': cap}
            )
            classrooms.append(c)
        self.stdout.write(f'Создано {len(classrooms)} аудиторий')

        subjects_data = [
            ('Математика', 'lecture', 'regular'), ('Алгебра', 'practice', 'regular'),
            ('Русский язык', 'lecture', 'regular'), ('Литература', 'practice', 'regular'),
            ('Физика', 'lecture', 'regular'), ('Физика (лаб)', 'lab', 'regular'),
            ('Информатика', 'practice', 'computer'), ('Физкультура', 'practice', 'gym'),
            ('История', 'lecture', 'regular'), ('Английский язык', 'practice', 'regular'),
            ('Химия', 'lecture', 'regular'), ('Биология', 'lecture', 'regular'),
            ('Труд', 'practice', 'workshop'), ('ОБЖ', 'lecture', 'regular'),
        ]
        subjects = []
        for name, ltype, rtype in subjects_data:
            s, _ = Subject.objects.get_or_create(
                name=name, defaults={'lesson_type': ltype, 'required_room_type': rtype}
            )
            subjects.append(s)
        self.stdout.write(f'Создано {len(subjects)} дисциплин')

        teachers_data = [
            ('Иванов И.И.', ['Математика', 'Алгебра'], ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Петрова А.С.', ['Русский язык', 'Литература'], ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Сидоров В.В.', ['Физика', 'Физика (лаб)'], ['Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Козлова Е.Н.', ['Информатика'], ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Смирнов А.А.', ['Физкультура'], ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота']),
            ('Васильева О.И.', ['История', 'ОБЖ'], ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Николаев Д.К.', ['Английский язык'], ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Морозова Л.П.', ['Химия', 'Биология'], ['Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Зайцева Т.М.', ['Труд'], ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']),
            ('Белова И.В.', ['Математика', 'Алгебра'], ['Понедельник', 'Вторник', 'Среда', 'Пятница']),
        ]
        day_map = {d.name: d for d in days}
        subject_map = {s.name: s for s in subjects}
        for name, subj_names, day_names in teachers_data:
            t, _ = Teacher.objects.get_or_create(full_name=name)
            t.subjects.set([subject_map[s] for s in subj_names])
            t.working_days.set([day_map[d] for d in day_names])
            t.save()
        self.stdout.write(f'Создано {len(teachers_data)} преподавателей')

        classes_data = [
            ('5А', '101'), ('5Б', '102'), ('6А', '103'),
            ('7А', '201'), ('7Б', '202'), ('8А', '203'),
            ('9А', '101'), ('10А', '201'), ('11А', '202'),
        ]
        class_map_cr = {c.number: c for c in classrooms}
        student_classes = []
        for cname, cr_num in classes_data:
            sc, _ = StudentClass.objects.get_or_create(
                name=cname, defaults={'main_classroom': class_map_cr.get(cr_num)}
            )
            student_classes.append(sc)
        self.stdout.write(f'Создано {len(student_classes)} классов')

        loads = [
            ('5А', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 3), ('Литература', 1), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('ОБЖ', 1)]),
            ('5Б', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 3), ('Литература', 1), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('ОБЖ', 1)]),
            ('6А', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 2), ('Литература', 1), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('Биология', 1)]),
            ('7А', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 2), ('Литература', 1), ('Физика', 2), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('Информатика', 1)]),
            ('7Б', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 2), ('Литература', 1), ('Физика', 2), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('Информатика', 1)]),
            ('8А', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 2), ('Литература', 1), ('Физика', 2), ('Физика (лаб)', 1), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('Информатика', 1), ('Химия', 1)]),
            ('9А', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 2), ('Литература', 1), ('Физика', 2), ('Физика (лаб)', 1), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('Информатика', 1), ('Химия', 1), ('Биология', 1)]),
            ('10А', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 2), ('Литература', 1), ('Физика', 2), ('Физика (лаб)', 1), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('Информатика', 1), ('Труд', 1)]),
            ('11А', [('Математика', 2), ('Алгебра', 2), ('Русский язык', 2), ('Литература', 1), ('Физика', 1), ('Физкультура', 2), ('История', 1), ('Английский язык', 2), ('Информатика', 1), ('Биология', 1), ('Труд', 1)]),
        ]
        class_map = {c.name: c for c in student_classes}
        count = 0
        for cname, subj_loads in loads:
            for sname, hours in subj_loads:
                sl, created = SubjectLoad.objects.get_or_create(
                    student_class=class_map[cname],
                    subject=subject_map[sname],
                    defaults={'weekly_hours': hours}
                )
                if created:
                    count += 1
        self.stdout.write(f'Создано {count} записей учебной нагрузки')

        for day in days:
            for ln in range(1, 7):
                BellSchedule.objects.get_or_create(
                    day=day, lesson_number=ln,
                    defaults={
                        'start_time': f'{8+ln-1:02d}:00',
                        'end_time': f'{8+ln:02d}:45' if ln < 6 else '14:30'
                    }
                )
        self.stdout.write('Создано расписание звонков')

        self.stdout.write(self.style.SUCCESS('Тестовые данные успешно загружены!'))
