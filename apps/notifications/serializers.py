from rest_framework import serializers

from core.serializers import BaseModelSerializer, StrictSerializer

from .models import Notification, PushSubscription


class NotificationSerializer(BaseModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "recipient",
            "actor",
            "verb",
            "read",
            "is_deleted",
            "target",
            "content",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PushSubscriptionSerializer(BaseModelSerializer):
    class Meta:
        model = PushSubscription
        fields = ["id", "endpoint", "p256dh", "auth", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "is_active", "created_at", "updated_at"]


class PushSubscriptionDeleteSerializer(StrictSerializer):
    endpoint = serializers.URLField(max_length=500)


class BulkNotificationReadSerializer(StrictSerializer):
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
    )
