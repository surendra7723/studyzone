from django.urls import path

from .views import AmbienceCategoryListView, AmbienceTrackListView, SoundscapeDetailView, SoundscapeListView

app_name = "ambience"

urlpatterns = [
    path("tracks/", AmbienceTrackListView.as_view(), name="track-list"),
    path("categories/", AmbienceCategoryListView.as_view(), name="category-list"),
    path("scenes/", SoundscapeListView.as_view(), name="scene-list"),
    path("scenes/<slug:slug>/", SoundscapeDetailView.as_view(), name="scene-detail"),
]
