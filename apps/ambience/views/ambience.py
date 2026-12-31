from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny

from core.mixins import PaginationMixin
from drf_spectacular.utils import extend_schema, OpenApiParameter

from ..models import AmbienceTrack, Category, Soundscape
from ..serializers import (
    AmbienceCategorySerializer,
    AmbienceTrackQuerySerializer,
    AmbienceTrackSerializer,
    SoundscapeSerializer,
)


@extend_schema(
    summary="List ambience tracks",
    description="Returns all active ambience tracks, optionally filtered by category",
    tags=["Ambience"],
    parameters=[
        OpenApiParameter(
            name="category",
            description="Filter by category name (case-insensitive)",
            required=False,
            type=str,
        ),
    ],
)
class AmbienceTrackListView(PaginationMixin, ListAPIView):
    queryset = AmbienceTrack.objects.filter(is_active=True)
    serializer_class = AmbienceTrackSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = super().get_queryset()
        serializer = AmbienceTrackQuerySerializer(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        category = serializer.validated_data.get("category")
        if category:
            queryset = queryset.filter(category__name__iexact=category)
        return queryset


@extend_schema(
    summary="List ambience categories",
    description="Returns all ambience categories",
    tags=["Ambience"],
)
class AmbienceCategoryListView(PaginationMixin, ListAPIView):
    queryset = Category.objects.all()
    serializer_class = AmbienceCategorySerializer
    permission_classes = [AllowAny]


def available_soundscapes():
    return (
        Soundscape.objects.filter(is_active=True, layers__isnull=False)
        .exclude(layers__asset__is_active=False)
        .exclude(layers__asset__file="")
        .distinct()
        .prefetch_related("layers__asset")
    )


@extend_schema(summary="List soundscapes", tags=["Ambience"])
class SoundscapeListView(PaginationMixin, ListAPIView):
    serializer_class = SoundscapeSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return available_soundscapes()


@extend_schema(summary="Get a soundscape", tags=["Ambience"])
class SoundscapeDetailView(RetrieveAPIView):
    serializer_class = SoundscapeSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_queryset(self):
        return available_soundscapes()
