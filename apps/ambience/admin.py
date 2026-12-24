from django.contrib import admin

from .models import AmbienceTrack, Category, Soundscape, SoundscapeLayer


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(AmbienceTrack)
class AmbienceTrackAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "duration_seconds", "is_active"]
    list_filter = ["category", "is_active"]
    search_fields = ["name"]
    readonly_fields = ["duration_seconds"]


class SoundscapeLayerInline(admin.TabularInline):
    model = SoundscapeLayer
    extra = 0


@admin.register(Soundscape)
class SoundscapeAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "is_active"]
    list_filter = ["is_active"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [SoundscapeLayerInline]
