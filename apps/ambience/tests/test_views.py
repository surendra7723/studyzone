from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.ambience.models import Category, AmbienceTrack, Soundscape, SoundscapeLayer


class AmbienceViewTests(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Rain")
        self.active_track = AmbienceTrack.objects.create(
            name="Rain Sounds",
            category=self.category,
            duration_seconds=60,
            is_active=True,
        )
        self.inactive_track = AmbienceTrack.objects.create(
            name="Old Sounds",
            category=self.category,
            duration_seconds=60,
            is_active=False,
        )

    def test_list_active_tracks(self):
        response = self.client.get(reverse("ambience:track-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["name"], "Rain Sounds")

    def test_filter_tracks_by_category(self):
        response = self.client.get(
            reverse("ambience:track-list"), {"category": self.category.name}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["name"], "Rain Sounds")

    def test_list_categories(self):
        response = self.client.get(reverse("ambience:category-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["name"], "Rain")

    def test_inactive_tracks_excluded(self):
        response = self.client.get(reverse("ambience:track-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [track["name"] for track in response.data["results"]]
        self.assertNotIn("Old Sounds", names)

    def test_track_list_pagination(self):
        for i in range(25):
            AmbienceTrack.objects.create(
                name=f"Track {i}",
                category=self.category,
                duration_seconds=60,
                is_active=True,
            )
        response = self.client.get(reverse("ambience:track-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("count", response.data)
        self.assertIn("results", response.data)
        self.assertEqual(len(response.data["results"]), 20)

    def test_track_list_accepts_pagination_query_parameters(self):
        response = self.client.get(
            reverse("ambience:track-list"), {"page": 1, "page_size": 1}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_track_filter_requires_valid_category(self):
        response = self.client.get(
            reverse("ambience:track-list"), {"category": 9999}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 0)

    def test_unauthenticated_can_list_tracks(self):
        response = self.client.get(reverse("ambience:track-list"))
        self.assertNotEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unauthenticated_can_list_categories(self):
        response = self.client.get(reverse("ambience:category-list"))
        self.assertNotEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class SoundscapeViewTests(APITestCase):
    def setUp(self):
        self.track = AmbienceTrack.objects.create(
            name="Rain", file="ambience/rain.mp3", duration_seconds=60
        )
        self.scene = Soundscape.objects.create(name="Rain", slug="rain", is_active=True)
        SoundscapeLayer.objects.create(
            scene=self.scene, asset=self.track, name="Rain", role="bed",
            source_url="https://example.com/rain", license="Example license",
        )

    def test_list_and_detail_include_layers(self):
        SoundscapeLayer.objects.create(
            scene=self.scene, asset=self.track, name="Thunder", role="effect",
            one_shot=True, min_interval_seconds=10, max_interval_seconds=30,
            source_url="https://example.com/thunder", license="Example license",
        )
        response = self.client.get(reverse("ambience:scene-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        scene = response.data["results"][0]
        self.assertEqual(scene["slug"], "rain")
        self.assertTrue(scene["layers"][0]["loop"])
        self.assertTrue(scene["layers"][0]["audio_url"].endswith("/ambience/rain.mp3"))
        self.assertFalse(scene["layers"][1]["loop"])
        self.assertEqual(scene["layers"][1]["min_interval_seconds"], 10)
        detail = self.client.get(reverse("ambience:scene-detail", args=["rain"]))
        self.assertEqual(detail.status_code, status.HTTP_200_OK)

    def test_unavailable_scenes_are_not_exposed(self):
        Soundscape.objects.create(name="Empty", slug="empty", is_active=True)
        self.scene.is_active = False
        self.scene.save()
        self.assertEqual(self.client.get(reverse("ambience:scene-list")).data["results"], [])
        self.scene.is_active = True
        self.scene.save()
        self.track.is_active = False
        self.track.save()
        self.assertEqual(self.client.get(reverse("ambience:scene-list")).data["results"], [])
        self.assertEqual(self.client.get(reverse("ambience:scene-detail", args=["rain"])).status_code, 404)
        self.track.is_active = True
        self.track.file = ""
        self.track.save()
        self.assertEqual(self.client.get(reverse("ambience:scene-list")).data["results"], [])
