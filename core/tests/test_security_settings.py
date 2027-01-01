import sentry_sdk
from django.conf import settings
from django.test import SimpleTestCase


class SecuritySettingsTests(SimpleTestCase):
    def test_refresh_tokens_rotate_and_are_blacklisted(self):
        self.assertTrue(settings.SIMPLE_JWT["ROTATE_REFRESH_TOKENS"])
        self.assertTrue(settings.SIMPLE_JWT["BLACKLIST_AFTER_ROTATION"])
        self.assertIn(
            "rest_framework_simplejwt.token_blacklist",
            settings.INSTALLED_APPS,
        )

    def test_auth_endpoints_have_scoped_throttle_rates(self):
        rates = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        for scope in (
            "auth_login",
            "auth_refresh",
            "auth_verify",
            "registration",
            "verification",
        ):
            with self.subTest(scope=scope):
                self.assertIn(scope, rates)

    def test_cors_is_explicit_and_disallows_wildcard_origins(self):
        self.assertFalse(settings.CORS_ALLOW_ALL_ORIGINS)
        for origin in (*settings.CORS_ALLOWED_ORIGINS, *settings.CSRF_TRUSTED_ORIGINS):
            with self.subTest(origin=origin):
                self.assertNotIn("*", origin)

    def test_sentry_does_not_collect_user_identity(self):
        self.assertFalse(
            sentry_sdk.get_client().options["data_collection"]["user_info"]
        )
