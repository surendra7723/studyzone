"""User management views - Phase 4 Refactored."""
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiExample, OpenApiParameter
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from core.mixins import SoftDeleteMixin
from core.permissions import IsAuthenticatedAndActive, IsOwnerOrReadOnly
from core.serializers import validate_empty_input
from core.views import StrictModelViewSet
from ..models import UserProfile
from ..serializers import (
    ConfirmSocialLinkSerializer,
    FacebookAuthSerializer,
    GoogleAuthSerializer,
    LinkSocialAccountSerializer,
    ResendEmailVerificationSerializer,
    SocialAccountSerializer,
    UnlinkSocialAccountSerializer,
    UserProfileSerializer,
    UserRegistrationSerializer,
    UserSerializer,
    VerifyEmailSerializer,
    VerifyPhoneSerializer,
)

User = get_user_model()


@extend_schema_view(
    list=extend_schema(summary="Get current user profile", tags=["Users"]),
    create=extend_schema(summary="Register new user", tags=["Users"]),
)
class UserViewSet(SoftDeleteMixin, viewsets.ViewSet):
    """ViewSet for user registration and authenticated user operations."""

    queryset = User.objects.all()
    permission_classes = [IsAuthenticatedAndActive]
    serializer_class = UserRegistrationSerializer

    def get_throttles(self):
        social_auth_actions = {
            "auth_google",
            "auth_facebook",
            "confirm_social_link",
        }
        social_link_actions = {
            "linked_accounts",
            "unlink_linked_account",
        }
        public_action_scopes = {
            "create": "registration",
            "verify_email": "verification",
            "verify_phone": "verification",
            "resend_email_verification": "verification",
        }
        if self.action in social_auth_actions:
            self.throttle_scope = "social_auth"
        elif self.action in social_link_actions:
            self.throttle_scope = "social_link"
        elif self.action in public_action_scopes:
            self.throttle_scope = public_action_scopes[self.action]
        else:
            return super().get_throttles()
        return [ScopedRateThrottle()]

    def get_permissions(self):
        if self.action in {
            "create",
            "verify_email",
            "verify_phone",
            "resend_email_verification",
            "auth_google",
            "auth_facebook",
            "confirm_social_link",
        }:
            return [AllowAny()]
        return [IsAuthenticatedAndActive()]

    def create(self, request):
        """Create a new user account."""
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def list(self, request):
        """Get current user profile."""
        if request.user.is_deleted:
            return Response(status=status.HTTP_404_NOT_FOUND)
        serializer = UserSerializer(request.user, context={"request": request})
        return Response(serializer.data)

    @extend_schema(summary="Verify email with token", description="Verify email with token", tags=["Users"])
    @action(detail=False, methods=["get", "post"], permission_classes=[AllowAny], url_path="verify-email")
    def verify_email(self, request):
        """Verify email with token."""
        data = request.data if request.method == "POST" else request.query_params
        serializer = VerifyEmailSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"detail": "Email verified successfully.", "user": UserSerializer(user, context={"request": request}).data}, status=status.HTTP_200_OK)

    @extend_schema(summary="Verify phone with SMS code", description="Verify phone with SMS code", tags=["Users"])
    @action(detail=False, methods=["get", "post"], permission_classes=[AllowAny], url_path="verify-phone")
    def verify_phone(self, request):
        """Verify phone with SMS code."""
        data = request.data if request.method == "POST" else request.query_params
        serializer = VerifyPhoneSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"detail": "Phone verified successfully.", "user": UserSerializer(user, context={"request": request}).data}, status=status.HTTP_200_OK)

    @extend_schema(summary="Resend email verification token", description="Resend email verification token", tags=["Users"])
    @action(detail=False, methods=["post"], permission_classes=[AllowAny], url_path="resend-email-verification")
    def resend_email_verification(self, request):
        """Resend email verification token."""
        serializer = ResendEmailVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "If an unverified account exists, a verification email has been sent."}, status=status.HTTP_200_OK)

    @extend_schema(request=GoogleAuthSerializer, examples=[OpenApiExample("Google token", value={"id_token": "<token>"}, request_only=True)])
    @action(detail=False, methods=["post"], permission_classes=[AllowAny], url_path="auth/google")
    def auth_google(self, request):
        """Authenticate with Google ID token."""
        serializer = GoogleAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.save(), status=status.HTTP_200_OK)

    @extend_schema(request=FacebookAuthSerializer, examples=[OpenApiExample("Facebook token", value={"access_token": "<token>"}, request_only=True)])
    @action(detail=False, methods=["post"], permission_classes=[AllowAny], url_path="auth/facebook")
    def auth_facebook(self, request):
        """Authenticate with Facebook access token."""
        serializer = FacebookAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.save(), status=status.HTTP_200_OK)

    @extend_schema(request=ConfirmSocialLinkSerializer, examples=[OpenApiExample("Confirm social link", value={"token": "<token>"}, request_only=True)])
    @action(detail=False, methods=["get", "post"], permission_classes=[AllowAny], url_path="confirm-social-link")
    def confirm_social_link(self, request):
        """Confirm social account linking."""
        data = request.data if request.method == "POST" else request.query_params
        serializer = ConfirmSocialLinkSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        return Response(result, status=status.HTTP_200_OK)

    @extend_schema(summary="Manage linked social accounts", description="List or link social accounts", tags=["Users"])
    @action(detail=False, methods=["get", "post"], url_path="linked-accounts")
    def linked_accounts(self, request):
        """Manage linked social accounts."""
        if request.method == "GET":
            accounts = request.user.social_accounts.select_related("user").order_by("provider")
            return Response(SocialAccountSerializer(accounts, many=True).data, status=status.HTTP_200_OK)
        serializer = LinkSocialAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        social_account = serializer.save(user=request.user)
        return Response(SocialAccountSerializer(social_account).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Unlink a social account",
        description="Unlink a social account by provider",
        tags=["Users"],
        parameters=[
            OpenApiParameter(
                name="provider",
                description="Social provider name (e.g. google, facebook)",
                required=True,
                type=str,
                location=OpenApiParameter.PATH,
            ),
        ],
    )
    @action(detail=False, methods=["delete"], url_path=r"linked-accounts/(?P<provider>[^/.]+)")
    def unlink_linked_account(self, request, provider=None):
        """Unlink a social account."""
        validate_empty_input(request.data)
        serializer = UnlinkSocialAccountSerializer(data={"provider": provider})
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema_view(
    list=extend_schema(summary="List all users (admin)", tags=["Admin - Users"]),
    retrieve=extend_schema(summary="Get user details (admin)", tags=["Admin - Users"]),
    create=extend_schema(summary="Create user (admin)", tags=["Admin - Users"]),
    destroy=extend_schema(summary="Soft delete user (admin)", tags=["Admin - Users"]),
)
class AdminUserViewSet(SoftDeleteMixin, viewsets.ViewSet):
    """Admin-only ViewSet to manage users."""
    permission_classes = [IsAdminUser]
    queryset = User.objects.all()
    serializer_class = UserSerializer

    def get_queryset(self):
        return self.queryset.all()

    def list(self, request):
        """List all users."""
        queryset = self.get_queryset()
        serializer = UserSerializer(queryset, many=True, context={"request": request})
        return Response(serializer.data)

    def retrieve(self, request, pk=None):
        """Retrieve a specific user."""
        user = get_object_or_404(self.get_queryset(), pk=pk)
        serializer = UserSerializer(user, context={"request": request})
        return Response(serializer.data)

    def create(self, request):
        """Create a new user account (admin only)."""
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def destroy(self, request, pk=None):
        """Soft delete a user."""
        validate_empty_input(request.data)
        user = get_object_or_404(self.get_queryset(), pk=pk)
        self.perform_destroy(user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        """Restore a soft-deleted user."""
        validate_empty_input(request.data)
        user = get_object_or_404(self.queryset, pk=pk, is_deleted=True)
        user.is_deleted = False
        user.save()
        return Response(UserSerializer(user, context={"request": request}).data)


@extend_schema_view(
    list=extend_schema(summary="List user profiles", tags=["User Profiles"]),
    create=extend_schema(summary="Create user profile", tags=["User Profiles"]),
    retrieve=extend_schema(summary="Get user profile details", tags=["User Profiles"]),
    update=extend_schema(summary="Update user profile", tags=["User Profiles"]),
    partial_update=extend_schema(summary="Partially update user profile", tags=["User Profiles"]),
    destroy=extend_schema(summary="Delete user profile", tags=["User Profiles"]),
)


class UserProfileViewSet(StrictModelViewSet):
    """ViewSet for managing user profiles."""
    queryset = UserProfile.objects.select_related("user").all()
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticatedAndActive, IsOwnerOrReadOnly]

    def get_queryset(self):
        """Filter profiles by authenticated user if not admin."""
        queryset = super().get_queryset()
        if self.request.user.is_staff:
            return queryset.filter(user__is_deleted=False)
        return queryset.filter(
            user=self.request.user, user__is_deleted=False
        )
    def perform_create(self, serializer):
        """Create profile for authenticated user."""
        serializer.save(user=self.request.user)
