from django.test import TestCase
from django.contrib.auth.models import User
from datetime import time
from .models import (
    DayOfWeek, Classroom, Subject, Teacher, StudentClass,
    SubjectLoad, BellSchedule, ScheduleEntry
)
from .solver import ScheduleSolver


class BaseSolverTest(TestCase):
    """Minimal valid data for solver tests."""

    @classmethod
    def setUpTestData(cls):
        cls.mon = DayOfWeek.objects.create(name='Пн', order=1)
        cls.tue = DayOfWeek.objects.create(name='Вт', order=2)
        cls.wed = DayOfWeek.objects.create(name='Ср', order=3)
        cls.thu = DayOfWeek.objects.create(name='Чт', order=4)
        cls.fri = DayOfWeek.objects.create(name='Пт', order=5)
        cls.all_days = [cls.mon, cls.tue, cls.wed, cls.thu, cls.fri]

        for d in cls.all_days:
            for ln in range(1, 7):
                BellSchedule.objects.create(
                    day=d, lesson_number=ln,
                    start_time=time(8, 0), end_time=time(8, 45)
                )

        cls.regular_room = Classroom.objects.create(
            number='101', room_type='regular', capacity=30
        )
        cls.gym = Classroom.objects.create(
            number='Gym', room_type='gym', capacity=50
        )
        cls.computer = Classroom.objects.create(
            number='202', room_type='computer', capacity=20
        )

        cls.math = Subject.objects.create(
            name='Математика', lesson_type='lecture',
            required_room_type='regular'
        )
        cls.pe = Subject.objects.create(
            name='Физкультура', lesson_type='practice',
            required_room_type='gym'
        )
        cls.cs = Subject.objects.create(
            name='Информатика', lesson_type='lab',
            required_room_type='computer'
        )

        cls.class_a = StudentClass.objects.create(
            name='5А', max_lessons_per_day=6, main_classroom=cls.regular_room
        )
        cls.class_b = StudentClass.objects.create(
            name='5Б', max_lessons_per_day=6, main_classroom=cls.regular_room
        )

        cls.teacher = Teacher.objects.create(full_name='Иванов И.И.')
        cls.teacher.subjects.add(cls.math, cls.pe, cls.cs)
        for d in cls.all_days:
            cls.teacher.working_days.add(d)

        SubjectLoad.objects.create(
            student_class=cls.class_a, subject=cls.math, weekly_hours=3
        )
        SubjectLoad.objects.create(
            student_class=cls.class_a, subject=cls.pe, weekly_hours=2
        )
        SubjectLoad.objects.create(
            student_class=cls.class_b, subject=cls.cs, weekly_hours=2
        )
        SubjectLoad.objects.create(
            student_class=cls.class_b, subject=cls.pe, weekly_hours=1
        )


