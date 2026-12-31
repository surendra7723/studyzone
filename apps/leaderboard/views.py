"""
API Views for Streak-Based Leaderboard System.
"""

from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, inline_serializer
from core.serializers import StrictSerializer, validate_empty_input

from apps.leaderboard.models import UserStreak, LeaderboardEntry
from apps.leaderboard.services import LeaderboardService, StreakService, MilestoneService


class UpdateUserTimezoneSerializer(StrictSerializer):
    timezone = serializers.CharField(max_length=50, trim_whitespace=True)

    def validate_timezone(self, value):
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except (KeyError, TypeError, ValueError, ZoneInfoNotFoundError):
            raise serializers.ValidationError(f'Invalid timezone: {value}')
        return value


class LeaderboardTypeQuerySerializer(StrictSerializer):
    type = serializers.ChoiceField(
        choices=LeaderboardEntry.LeaderboardType.choices,
        required=False,
        default=LeaderboardEntry.LeaderboardType.GLOBAL,
    )


class LeaderboardListQuerySerializer(LeaderboardTypeQuerySerializer):
    limit = serializers.IntegerField(required=False, min_value=1, max_value=1000, default=100)
    offset = serializers.IntegerField(required=False, min_value=0, default=0)


class NearbyUsersQuerySerializer(LeaderboardTypeQuerySerializer):
    above = serializers.IntegerField(required=False, min_value=0, max_value=100, default=5)
    below = serializers.IntegerField(required=False, min_value=0, max_value=100, default=5)


class StreakHistoryQuerySerializer(StrictSerializer):
    days = serializers.IntegerField(required=False, min_value=1, max_value=365, default=30)


def _validate_query_params(request, serializer_class):
    serializer = serializer_class(data=request.query_params)
    if serializer.is_valid():
        return serializer.validated_data, None
    return None, Response(
        {"error": "Invalid query parameters.", "errors": serializer.errors},
        status=status.HTTP_400_BAD_REQUEST,
    )

@extend_schema(
    tags=['Leaderboard'],
    responses={
        200: inline_serializer(
            "LeaderboardResponse",
            fields={
                "leaderboard_type": serializers.CharField(),
                "entries": serializers.ListField(child=serializers.DictField()),
            },
        )
    },
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_leaderboard(request):
    """Get global leaderboard rankings."""
    query, error = _validate_query_params(request, LeaderboardListQuerySerializer)
    if error:
        return error
    
    leaderboard = LeaderboardService.get_leaderboard(
        query["type"], query["limit"], query["offset"]
    )
    return Response({'leaderboard_type': query["type"], 'entries': leaderboard})


@extend_schema(
    tags=['Leaderboard'],
    responses={
        200: inline_serializer(
            "UserRankResponse",
            fields={
                "rank": serializers.IntegerField(allow_null=True),
                "message": serializers.CharField(required=False),
                "total_score": serializers.IntegerField(required=False),
            },
        )
    },
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_rank(request):
    """Get current user's rank in the leaderboard."""
    query, error = _validate_query_params(request, LeaderboardTypeQuerySerializer)
    if error:
        return error
    rank_info = LeaderboardService.get_user_rank(request.user.id, query["type"])
    return Response(rank_info or {'rank': None, 'message': 'Not ranked yet'})


@extend_schema(
    tags=['Leaderboard'],
    responses={
        200: inline_serializer(
            "NearbyUsersResponse",
            fields={
                "user_rank": serializers.IntegerField(allow_null=True),
                "user_score": serializers.IntegerField(required=False),
                "above": serializers.ListField(child=serializers.DictField()),
                "below": serializers.ListField(child=serializers.DictField()),
            },
        )
    },
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_nearby_users(request):
    """Get users ranked around the current user."""
    query, error = _validate_query_params(request, NearbyUsersQuerySerializer)
    if error:
        return error

    nearby = LeaderboardService.get_users_around_user(
        request.user.id, query["type"], query["above"], query["below"],
    )
    return Response(nearby)


@extend_schema(
    tags=['Streak'],
    responses={
        200: inline_serializer(
            "StreakStatusResponse",
            fields={
                "current_streak": serializers.IntegerField(),
                "longest_streak": serializers.IntegerField(),
                "last_activity_date": serializers.DateField(allow_null=True),
                "streak_start_date": serializers.DateField(allow_null=True),
                "is_frozen": serializers.BooleanField(),
                "remaining_freezes": serializers.IntegerField(),
            },
        )
    },
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_streak_status(request):
    """Get current user's streak information."""
    validate_empty_input(request.query_params)
    streak_info = StreakService.get_streak_info(request.user.id)
    return Response(streak_info)


@extend_schema(
    tags=['Streak'],
    request=None,
    responses={
        200: inline_serializer(
            "StreakFreezeResponse",
            fields={
                "success": serializers.BooleanField(),
                "message": serializers.CharField(required=False),
                "remaining_freezes": serializers.IntegerField(required=False),
            },
        )
    },
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def use_streak_freeze(request):
    """Use a streak freeze to protect current streak."""
    validate_empty_input(request.data)
    result = StreakService.freeze_streak(request.user.id)
    return Response(result, status=200 if result['success'] else 400)


@extend_schema(
    tags=['Streak'],
    responses={
        200: inline_serializer(
            "StreakHistoryResponse",
            fields={
                "days": serializers.IntegerField(),
                "history": serializers.ListField(child=serializers.DictField()),
            },
        )
    },
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_streak_history(request):
    """Get streak activity history for current user."""
    query, error = _validate_query_params(request, StreakHistoryQuerySerializer)
    if error:
        return error
    history = StreakService.get_streak_history(request.user.id, query["days"])
    return Response({'days': query["days"], 'history': history})


@extend_schema(
    tags=['Milestones'],
    responses={
        200: inline_serializer(
            "MilestonesResponse",
            fields={
                "milestones": serializers.ListField(child=serializers.DictField()),
                "next_milestone": serializers.JSONField(allow_null=True),
            },
        )
    },
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_milestones(request):
    """Get all milestones and user's achievement status."""
    validate_empty_input(request.query_params)
    return Response({
        'milestones': MilestoneService.get_all_milestones(),
        'next_milestone': MilestoneService.get_next_milestone(request.user.id),
    })


@extend_schema(
    tags=['Streak'],
    request=inline_serializer(
        "UpdateTimezoneRequest",
        fields={"timezone": serializers.CharField()},
    ),
    responses={
        200: inline_serializer(
            "UpdateTimezoneResponse",
            fields={
                "success": serializers.BooleanField(),
                "timezone": serializers.CharField(),
            },
        )
    },
)
@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def update_user_timezone(request):
    """Update user's timezone for streak calculation."""
    serializer = UpdateUserTimezoneSerializer(data=request.data)
    if not serializer.is_valid():
        errors = serializer.errors
        timezone_errors = errors.get("timezone", [])
        first_timezone_error = timezone_errors[0] if timezone_errors else None
        if getattr(first_timezone_error, "code", None) in {"required", "blank"}:
            message = "Timezone required"
        elif timezone_errors:
            message = str(timezone_errors[0])
        else:
            message = "Unsupported fields: " + ", ".join(errors.keys())
        return Response({"error": message, "errors": errors}, status=400)
    timezone_str = serializer.validated_data["timezone"]
    
    streak, _ = UserStreak.objects.get_or_create(user=request.user, defaults={'user_timezone': timezone_str})
    streak.user_timezone = timezone_str
    streak.save()
    
    return Response({'success': True, 'timezone': timezone_str})
