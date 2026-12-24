import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test import override_settings
from django.core.exceptions import ValidationError

from apps.ambience.models import Category, AmbienceTrack, Soundscape, SoundscapeLayer


class AmbienceModelTest(TestCase):
    def test_category_str(self):
        category = Category(name="Rain")
        self.assertEqual(str(category), "Rain")

    def test_track_str(self):
        track = AmbienceTrack(name="Rain Sounds")
        self.assertEqual(str(track), "Rain Sounds")

    def test_track_defaults_to_active(self):
        category = Category.objects.create(name="Rain")
        track = AmbienceTrack.objects.create(
            name="Rain Sounds", category=category, duration_seconds=60
        )
        self.assertTrue(track.is_active)

    def test_track_duration_is_detected_and_updated_from_audio_file(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                with patch(
                    "apps.ambience.models.ambience.MutagenFile",
                    side_effect=[
                        SimpleNamespace(info=SimpleNamespace(length=60.1)),
                        SimpleNamespace(info=SimpleNamespace(length=12)),
                    ],
                ):
                    track = AmbienceTrack.objects.create(
                        name="Rain Sounds",
                        file=SimpleUploadedFile("rain.mp3", b"first audio"),
                    )
                    self.assertEqual(track.duration_seconds, 61)

                    track.file = SimpleUploadedFile("rain.mp3", b"replacement audio")
                    track.save()
                    self.assertEqual(track.duration_seconds, 12)

                with track.file.storage.open(track.file.name, "rb") as stored_file:
                    self.assertEqual(stored_file.read(), b"replacement audio")

    def test_track_rejects_audio_with_unreadable_duration(self):
        with patch("apps.ambience.models.ambience.MutagenFile", return_value=None):
            track = AmbienceTrack(
                name="Invalid audio",
                file=SimpleUploadedFile("invalid.mp3", b"not audio"),
            )
            with self.assertRaises(ValidationError):
                track.full_clean()

    def test_category_name_uniqueness(self):
        Category.objects.create(name="Rain")
        duplicate = Category(name="Rain")
        with self.assertRaises(Exception):
            duplicate.full_clean()


class SoundscapeLayerTests(TestCase):
    def setUp(self):
        self.scene = Soundscape.objects.create(name="Rain", slug="rain")
        self.track = AmbienceTrack.objects.create(
            name="Thunder", file="ambience/thunder.mp3", duration_seconds=10
        )

    def layer(self, **kwargs):
        return SoundscapeLayer(
            scene=self.scene, asset=self.track, name="Thunder",
            role="effect", source_url="https://example.com/audio",
            license="Example license", **kwargs,
        )

    def test_one_shot_requires_ordered_positive_intervals(self):
        for minimum, maximum in [(None, None), (0, 10), (20, 10)]:
            with self.subTest(minimum=minimum, maximum=maximum):
                with self.assertRaises(ValidationError):
                    self.layer(one_shot=True, min_interval_seconds=minimum, max_interval_seconds=maximum).full_clean()
        self.layer(one_shot=True, min_interval_seconds=10, max_interval_seconds=20).full_clean()

    def test_loop_does_not_accept_intervals(self):
        with self.assertRaises(ValidationError):
            self.layer(min_interval_seconds=10).full_clean()

    def test_volume_is_bounded(self):
        with self.assertRaises(ValidationError):
            self.layer(default_volume=1.1).full_clean()