class SolverSmokeTest(BaseSolverTest):

    def test_solver_succeeds_with_valid_data(self):
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertTrue(result)
        self.assertIsNotNone(solver.solution)
        self.assertEqual(len(solver.solution), 8)
        self.assertIsNone(solver.fail_reason)
        self.assertEqual(solver.diagnostics, [])

    def test_all_lessons_placed(self):
        solver = ScheduleSolver()
        solver.solve()
        placed = set()
        for entry in solver.solution:
            key = (entry['day'].id, entry['lesson_number'], entry['class'].id)
            self.assertNotIn(key, placed)
            placed.add(key)

    def test_no_teacher_conflicts(self):
        solver = ScheduleSolver()
        solver.solve()
        teacher_slots = set()
        for entry in solver.solution:
            key = (entry['teacher'].id, entry['day'].id, entry['lesson_number'])
            self.assertNotIn(key, teacher_slots)
            teacher_slots.add(key)

    def test_no_classroom_conflicts(self):
        solver = ScheduleSolver()
        solver.solve()
        room_slots = set()
        for entry in solver.solution:
            key = (entry['classroom'].id, entry['day'].id, entry['lesson_number'])
            self.assertNotIn(key, room_slots)
            room_slots.add(key)

    def test_respects_max_lessons_per_day(self):
        class_a = StudentClass.objects.create(
            name='6А', max_lessons_per_day=1, main_classroom=self.regular_room
        )
        SubjectLoad.objects.create(
            student_class=class_a, subject=self.math, weekly_hours=5
        )
        for d in self.all_days:
            BellSchedule.objects.create(
                day=d, lesson_number=7,
                start_time=time(9, 0), end_time=time(9, 45)
            )
        solver = ScheduleSolver()
        solver.solve()
        day_counts = {}
        for entry in solver.solution:
            cid = entry['class'].id
            did = entry['day'].id
            day_counts[(cid, did)] = day_counts.get((cid, did), 0) + 1
        for (cid, did), count in day_counts.items():
            if cid == class_a.id:
                self.assertLessEqual(count, 1)

    def test_respects_teacher_working_days(self):
        self.teacher.working_days.clear()
        self.teacher.working_days.add(self.mon, self.tue)
        solver = ScheduleSolver()
        solver.solve()
        for entry in solver.solution:
            if entry['teacher'].id == self.teacher.id:
                self.assertIn(entry['day'].id, [self.mon.id, self.tue.id])

    def test_regular_classroom_is_used(self):
        solver = ScheduleSolver()
        solver.solve()
        for entry in solver.solution:
            if entry['subject'].id == self.math.id:
                self.assertEqual(entry['classroom'].id, self.regular_room.id)

    def test_special_classroom_type(self):
        solver = ScheduleSolver()
        solver.solve()
        pe_entries = [e for e in solver.solution if e['subject'].id == self.pe.id]
        self.assertTrue(len(pe_entries) > 0)
        for entry in pe_entries:
            self.assertEqual(entry['classroom'].id, self.gym.id)


class SolverFailureTest(BaseSolverTest):

    def test_no_subject_loads(self):
        SubjectLoad.objects.all().delete()
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertFalse(result)
        self.assertIn('Нет данных', solver.fail_reason)

    def test_no_teacher_for_subject(self):
        self.teacher.subjects.remove(self.math)
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertFalse(result)
        self.assertIn('проблемы в исходных данных', solver.fail_reason)
        has_teacher_msg = any('преподаватель' in d.lower() for d in solver.diagnostics)
        self.assertTrue(has_teacher_msg)

    def test_teacher_no_working_days(self):
        self.teacher.working_days.clear()
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertFalse(result)
        self.assertIn('проблемы в исходных данных', solver.fail_reason)
        has_days_msg = any('рабочие дни' in d.lower() for d in solver.diagnostics)
        self.assertTrue(has_days_msg)

    def test_class_no_main_classroom(self):
        self.class_a.main_classroom = None
        self.class_a.save()
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertFalse(result)
        self.assertIn('проблемы в исходных данных', solver.fail_reason)
        has_room_msg = any('аудитори' in d.lower() for d in solver.diagnostics)
        self.assertTrue(has_room_msg)

    def test_missing_special_classroom(self):
        self.gym.delete()
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertFalse(result)
        self.assertIn('проблемы в исходных данных', solver.fail_reason)
        has_gym_msg = any('Спортзал' in d for d in solver.diagnostics)
        self.assertTrue(has_gym_msg)

    def test_load_exceeds_available_slots(self):
        load = SubjectLoad.objects.get(
            student_class=self.class_a, subject=self.math
        )
        load.weekly_hours = 300
        load.save()
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertFalse(result)
        self.assertIn('проблемы в исходных данных', solver.fail_reason)
        has_slots_msg = any('превыша' in d for d in solver.diagnostics)
        self.assertTrue(has_slots_msg)

    def test_multiple_diagnostics_collected(self):
        self.teacher.working_days.clear()
        self.class_a.main_classroom = None
        self.class_a.save()
        solver = ScheduleSolver()
        solver.solve()
        self.assertGreaterEqual(len(solver.diagnostics), 2)

    def test_no_teachers_at_all(self):
        Teacher.objects.all().delete()
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertFalse(result)
        self.assertIn('проблемы в исходных данных', solver.fail_reason)

    def test_zero_hours_load_adds_no_lessons(self):
        SubjectLoad.objects.create(
            student_class=self.class_b, subject=self.math, weekly_hours=0
        )
        solver = ScheduleSolver()
        solver._load_cache()
        solver.build_lesson_list()
        math_count = len([l for l in solver.lessons if l['subject'].id == self.math.id])
        self.assertEqual(math_count, 3)


