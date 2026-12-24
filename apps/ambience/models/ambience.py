from math import ceil, isfinite

from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from mutagen import File as MutagenFile
from mutagen import MutagenError

from .base import BaseAmbienceModel


class Category(BaseAmbienceModel):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class AmbienceTrack(BaseAmbienceModel):
    name = models.CharField(max_length=255)
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="tracks"
    )
    file = models.FileField(upload_to="ambience/")
    duration_seconds = models.PositiveIntegerField(editable=False)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]

    def _detect_duration(self):
        uploaded_file = self.file.file
        uploaded_file.seek(0)
        try:
            audio = MutagenFile(uploaded_file)
        except (MutagenError, OSError, EOFError, ValueError) as exc:
            raise ValidationError(
                {
                    "file": "Could not read audio duration. Upload a supported audio file."
                }
            ) from exc
        finally:
            uploaded_file.seek(0)

        duration = getattr(getattr(audio, "info", None), "length", None)
        if (
            not isinstance(duration, (int, float))
            or not isfinite(duration)
            or duration <= 0
        ):
            raise ValidationError(
                {
                    "file": "Could not read audio duration. Upload a supported audio file."
                }
            )
        return ceil(duration)

    def clean(self):
        super().clean()
        if self.file and not self.file._committed:
            self.duration_seconds = self._detect_duration()

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        if (
            self.file
            and not self.file._committed
            and (update_fields is None or "file" in update_fields)
        ):
            self.duration_seconds = self._detect_duration()
            if update_fields is not None:
                kwargs["update_fields"] = {*update_fields, "duration_seconds"}
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Soundscape(BaseAmbienceModel):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    cover = models.ImageField(upload_to="soundscapes/covers/", blank=True)
    is_active = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SoundscapeLayer(BaseAmbienceModel):
    class Role(models.TextChoices):
        BED = "bed", "Bed"
        EFFECT = "effect", "Effect"
        MUSIC = "music", "Music"

    scene = models.ForeignKey(Soundscape, on_delete=models.CASCADE, related_name="layers")
    asset = models.ForeignKey(AmbienceTrack, on_delete=models.PROTECT, related_name="soundscape_layers")
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=10, choices=Role.choices)
    one_shot = models.BooleanField(default=False)
    default_volume = models.FloatField(
        default=0.5, validators=[MinValueValidator(0), MaxValueValidator(1)]
    )
    enabled_by_default = models.BooleanField(default=True)
    min_interval_seconds = models.PositiveIntegerField(null=True, blank=True)
    max_interval_seconds = models.PositiveIntegerField(null=True, blank=True)
    source_url = models.URLField(help_text="Source of the audio asset.")
    license = models.CharField(max_length=255, help_text="License and attribution for this asset.")

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(default_volume__gte=0, default_volume__lte=1),
                name="soundscape_layer_volume_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(one_shot=False, min_interval_seconds__isnull=True, max_interval_seconds__isnull=True)
                    | models.Q(
                        one_shot=True,
                        role="effect",
                        min_interval_seconds__gte=1,
                        max_interval_seconds__gte=models.F("min_interval_seconds"),
                        max_interval_seconds__isnull=False,
                        min_interval_seconds__isnull=False,
                    )
                ),
                name="soundscape_layer_valid_timing",
            ),
        ]

    def clean(self):
        super().clean()
        if self.one_shot:
            if (
                self.role != self.Role.EFFECT
                or self.min_interval_seconds is None
                or self.max_interval_seconds is None
                or self.min_interval_seconds < 1
                or self.max_interval_seconds < self.min_interval_seconds
            ):
                raise ValidationError("One-shot effects require positive, ordered interval bounds.")
        elif self.min_interval_seconds is not None or self.max_interval_seconds is not None:
            raise ValidationError("Looping layers must not specify effect intervals.")

    def __str__(self):
        return f"{self.scene}: {self.name}"
