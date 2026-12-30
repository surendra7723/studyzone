"""
API Views for Streak-Based Leaderboard System.
"""

from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, inline_serializer

from apps.leaderboard.models import UserStreak, LeaderboardEntry
from apps.leaderboard.services import LeaderboardService, StreakService, MilestoneService


def _get_valid_leaderboard_type(request):
    leaderboard_type = request.query_params.get('type', 'global')
    valid_types = [choice[0] for choice in LeaderboardEntry.LeaderboardType.choices]
    if leaderboard_type not in valid_types:
        return None, Response(
            {'error': f'Invalid type. Valid: {valid_types}'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return leaderboard_type, None


def _get_non_negative_integer(request, name, default, maximum=None):
    raw_value = request.query_params.get(name, default)
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return None, Response(
            {'error': f'{name} must be an integer'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if value < 0:
        return None, Response(
            {'error': f'{name} must be non-negative'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if maximum is not None and value > maximum:
        return None, Response(
            {'error': f'{name} must be at most {maximum}'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return value, None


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
    leaderboard_type, error = _get_valid_leaderboard_type(request)
    if error:
        return error

    limit, error = _get_non_negative_integer(request, 'limit', 100, 1000)
    if error:
        return error
    if limit == 0:
        return Response({'error': 'limit must be greater than zero'}, status=status.HTTP_400_BAD_REQUEST)

    offset, error = _get_non_negative_integer(request, 'offset', 0)
    if error:
        return error
    
    leaderboard = LeaderboardService.get_leaderboard(leaderboard_type, limit, offset)
    return Response({'leaderboard_type': leaderboard_type, 'entries': leaderboard})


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
    leaderboard_type, error = _get_valid_leaderboard_type(request)
    if error:
        return error
    rank_info = LeaderboardService.get_user_rank(request.user.id, leaderboard_type)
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
    leaderboard_type, error = _get_valid_leaderboard_type(request)
    if error:
        return error

    above, error = _get_non_negative_integer(request, 'above', 5, 100)
    if error:
        return error
    below, error = _get_non_negative_integer(request, 'below', 5, 100)
    if error:
        return error

    nearby = LeaderboardService.get_users_around_user(
        request.user.id, leaderboard_type,
        above,
        below,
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
    days, error = _get_non_negative_integer(request, 'days', 30, 365)
    if error:
        return error
    if days == 0:
        return Response({'error': 'days must be greater than zero'}, status=status.HTTP_400_BAD_REQUEST)
    history = StreakService.get_streak_history(request.user.id, days)
    return Response({'days': days, 'history': history})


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
    timezone_str = request.data.get('timezone')
    if not timezone_str:
        return Response({'error': 'Timezone required'}, status=400)
    
    try:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        ZoneInfo(timezone_str)
    except (KeyError, TypeError, ValueError, ZoneInfoNotFoundError):
        return Response({'error': f'Invalid timezone: {timezone_str}'}, status=400)
    
    streak, _ = UserStreak.objects.get_or_create(user=request.user, defaults={'user_timezone': timezone_str})
    streak.user_timezone = timezone_str
    streak.save()
    
    return Response({'success': True, 'timezone': timezone_str})