class SolverTimeoutTest(BaseSolverTest):

    def test_times_out_on_large_load(self):
        self.teacher.subjects.clear()
        self.teacher.subjects.add(self.math)
        self.teacher.working_days.clear()
        for d in self.all_days:
            self.teacher.working_days.add(d)

        SubjectLoad.objects.all().delete()
        for i in range(5):
            cls = StudentClass.objects.create(
                name=f'Test{i}A', max_lessons_per_day=6,
                main_classroom=self.regular_room
            )
            SubjectLoad.objects.create(
                student_class=cls, subject=self.math, weekly_hours=6
            )
        solver = ScheduleSolver()
        solver._load_cache()
        solver.build_lesson_list()
        pre_errors = solver.pre_validate()
        self.assertFalse(pre_errors)
        import time
        start = time.time()
        with self.assertRaises(RuntimeError) as ctx:
            solver.backtrack(0)
        elapsed = time.time() - start
        self.assertLess(elapsed, 5)
        self.assertIn('Превышено время ожидания', str(ctx.exception))


class SolverEdgeCaseTest(BaseSolverTest):

    def test_single_lesson(self):
        SubjectLoad.objects.all().delete()
        SubjectLoad.objects.create(
            student_class=self.class_a, subject=self.math, weekly_hours=1
        )
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertTrue(result)
        self.assertEqual(len(solver.solution), 1)

    def test_exact_fit(self):
        SubjectLoad.objects.all().delete()
        SubjectLoad.objects.create(
            student_class=self.class_a, subject=self.math, weekly_hours=30
        )
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertTrue(result)
        self.assertEqual(len(solver.solution), 30)

    def test_solver_idempotent(self):
        solver1 = ScheduleSolver()
        solver1.solve()
        ids1 = [(e['class'].id, e['day'].id, e['lesson_number'], e['teacher'].id)
                for e in solver1.solution]

        solver2 = ScheduleSolver()
        solver2.solve()
        ids2 = [(e['class'].id, e['day'].id, e['lesson_number'], e['teacher'].id)
                for e in solver2.solution]

        self.assertEqual(len(ids1), len(ids2))

    def test_one_class_multiple_teachers_same_subject(self):
        teacher2 = Teacher.objects.create(full_name='Петров П.П.')
        teacher2.subjects.add(self.math)
        for d in self.all_days:
            teacher2.working_days.add(d)

        SubjectLoad.objects.all().delete()
        SubjectLoad.objects.create(
            student_class=self.class_a, subject=self.math, weekly_hours=10
        )
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertTrue(result)
        self.assertEqual(len(solver.solution), 10)

    def test_teacher_works_one_day(self):
        self.teacher.working_days.clear()
        self.teacher.working_days.add(self.mon)
        SubjectLoad.objects.all().delete()
        SubjectLoad.objects.create(
            student_class=self.class_a, subject=self.math, weekly_hours=6
        )
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertTrue(result)
        for entry in solver.solution:
            self.assertEqual(entry['day'].id, self.mon.id)

    def test_two_classes_same_subject_same_teacher(self):
        teacher2 = Teacher.objects.create(full_name='Петров П.П.')
        teacher2.subjects.add(self.math)
        for d in self.all_days:
            teacher2.working_days.add(d)

        SubjectLoad.objects.all().delete()
        SubjectLoad.objects.create(
            student_class=self.class_a, subject=self.math, weekly_hours=5
        )
        SubjectLoad.objects.create(
            student_class=self.class_b, subject=self.math, weekly_hours=5
        )
        solver = ScheduleSolver()
        result = solver.solve()
        self.assertTrue(result)
        self.assertEqual(len(solver.solution), 10)


class AccessControlTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(
            username='admin', email='admin@test.com', password='pass123'
        )
        cls.zavuch = User.objects.create_user(
            username='zavuch', email='zavuch@test.com', password='pass123'
        )
        cls.superuser = User.objects.create_superuser(
            username='super', email='super@test.com', password='pass123'
        )

    def setUp(self):
        self.client.logout()

    def test_dashboard_redirects_anonymous(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)

    def test_dashboard_allows_authenticated(self):
        self.client.force_login(self.zavuch)
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)

    def test_schedule_view_allows_zavuch(self):
        self.client.force_login(self.zavuch)
        response = self.client.get('/schedule/view/')
        self.assertEqual(response.status_code, 200)

    def test_create_denies_zavuch(self):
        self.client.force_login(self.zavuch)
        response = self.client.get('/subject/create/')
        self.assertEqual(response.status_code, 403)

    def test_create_allows_admin(self):
        self.client.force_login(self.admin)
        response = self.client.get('/subject/create/')
        self.assertEqual(response.status_code, 200)

    def test_create_allows_superuser(self):
        self.client.force_login(self.superuser)
        response = self.client.get('/subject/create/')
        self.assertEqual(response.status_code, 200)

    def test_update_denies_zavuch(self):
        self.client.force_login(self.zavuch)
        response = self.client.get('/subject/1/edit/')
        self.assertEqual(response.status_code, 403)

    def test_delete_denies_zavuch(self):
        self.client.force_login(self.zavuch)
        response = self.client.get('/subject/1/delete/')
        self.assertEqual(response.status_code, 403)

    def test_solver_confirm_allows_zavuch(self):
        self.client.force_login(self.zavuch)
        response = self.client.get('/solver/run/')
        self.assertEqual(response.status_code, 200)

    def test_solver_denies_anonymous(self):
        response = self.client.get('/solver/run/')
        self.assertEqual(response.status_code, 302)


class TeacherCapacityTest(BaseSolverTest):

    def test_teacher_overload_detected(self):
        self.teacher.working_days.clear()
        self.teacher.working_days.add(self.mon, self.tue)
        SubjectLoad.objects.create(
            student_class=self.class_b, subject=self.math, weekly_hours=5
        )
        solver = ScheduleSolver()
        solver._load_cache()
        solver.build_lesson_list()
        diagnostics = solver.pre_validate()
        has_capacity_msg = any('должен провести' in d for d in diagnostics)
        self.assertTrue(has_capacity_msg)

    def test_teacher_at_capacity_passes(self):
        self.teacher.working_days.clear()
        self.teacher.working_days.add(self.mon, self.tue, self.wed, self.thu, self.fri)
        SubjectLoad.objects.all().delete()
        SubjectLoad.objects.create(
            student_class=self.class_a, subject=self.math, weekly_hours=8
        )
        SubjectLoad.objects.create(
            student_class=self.class_b, subject=self.math, weekly_hours=8
        )
        solver = ScheduleSolver()
        solver._load_cache()
        solver.build_lesson_list()
        diagnostics = solver.pre_validate()
        has_capacity_msg = any('должен провести' in d for d in diagnostics)
        self.assertFalse(has_capacity_msg)

    def test_class_overload_detected_separate_from_teacher(self):
        self.teacher.working_days.clear()
        self.teacher.working_days.add(self.mon)
        self.class_a.max_lessons_per_day = 3
        self.class_a.save()
        SubjectLoad.objects.all().delete()
        SubjectLoad.objects.create(
            student_class=self.class_a, subject=self.math, weekly_hours=20
        )
        solver = ScheduleSolver()
        solver._load_cache()
        solver.build_lesson_list()
        diagnostics = solver.pre_validate()
        class_msgs = [d for d in diagnostics if 'суммарная нагрузка' in d]
        teacher_msgs = [d for d in diagnostics if 'должен провести' in d]
        self.assertTrue(len(class_msgs) > 0, 'Should flag class overload')
        self.assertTrue(len(teacher_msgs) > 0, 'Should flag teacher overload')
