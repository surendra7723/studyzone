from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Count, Q, Sum
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.views import APIView
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    inline_serializer,
    OpenApiParameter,
)

from core.views import StrictModelViewSet, UserScopedViewSet
from core.permissions import IsAuthenticatedAndActive
from core.mixins import PaginationMixin
from core.serializers import StrictSerializer, validate_empty_input
from apps.tasks.models import Task
from apps.tasks.serializers import TaskSerializer
from .models import PomodoroSession, TaskSession, Goal
from .serializers import (
    PomodoroSessionSerializer,
    TaskSessionSerializer,
    GoalSerializer,
)


class TaskSessionSummaryQuerySerializer(StrictSerializer):
    task = serializers.IntegerField(min_value=1)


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
        validate_empty_input(request.data)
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
        validate_empty_input(request.data)
        goal = self.get_object()
        goal.is_completed = not goal.is_completed
        goal.save()
        serializer = self.get_serializer(goal)
        return Response(serializer.data)

    @extend_schema(
        summary="Get goal progress",
        description="Returns task and Pomodoro progress for a goal",
        tags=["Pomodoro - Goals"],
    )
    @action(detail=True, methods=["get"])
    def progress(self, request, pk=None):
        goal = self.get_object()
        tasks = Task.objects.filter(user=request.user, goal=goal)
        completed_tasks = tasks.filter(is_completed=True).count()
        total_tasks = tasks.count()

        task_sessions = TaskSession.objects.filter(
            task__in=tasks,
            pomodoro_session__is_completed=True,
            pomodoro_session__session_type=PomodoroSession.SessionType.FOCUS,
        )

        return Response(
            {
                "goal_id": goal.id,
                "title": goal.title,
                "target_date": goal.target_date,
                "is_completed": goal.is_completed,
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "pending_tasks": total_tasks - completed_tasks,
                "completion_percentage": (
                    round(completed_tasks / total_tasks * 100, 2)
                    if total_tasks
                    else 0
                ),
                "estimated_pomodoros": tasks.aggregate(
                    total=Sum("estimated_pomodoros")
                )["total"]
                or 0,
                "completed_pomodoros": task_sessions.count(),
            }
        )


class TaskSessionViewSet(StrictModelViewSet):
    queryset = TaskSession.objects.select_related(
        "task",
        "pomodoro_session",
    ).all()
    serializer_class = TaskSessionSerializer
    permission_classes = [IsAuthenticatedAndActive]
    filterset_fields = ["task", "pomodoro_session"]

    def get_queryset(self):
        return super().get_queryset().filter(
            task__user=self.request.user,
            pomodoro_session__user=self.request.user,
        )

    @extend_schema(
        summary="Get task Pomodoro summary",
        tags=["Pomodoro - Task Sessions"],
    )
    @action(detail=False, methods=["get"])
    def summary(self, request):
        query_serializer = TaskSessionSummaryQuerySerializer(
            data=request.query_params
        )
        query_serializer.is_valid(raise_exception=True)
        task_id = query_serializer.validated_data["task"]

        task = get_object_or_404(Task, pk=task_id, user=request.user)
        sessions = TaskSession.objects.filter(
            task=task,
            pomodoro_session__is_completed=True,
        )
        focus_sessions = sessions.filter(
            pomodoro_session__session_type=PomodoroSession.SessionType.FOCUS
        )
        totals = focus_sessions.aggregate(
            completed_minutes=Sum("duration_minutes"),
            completed_pomodoros=Count("id"),
        )

        return Response(
            {
                "task_id": task.id,
                "estimated_pomodoros": task.estimated_pomodoros,
                "completed_pomodoros": totals["completed_pomodoros"] or 0,
                "completed_minutes": totals["completed_minutes"] or 0,
                "last_session_at": (
                    sessions.order_by("-created_at").values_list(
                        "created_at", flat=True
                    ).first()
                ),
            }
        )


class DashboardOverviewView(APIView):
    permission_classes = [IsAuthenticatedAndActive]

    @extend_schema(
        summary="Get dashboard overview",
        tags=["Pomodoro - Dashboard"],
        responses={
            200: inline_serializer(
                "DashboardOverviewResponse",
                fields={
                    "active_goal": serializers.JSONField(allow_null=True),
                    "today_tasks": serializers.ListField(child=serializers.DictField()),
                    "pending_tasks": serializers.IntegerField(),
                    "overdue_tasks": serializers.IntegerField(),
                    "active_pomodoro_session": serializers.JSONField(
                        allow_null=True
                    ),
                    "today_pomodoros": serializers.IntegerField(),
                    "today_focus_minutes": serializers.IntegerField(),
                    "today_break_minutes": serializers.IntegerField(),
                },
            )
        },
    )
    def get(self, request):
        today = timezone.localdate()
        active_goal = (
            Goal.objects.filter(user=request.user, is_completed=False)
            .order_by("target_date", "title")
            .first()
        )
        today_tasks = Task.objects.filter(
            user=request.user,
            due_date__date=today,
        )
        overdue_tasks = Task.objects.filter(
            user=request.user,
            is_completed=False,
            due_date__lt=timezone.now(),
        )
        active_session = (
            PomodoroSession.objects.filter(
                user=request.user,
                is_completed=False,
            )
            .order_by("-start_time")
            .first()
        )
        today_sessions = PomodoroSession.objects.filter(
            user=request.user,
            is_completed=True,
            start_time__date=today,
        )
        totals = today_sessions.aggregate(
            focus_minutes=Sum(
                "active_minutes",
                filter=Q(session_type=PomodoroSession.SessionType.FOCUS),
            ),
            break_minutes=Sum(
                "break_minutes",
                filter=~Q(session_type=PomodoroSession.SessionType.FOCUS),
            ),
            completed_pomodoros=Count(
                "id",
                filter=Q(
                    session_type=PomodoroSession.SessionType.FOCUS,
                ),
            ),
        )

        active_goal_data = None
        if active_goal:
            active_goal_tasks = Task.objects.filter(
                user=request.user,
                goal=active_goal,
            )
            total_tasks = active_goal_tasks.count()
            completed_tasks = active_goal_tasks.filter(is_completed=True).count()
            active_goal_data = {
                "id": active_goal.id,
                "title": active_goal.title,
                "completion_percentage": (
                    round(completed_tasks / total_tasks * 100, 2)
                    if total_tasks
                    else 0
                ),
            }

        return Response(
            {
                "active_goal": active_goal_data,
                "today_tasks": TaskSerializer(
                    today_tasks,
                    many=True,
                    context={"request": request},
                ).data,
                "pending_tasks": Task.objects.filter(
                    user=request.user,
                    is_completed=False,
                ).count(),
                "overdue_tasks": overdue_tasks.count(),
                "active_pomodoro_session": (
                    PomodoroSessionSerializer(
                        active_session,
                        context={"request": request},
                    ).data
                    if active_session
                    else None
                ),
                "today": {
                    "focus_minutes": totals["focus_minutes"] or 0,
                    "break_minutes": totals["break_minutes"] or 0,
                    "completed_pomodoros": totals["completed_pomodoros"] or 0,
                },
            }
        )
