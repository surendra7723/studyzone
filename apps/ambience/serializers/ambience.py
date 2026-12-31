from core.serializers import BaseModelSerializer, StrictSerializer

from rest_framework import serializers

from ..models import AmbienceTrack, Category, Soundscape, SoundscapeLayer


class AmbienceTrackSerializer(BaseModelSerializer):
    class Meta:
        model = AmbienceTrack
        fields = ["id", "name", "category", "file", "duration_seconds", "is_active"]
        read_only_fields = ["duration_seconds"]


class AmbienceCategorySerializer(BaseModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class AmbienceTrackQuerySerializer(StrictSerializer):
    category = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=100,
    )
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100)


class SoundscapeLayerSerializer(BaseModelSerializer):
    audio_url = serializers.FileField(source="asset.file", read_only=True)
    loop = serializers.SerializerMethodField()

    def get_loop(self, obj) -> bool:
        return not obj.one_shot

    class Meta:
        model = SoundscapeLayer
        fields = [
            "id", "asset_id", "name", "audio_url", "role", "loop", "one_shot",
            "default_volume", "enabled_by_default", "min_interval_seconds",
            "max_interval_seconds", "source_url", "license",
        ]
        read_only_fields = fields


class SoundscapeSerializer(BaseModelSerializer):
    layers = SoundscapeLayerSerializer(many=True, read_only=True)
    cover_url = serializers.ImageField(source="cover", read_only=True, allow_null=True)

    class Meta:
        model = Soundscape
        fields = ["id", "name", "slug", "description", "cover_url", "layers"]
        read_only_fields = fields
