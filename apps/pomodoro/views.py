from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.decorators import action
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    OpenApiParameter,
)

from core.views import UserScopedViewSet
from core.permissions import IsAuthenticatedAndActive
from core.mixins import PaginationMixin
from .models import PomodoroSession, Goal
from .serializers import PomodoroSessionSerializer, GoalSerializer


@extend_schema_view(
    list=extend_schema(
        summary="List pomodoro sessions",
        description="Returns all pomodoro sessions for the authenticated user",
        tags=["Pomodoro - Sessions"],
    ),
    create=extend_schema(
        summary="Create a pomodoro session",
        description="Start a new Pomodoro session for the authenticated user.",
        tags=["Pomodoro - Sessions"],
    ),
    retrieve=extend_schema(
        summary="Get pomodoro session details",
        description="Retrieve details of a specific pomodoro session",
        tags=["Pomodoro - Sessions"],
    ),
    destroy=extend_schema(
        summary="Delete a pomodoro session",
        description="Delete a pomodoro session permanently",
        tags=["Pomodoro - Sessions"],
    ),
)
class PomodoroSessionViewSet(UserScopedViewSet):
    queryset = PomodoroSession.objects.all()
    serializer_class = PomodoroSessionSerializer
    permission_classes = [IsAuthenticatedAndActive]
    http_method_names = ["get", "post", "delete", "head", "options"]

    @extend_schema(
        summary="Complete a Pomodoro session",
        description=(
            "Completes an active session. The server records the end time and "
            "calculates elapsed active or break minutes."
        ),
        request=None,
        responses=PomodoroSessionSerializer,
        tags=["Pomodoro - Sessions"],
    )
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def complete(self, request, pk=None):
        session = get_object_or_404(
            self.filter_queryset(self.get_queryset()).select_for_update(),
            pk=pk,
        )
        self.check_object_permissions(request, session)
        if session.is_completed:
            raise serializers.ValidationError(
                {"detail": "This Pomodoro session is already completed."}
            )

        end_time = timezone.now()
        elapsed_seconds = (end_time - session.start_time).total_seconds()
        if elapsed_seconds < 0:
            raise serializers.ValidationError(
                {"detail": "Session end time cannot be earlier than its start time."}
            )

        elapsed_minutes = int((elapsed_seconds + 30) // 60)
        session.end_time = end_time
        session.is_completed = True
        if session.session_type == PomodoroSession.SessionType.FOCUS:
            session.active_minutes = elapsed_minutes
        else:
            session.break_minutes = elapsed_minutes
        session.save(
            update_fields=[
                "end_time",
                "is_completed",
                "active_minutes",
                "break_minutes",
                "updated_at",
            ]
        )
        return Response(self.get_serializer(session).data)


@extend_schema_view(
    list=extend_schema(
        summary="List goals",
        description="Returns all goals for the authenticated user",
        tags=["Pomodoro - Goals"],
        parameters=[
            OpenApiParameter(
                name="is_completed",
                description="Filter by completion status",
                required=False,
                type=bool,
            ),
            OpenApiParameter(
                name="ordering",
                description="Order by field (prefix with - for descending)",
                required=False,
                type=str,
            ),
        ],
    ),
    create=extend_schema(
        summary="Create a goal",
        description="Create a new goal for the authenticated user",
        tags=["Pomodoro - Goals"],
    ),
    retrieve=extend_schema(
        summary="Get goal details",
        description="Retrieve details of a specific goal",
        tags=["Pomodoro - Goals"],
    ),
    update=extend_schema(
        summary="Update a goal",
        description="Update all fields of a goal",
        tags=["Pomodoro - Goals"],
    ),
    partial_update=extend_schema(
        summary="Partially update a goal",
        description="Update specific fields of a goal",
        tags=["Pomodoro - Goals"],
    ),
    destroy=extend_schema(
        summary="Delete a goal",
        description="Delete a goal permanently",
        tags=["Pomodoro - Goals"],
    ),
)
class GoalViewSet(PaginationMixin, UserScopedViewSet):
    queryset = Goal.objects.all()
    serializer_class = GoalSerializer
    permission_classes = [IsAuthenticatedAndActive]
    ordering = ["target_date", "title"]

    @extend_schema(
        summary="Toggle goal completion",
        description="Toggle goal completion status",
        tags=["Pomodoro - Goals"],
    )
    @action(detail=True, methods=["post"])
    def toggle(self, request, pk=None):
        goal = self.get_object()
        goal.is_completed = not goal.is_completed
        goal.save()
        serializer = self.get_serializer(goal)
        return Response(serializer.data)
