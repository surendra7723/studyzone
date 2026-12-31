"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path
from django.http import JsonResponse
from rest_framework.routers import DefaultRouter
from apps.user.serializers import (
    SoftDeleteAwareTokenObtainPairView,
    StrictTokenRefreshSerializer,
    StrictTokenVerifySerializer,
)
from rest_framework_simplejwt.views import (
    TokenRefreshView,
    TokenVerifyView,
)
from rest_framework.throttling import ScopedRateThrottle
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.user.views import AdminUserViewSet, UserViewSet, UserProfileViewSet
from apps.pomodoro.views import DashboardOverviewView
from config import settings


class AuthRefreshView(TokenRefreshView):
    throttle_scope = "auth_refresh"
    throttle_classes = (ScopedRateThrottle,)
    serializer_class = StrictTokenRefreshSerializer


class AuthVerifyView(TokenVerifyView):
    throttle_scope = "auth_verify"
    throttle_classes = (ScopedRateThrottle,)
    serializer_class = StrictTokenVerifySerializer


# Health check endpoint for Docker
def health_check(request):
    """Simple health check endpoint for container orchestration."""
    return JsonResponse({"status": "healthy"}, status=200)


router = DefaultRouter()
router.register(r"api/users", UserViewSet, basename="users")
router.register(r"api/admin/users", AdminUserViewSet, basename="admin-users")
router.register(
    r"api/user-profiles", UserProfileViewSet, basename="user-profiles"
)

urlpatterns = [
    path("dj-admin/", admin.site.urls),
    # Health check endpoint for Docker containers
    path("api/health/", health_check, name="health-check"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/swagger/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/docs/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
    path(
        "api/auth/token/",
        SoftDeleteAwareTokenObtainPairView.as_view(),
        name="token_obtain_pair",
    ),
    path(
        "api/auth/token/refresh/",
        AuthRefreshView.as_view(),
        name="token_refresh",
    ),
    path(
        "api/auth/token/verify/",
        AuthVerifyView.as_view(),
        name="token_verify",
    ),
    path("api/dictionary/", include("dictionary_app.urls")),
    path("api/tasks/", include("apps.tasks.urls")),
    path("api/social/", include("apps.social.urls")),
    path("api/ambience/", include("apps.ambience.urls")),
    path("api/pomodoro/", include("apps.pomodoro.urls")),
    path("api/dashboard/overview/", DashboardOverviewView.as_view(), name="dashboard-overview"),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/server/", include("apps.server.urls")),
    path("api/leaderboard/", include("apps.leaderboard.urls")),
]
if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    from django.conf.urls.static import static

    urlpatterns += static(
        settings.MEDIA_URL, document_root=settings.MEDIA_ROOT
    )
    urlpatterns += debug_toolbar_urls()
urlpatterns += router.urls
