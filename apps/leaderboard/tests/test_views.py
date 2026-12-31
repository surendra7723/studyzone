"""Tests for Leaderboard views."""

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.leaderboard.models import (
    UserStreak,
    LeaderboardEntry,
    StreakFreeze,
)

User = get_user_model()


class LeaderboardApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="StrongPass123!")
        self.client = APIClient()
        refresh = RefreshToken.for_user(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_get_leaderboard(self):
        url = reverse('leaderboard:get-leaderboard')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('entries', response.data)

    def test_get_leaderboard_rejects_invalid_type(self):
        url = reverse('leaderboard:get-leaderboard')
        response = self.client.get(url, {'type': 'invalid'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_leaderboard_rejects_unknown_query_fields(self):
        response = self.client.get(
            reverse('leaderboard:get-leaderboard'), {'unexpected': 'value'}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('unexpected', response.data['errors'])

    def test_get_leaderboard_rejects_invalid_pagination(self):
        url = reverse('leaderboard:get-leaderboard')

        response = self.client.get(url, {'limit': 'many'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.get(url, {'limit': 0})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.get(url, {'offset': -1})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_user_rank(self):
        url = reverse('leaderboard:get-user-rank')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_get_nearby_users(self):
        url = reverse('leaderboard:get-nearby-users')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_get_streak_status(self):
        url = reverse('leaderboard:get-streak-status')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('current_streak', response.data)

    def test_use_streak_freeze(self):
        url = reverse('leaderboard:use-streak-freeze')
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])

    def test_use_streak_freeze_updates_streak_and_is_idempotent(self):
        url = reverse('leaderboard:use-streak-freeze')
        streak = UserStreak.objects.get(user=self.user)

        first_response = self.client.post(url)
        second_response = self.client.post(url)

        streak.refresh_from_db()
        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(streak.is_frozen)
        self.assertTrue(StreakFreeze.objects.filter(user=self.user).exists())

    def test_get_streak_history(self):
        url = reverse('leaderboard:get-streak-history')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_get_streak_history_rejects_invalid_days(self):
        url = reverse('leaderboard:get-streak-history')

        response = self.client.get(url, {'days': 'month'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.get(url, {'days': 366})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_milestones(self):
        url = reverse('leaderboard:get-milestones')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('milestones', response.data)

    def test_update_user_timezone(self):
        url = reverse('leaderboard:update-user-timezone')
        response = self.client.put(url, {'timezone': 'America/New_York'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['timezone'], 'America/New_York')

    def test_update_user_timezone_rejects_invalid_shapes_and_fields(self):
        url = reverse('leaderboard:update-user-timezone')
        for payload in (
            ["not-an-object"],
            {"timezone": "Invalid/Timezone"},
            {"timezone": "UTC", "unexpected": True},
        ):
            with self.subTest(payload=payload):
                response = self.client.put(url, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("error", response.data)


class LeaderboardUnauthenticatedTests(TestCase):
    def test_get_leaderboard_requires_auth(self):
        url = reverse('leaderboard:get-leaderboard')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
