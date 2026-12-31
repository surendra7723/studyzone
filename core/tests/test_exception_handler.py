from django.test import SimpleTestCase
from rest_framework.exceptions import NotAuthenticated, ValidationError
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from core.exceptions.handlers import custom_exception_handler


class ExceptionHandlerTests(SimpleTestCase):
    def setUp(self):
        self.request = APIRequestFactory().get("/")

    def test_validation_error_has_consistent_envelope_and_field_errors(self):
        response = custom_exception_handler(
            ValidationError({"title": ["This field is required."]}),
            {"request": self.request, "view": APIView()},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data,
            {
                "title": ["This field is required."],
                "success": False,
                "message": "title: This field is required.",
                "errors": {"title": ["This field is required."]},
            },
        )

    def test_authentication_error_uses_detail_as_message(self):
        response = custom_exception_handler(
            NotAuthenticated(),
            {"request": self.request, "view": APIView()},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["success"], False)
        self.assertEqual(response.data["message"], "Authentication credentials were not provided.")
        self.assertIn("detail", response.data["errors"])

    def test_unhandled_exceptions_are_left_for_django(self):
        response = custom_exception_handler(
            RuntimeError("internal failure"),
            {"request": self.request, "view": APIView()},
        )

        self.assertIsNone(response)
