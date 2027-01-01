from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

from ..models import User


class AuthenticationSecurityApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="auth-security-user",
            password="StrongPass123!",
        )

    def test_refresh_rotates_and_blacklists_previous_token(self):
        token_response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": self.user.username, "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(token_response.status_code, status.HTTP_200_OK)
        original_refresh = token_response.data["refresh"]

        refresh_response = self.client.post(
            reverse("token_refresh"),
            {"refresh": original_refresh},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        rotated_refresh = refresh_response.data["refresh"]
        self.assertNotEqual(rotated_refresh, original_refresh)

        rotated_response = self.client.post(
            reverse("token_refresh"),
            {"refresh": rotated_refresh},
            format="json",
        )
        self.assertEqual(rotated_response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(rotated_response.data["refresh"], rotated_refresh)

        replay_response = self.client.post(
            reverse("token_refresh"),
            {"refresh": original_refresh},
            format="json",
        )
        self.assertEqual(replay_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_auth_endpoints_enforce_scoped_throttle_rates(self):
        rates = {
            **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
            "auth_login": "1/minute",
            "auth_refresh": "1/minute",
            "auth_verify": "1/minute",
            "registration": "1/minute",
            "verification": "1/minute",
        }
        endpoints = (
            (
                reverse("token_obtain_pair"),
                {"username": self.user.username, "password": "incorrect"},
            ),
            (reverse("token_refresh"), {"refresh": "invalid"}),
            (reverse("token_verify"), {"token": "invalid"}),
            (reverse("users-list"), {}),
            (reverse("users-verify-email"), {"token": "invalid"}),
        )

        with patch.object(ScopedRateThrottle, "THROTTLE_RATES", rates):
            for url, data in endpoints:
                with self.subTest(url=url):
                    cache.clear()
                    first_response = self.client.post(url, data, format="json")
                    self.assertNotEqual(
                        first_response.status_code,
                        status.HTTP_429_TOO_MANY_REQUESTS,
                    )
                    response = self.client.post(url, data, format="json")
                    self.assertEqual(
                        response.status_code,
                        status.HTTP_429_TOO_MANY_REQUESTS,
                    )
