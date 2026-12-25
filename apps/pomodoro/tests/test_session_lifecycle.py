from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.pomodoro.models import PomodoroSession, TaskSession
from apps.pomodoro.serializers import TaskSessionSerializer
from apps.tasks.models.tasks import Task

User = get_user_model()


class PomodoroSessionLifecycleTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="pomodoro_user", password="StrongPass123!"
        )
        self.client.force_authenticate(user=self.user)

    def create_session(self, session_type=PomodoroSession.SessionType.FOCUS):
        response = self.client.post(
            reverse("pomodoro:pomodoro-session-list"),
            {"session_type": session_type},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return PomodoroSession.objects.get(pk=response.data["id"])

    def test_create_rejects_client_managed_state(self):
        response = self.client.post(
            reverse("pomodoro:pomodoro-session-list"),
            {
                "session_type": "focus",
                "is_completed": True,
                "active_minutes": 25,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(PomodoroSession.objects.exists())

    def test_complete_records_server_timestamps_and_focus_duration(self):
        session = self.create_session()
        PomodoroSession.objects.filter(pk=session.pk).update(
            start_time=timezone.now() - timedelta(minutes=26)
        )

        response = self.client.post(
            reverse("pomodoro:pomodoro-session-complete", args=[session.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        session.refresh_from_db()
        self.assertTrue(session.is_completed)
        self.assertGreaterEqual(session.end_time, session.start_time)
        self.assertEqual(session.active_minutes, 26)
        self.assertEqual(session.break_minutes, 0)

    def test_complete_records_break_duration_for_break_session(self):
        session = self.create_session(PomodoroSession.SessionType.SHORT_BREAK)
        PomodoroSession.objects.filter(pk=session.pk).update(
            start_time=timezone.now() - timedelta(minutes=6)
        )

        response = self.client.post(
            reverse("pomodoro:pomodoro-session-complete", args=[session.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        session.refresh_from_db()
        self.assertTrue(session.is_completed)
        self.assertEqual(session.active_minutes, 0)
        self.assertEqual(session.break_minutes, 6)

    def test_complete_rounds_duration_to_nearest_minute(self):
        fixed_now = timezone.now()
        for elapsed_seconds, expected_minutes in (
            (29, 0),
            (30, 1),
            (59.9, 1),
        ):
            with self.subTest(elapsed_seconds=elapsed_seconds):
                session = self.create_session()
                PomodoroSession.objects.filter(pk=session.pk).update(
                    start_time=fixed_now - timedelta(seconds=elapsed_seconds)
                )

                with patch("apps.pomodoro.views.timezone.now", return_value=fixed_now):
                    response = self.client.post(
                        reverse(
                            "pomodoro:pomodoro-session-complete", args=[session.pk]
                        )
                    )

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["active_minutes"], expected_minutes)

    def test_completed_session_cannot_be_completed_again(self):
        session = self.create_session()
        self.client.post(
            reverse("pomodoro:pomodoro-session-complete", args=[session.pk])
        )

        response = self.client.post(
            reverse("pomodoro:pomodoro-session-complete", args=[session.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_cannot_complete_another_users_session(self):
        other_user = User.objects.create_user(
            username="other_user", password="StrongPass123!"
        )
        session = PomodoroSession.objects.create(user=other_user)

        response = self.client.post(
            reverse("pomodoro:pomodoro-session-complete", args=[session.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        session.refresh_from_db()
        self.assertFalse(session.is_completed)
        self.assertIsNone(session.end_time)

    def test_session_state_cannot_be_changed_with_patch(self):
        session = self.create_session()

        response = self.client.patch(
            reverse("pomodoro:pomodoro-session-detail", args=[session.pk]),
            {"is_completed": True, "active_minutes": 25},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        session.refresh_from_db()
        self.assertFalse(session.is_completed)
        self.assertEqual(session.active_minutes, 0)

    def test_task_session_serializer_rejects_other_users_task(self):
        other_user = User.objects.create_user(
            username="task_owner", password="StrongPass123!"
        )
        task = Task.objects.create(
            user=other_user,
            title="Other user's task",
            estimated_pomodoros=1,
        )
        session = self.create_session()
        serializer = TaskSessionSerializer(
            data={
                "task": task.pk,
                "pomodoro_session": session.pk,
                "duration_minutes": 25,
            }
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("task", serializer.errors)

    def test_task_session_api_filters_to_authenticated_user(self):
        task = Task.objects.create(
            user=self.user,
            title="My task",
            estimated_pomodoros=1,
        )
        session = self.create_session()
        response = self.client.post(
            reverse("pomodoro:task-session-list"),
            {
                "task": task.pk,
                "pomodoro_session": session.pk,
                "duration_minutes": 25,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(TaskSession.objects.count(), 1)

    def test_task_session_summary_requires_owned_task(self):
        other_user = User.objects.create_user(
            username="summary_owner", password="StrongPass123!"
        )
        task = Task.objects.create(
            user=other_user,
            title="Other task",
            estimated_pomodoros=2,
        )

        response = self.client.get(
            reverse("pomodoro:task-session-summary"),
            {"task": task.pk},
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
