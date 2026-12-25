from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    PomodoroSessionViewSet,
    GoalViewSet,
    TaskSessionViewSet,
)

app_name = "pomodoro"

router = DefaultRouter()
router.register(
    r"sessions", PomodoroSessionViewSet, basename="pomodoro-session"
)
router.register(r"goals", GoalViewSet, basename="goal")
router.register(
    r"task-sessions", TaskSessionViewSet, basename="task-session"
)

urlpatterns = [
    path("", include(router.urls)),
]
