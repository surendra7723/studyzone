from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.tasks.models.tasks import Category, Task
from apps.pomodoro.models import Goal

User = get_user_model()


class TaskBulkOperationsApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice", password="StrongPass123!"
        )
        self.other_user = User.objects.create_user(
            username="bob", password="StrongPass123!"
        )
        self.client.force_authenticate(user=self.user)
        self.category = Category.objects.create(user=self.user, name="Work")

    def test_bulk_create_tasks(self):
        response = self.client.post(
            reverse("tasks:task-bulk-create"),
            [
                {
                    "title": "Task 1",
                    "category": self.category.id,
                    "priority": 1,
                },
                {
                    "title": "Task 2",
                    "category": self.category.id,
                    "priority": 2,
                },
            ],
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(Task.objects.count(), 2)
        self.assertEqual(Task.objects.filter(user=self.user).count(), 2)

    def test_bulk_create_validates_each_task(self):
        response = self.client.post(
            reverse("tasks:task-bulk-create"),
            [
                {
                    "title": "Task 1",
                    "category": self.category.id,
                    "priority": 1,
                },
                {
                    "title": "",
                    "category": self.category.id,
                    "priority": 2,
                },
            ],
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Task.objects.count(), 0)

    def test_bulk_create_assigns_user(self):
        response = self.client.post(
            reverse("tasks:task-bulk-create"),
            [{"title": "Task 1", "category": self.category.id, "priority": 1}],
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Task.objects.first().user, self.user)

    def test_bulk_update_tasks(self):
        task1 = Task.objects.create(
            user=self.user, category=self.category, title="Task 1", priority=1
        )
        task2 = Task.objects.create(
            user=self.user, category=self.category, title="Task 2", priority=2
        )
        response = self.client.patch(
            reverse("tasks:task-bulk-update"),
            [
                {"id": task1.id, "is_completed": True},
                {"id": task2.id, "is_completed": True},
            ],
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        task1.refresh_from_db()
        task2.refresh_from_db()
        self.assertTrue(task1.is_completed)
        self.assertTrue(task2.is_completed)

    def test_bulk_update_is_atomic_when_a_later_item_is_invalid(self):
        task = Task.objects.create(
            user=self.user, category=self.category, title="Task 1"
        )

        response = self.client.patch(
            reverse("tasks:task-bulk-update"),
            [
                {"id": task.id, "is_completed": True},
                {"id": task.id, "title": ""},
            ],
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        task.refresh_from_db()
        self.assertFalse(task.is_completed)

    def test_bulk_update_rejects_malformed_items(self):
        for item in (None, {"id": "not-an-integer"}):
            with self.subTest(item=item):
                response = self.client.patch(
                    reverse("tasks:task-bulk-update"),
                    [item],
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertFalse(response.data["success"])

    def test_bulk_update_validates_ownership(self):
        other_category = Category.objects.create(
            user=self.other_user, name="Other"
        )
        task = Task.objects.create(
            user=self.other_user, category=other_category, title="Other Task"
        )
        response = self.client.patch(
            reverse("tasks:task-bulk-update"),
            [{"id": task.id, "is_completed": True}],
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_bulk_delete_tasks(self):
        task1 = Task.objects.create(
            user=self.user, category=self.category, title="Task 1"
        )
        task2 = Task.objects.create(
            user=self.user, category=self.category, title="Task 2"
        )
        response = self.client.delete(
            reverse("tasks:task-bulk-delete"),
            {"ids": [task1.id, task2.id]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Task.objects.count(), 0)

    def test_bulk_delete_validates_ownership(self):
        other_category = Category.objects.create(
            user=self.other_user, name="Other"
        )
        task = Task.objects.create(
            user=self.other_user, category=other_category, title="Other Task"
        )
        response = self.client.delete(
            reverse("tasks:task-bulk-delete"),
            {"ids": [task.id]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Task.objects.count(), 1)

    def test_bulk_update_does_not_change_user(self):
        task = Task.objects.create(
            user=self.user, category=self.category, title="Task 1"
        )
        response = self.client.patch(
            reverse("tasks:task-bulk-update"),
            [{"id": task.id, "user": self.other_user.id}],
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        task.refresh_from_db()
        self.assertEqual(task.user, self.user)

    def test_bulk_delete_rejects_non_integer_ids(self):
        task = Task.objects.create(
            user=self.user, category=self.category, title="Task"
        )

        response = self.client.delete(
            reverse("tasks:task-bulk-delete"),
            {"ids": [task.id, "invalid"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        task.refresh_from_db()

    def test_bulk_operations_require_authentication(self):
        self.client.logout()
        response = self.client.post(
            reverse("tasks:task-bulk-create"), [], format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_task_cannot_reference_another_users_goal(self):
        other_goal = Goal.objects.create(
            user=self.other_user,
            title="Bob goal",
            target_date="2026-12-31",
        )

        response = self.client.post(
            reverse("tasks:task-list"),
            {
                "title": "Invalid task",
                "goal": other_goal.id,
                "estimated_pomodoros": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_task_create_rejects_unknown_fields(self):
        response = self.client.post(
            reverse("tasks:task-list"),
            {
                "title": "Task",
                "unexpected": "value",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unexpected", response.data["errors"])
        self.assertEqual(Task.objects.count(), 0)

    def test_task_action_rejects_request_body_fields(self):
        task = Task.objects.create(user=self.user, title="Task")

        response = self.client.post(
            reverse("tasks:task-complete", args=[task.id]),
            {"unexpected": "value"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        task.refresh_from_db()
        self.assertFalse(task.is_completed)

    def test_task_delete_rejects_request_body_fields(self):
        task = Task.objects.create(user=self.user, title="Task")

        response = self.client.delete(
            reverse("tasks:task-detail", args=[task.id]),
            {"unexpected": "value"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Task.objects.filter(pk=task.id).exists())

    def test_category_list_loads_task_counts_without_per_category_queries(self):
        second_category = Category.objects.create(user=self.user, name="Personal")
        Task.objects.create(user=self.user, category=self.category, title="Open")
        Task.objects.create(
            user=self.user,
            category=self.category,
            title="Done",
            is_completed=True,
        )
        Task.objects.create(
            user=self.user,
            category=second_category,
            title="Personal task",
        )

        with self.assertNumQueries(1):
            response = self.client.get(reverse("tasks:category-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        counts = {item["name"]: item["task_count"] for item in response.data}
        self.assertEqual(counts, {"Personal": 1, "Work": 2})

    def test_category_task_count_uses_a_single_aggregate_query(self):
        Task.objects.create(user=self.user, category=self.category, title="Open")
        Task.objects.create(
            user=self.user,
            category=self.category,
            title="Done",
            is_completed=True,
        )

        with self.assertNumQueries(1):
            response = self.client.get(
                reverse("tasks:category-task-count", args=[self.category.id])
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_tasks"], 2)
        self.assertEqual(response.data["completed_tasks"], 1)
        self.assertEqual(response.data["pending_tasks"], 1)
