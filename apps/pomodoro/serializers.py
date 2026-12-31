from rest_framework import serializers
from core.serializers import StrictModelSerializer
from .models import PomodoroSession, TaskSession, Goal

POMODORO_SESSION_SERVER_MANAGED_FIELDS = (
    "user",
    "start_time",
    "end_time",
    "is_completed",
    "active_minutes",
    "break_minutes",
)


class PomodoroSessionSerializer(StrictModelSerializer):
    class Meta:
        model = PomodoroSession
        fields = (
            "id",
            "user",
            "session_type",
            "start_time",
            "end_time",
            "is_completed",
            "active_minutes",
            "break_minutes",
        )
        read_only_fields = ("id", *POMODORO_SESSION_SERVER_MANAGED_FIELDS)

    def validate(self, attrs):
        errors = {
            field: "This field is managed by the server."
            for field in POMODORO_SESSION_SERVER_MANAGED_FIELDS
            if field in self.initial_data
        }
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class TaskSessionSerializer(StrictModelSerializer):
    class Meta:
        model = TaskSession
        fields = ("id", "task", "pomodoro_session", "duration_minutes")

    def validate(self, attrs):
        task = attrs.get("task", getattr(self.instance, "task", None))
        session = attrs.get(
            "pomodoro_session", getattr(self.instance, "pomodoro_session", None)
        )
        if task and session and task.user_id != session.user_id:
            raise serializers.ValidationError(
                {"task": "Task and Pomodoro session must belong to the same user."}
            )
        return attrs


class GoalSerializer(StrictModelSerializer):
    class Meta:
        model = Goal
        fields = ("id", "user", "title", "description", "target_date", "is_completed")
        read_only_fields = ("id", "user")
