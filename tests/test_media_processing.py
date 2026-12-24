import io
import subprocess
import tempfile
import unittest
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

from scripts.media_processing import process_image_upload, process_motion_video


class MediaProcessingTests(unittest.TestCase):
    def test_large_png_is_resized_and_gets_a_small_thumbnail(self):
        image_data = io.BytesIO()
        Image.new("RGB", (2400, 1200), "#347342").save(image_data, format="PNG")

        extension, optimized_data, thumbnail_data = process_image_upload(
            ".png", image_data.getvalue()
        )

        self.assertIn(extension, {".jpg", ".webp"})
        with Image.open(io.BytesIO(optimized_data)) as optimized:
            self.assertLessEqual(max(optimized.size), 1920)
        with Image.open(io.BytesIO(thumbnail_data)) as thumbnail:
            self.assertLessEqual(max(thumbnail.size), 480)

    def test_animated_gif_keeps_its_frames_and_is_resized(self):
        original = io.BytesIO()
        frames = [
            Image.new("RGB", (2400, 1200), color)
            for color in ("#214c35", "#e7bb55")
        ]
        frames[0].save(
            original,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=120,
            loop=0,
        )

        extension, optimized_data, thumbnail_data = process_image_upload(
            ".gif", original.getvalue()
        )

        self.assertEqual(extension, ".gif")
        with Image.open(io.BytesIO(optimized_data)) as optimized:
            self.assertEqual(optimized.n_frames, 2)
            self.assertLessEqual(max(optimized.size), 1920)
        with Image.open(io.BytesIO(thumbnail_data)) as thumbnail:
            self.assertLessEqual(max(thumbnail.size), 480)

    def test_mp4_is_processed_and_gets_a_thumbnail(self):
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        with tempfile.TemporaryDirectory(prefix="media-processing-test-") as directory:
            video_path = Path(directory) / "fixture.mp4"
            result = subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=red:s=320x180:r=10:d=1",
                    "-an",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    str(video_path),
                ],
                capture_output=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))

            optimized_data, thumbnail_data = process_motion_video(
                ".mp4", video_path.read_bytes()
            )

        self.assertTrue(optimized_data)
        with Image.open(io.BytesIO(thumbnail_data)) as thumbnail:
            self.assertLessEqual(max(thumbnail.size), 480)

    def test_invalid_images_and_videos_are_rejected(self):
        with self.assertRaises(ValueError):
            process_image_upload(".png", b"not an image")
        with self.assertRaises(ValueError):
            process_motion_video(".mp4", b"not a video")


if __name__ == "__main__":
    unittest.main()
