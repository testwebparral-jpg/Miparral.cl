import io
import subprocess
import tempfile
import warnings
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError


MAX_IMAGE_DIMENSION = 1920
MAX_THUMBNAIL_DIMENSION = 480
MAX_IMAGE_PIXELS = 40_000_000
MAX_GIF_TOTAL_PIXELS = 50_000_000
MAX_GIF_FRAMES = 300
FFMPEG_TIMEOUT_SECONDS = 120


def process_image_upload(extension, image_data):
    expected_formats = {
        ".jpg": "JPEG",
        ".png": "PNG",
        ".webp": "WEBP",
        ".gif": "GIF",
    }
    if extension not in expected_formats:
        raise ValueError("El formato de imagen no está permitido.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(image_data))
            if image.format != expected_formats[extension]:
                raise ValueError("El archivo no contiene una imagen válida.")
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValueError("La imagen supera la resolución máxima permitida.")
            if extension == ".gif" and (
                image.n_frames > MAX_GIF_FRAMES
                or image.width * image.height * image.n_frames > MAX_GIF_TOTAL_PIXELS
            ):
                raise ValueError("El GIF tiene demasiados cuadros o una resolución excesiva.")

            if extension == ".gif" and image.n_frames > 1:
                frames = []
                durations = []
                for frame in ImageSequence.Iterator(image):
                    frame.load()
                    frame_image = frame.convert("RGBA")
                    frame_image.thumbnail(
                        (MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION),
                        Image.Resampling.LANCZOS,
                    )
                    frames.append(frame_image.copy())
                    durations.append(frame.info.get("duration", image.info.get("duration", 100)))

                thumbnail_data = _thumbnail_bytes(frames[0])
                output = io.BytesIO()
                frames[0].save(
                    output,
                    format="GIF",
                    save_all=True,
                    append_images=frames[1:],
                    duration=durations,
                    loop=image.info.get("loop", 0),
                    disposal=2,
                    optimize=True,
                )
                optimized_data = output.getvalue()
                dimensions_changed = any(frame.size != image.size for frame in frames)
                return (
                    extension,
                    optimized_data
                    if len(optimized_data) < len(image_data) or dimensions_changed
                    else image_data,
                    thumbnail_data,
                )

            image.load()
            normalized = ImageOps.exif_transpose(image)
            normalized.thumbnail(
                (MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION),
                Image.Resampling.LANCZOS,
            )
            has_alpha = "A" in normalized.getbands()
            normalized = normalized.convert("RGBA" if has_alpha else "RGB")
            thumbnail_data = _thumbnail_bytes(normalized)
            candidates = []

            webp_output = io.BytesIO()
            normalized.save(webp_output, format="WEBP", quality=82, method=6)
            candidates.append((".webp", webp_output.getvalue()))

            if not has_alpha:
                jpeg_output = io.BytesIO()
                normalized.save(
                    jpeg_output,
                    format="JPEG",
                    quality=82,
                    optimize=True,
                    progressive=True,
                )
                candidates.append((".jpg", jpeg_output.getvalue()))

            dimensions_changed = normalized.size != image.size
            smaller_candidates = [
                candidate for candidate in candidates if len(candidate[1]) < len(image_data)
            ]
            if smaller_candidates:
                return min(smaller_candidates, key=lambda item: len(item[1])) + (thumbnail_data,)
            if dimensions_changed:
                smallest_candidate = min(candidates, key=lambda item: len(item[1]))
                return smallest_candidate + (thumbnail_data,)
            return extension, image_data, thumbnail_data
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError("El archivo no contiene una imagen válida.") from error


def process_motion_video(extension, video_data):
    if extension not in {".mp4", ".webm"}:
        raise ValueError("El formato del video no está permitido.")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="ciudad-media-") as directory:
        directory_path = Path(directory)
        input_path = directory_path / ("original" + extension)
        output_path = directory_path / ("optimized" + extension)
        thumbnail_path = directory_path / "thumbnail.png"
        input_path.write_bytes(video_data)

        codec_options = (
            ["-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
            if extension == ".mp4"
            else ["-c:v", "libvpx-vp9", "-deadline", "good", "-cpu-used", "4", "-crf", "34",
                  "-b:v", "0", "-c:a", "libopus", "-b:a", "96k"]
        )
        scale_filter = (
            "scale=w='min({0},iw)':h='min({0},ih)':"
            "force_original_aspect_ratio=decrease:force_divisible_by=2"
        )
        _run_ffmpeg(
            ffmpeg,
            [
                "-i", str(input_path),
                "-map", "0:v:0",
                "-map", "0:a?",
                "-vf", scale_filter.format(MAX_IMAGE_DIMENSION),
                *codec_options,
                "-threads", "2",
                str(output_path),
            ],
        )
        if not output_path.is_file() or output_path.stat().st_size == 0:
            raise ValueError("No se pudo comprimir el video.")

        stored_video = (
            output_path.read_bytes()
            if output_path.stat().st_size < len(video_data)
            else video_data
        )
        source_path = output_path if len(stored_video) < len(video_data) else input_path
        _run_ffmpeg(
            ffmpeg,
            [
                "-i", str(source_path),
                "-frames:v", "1",
                "-vf", scale_filter.format(MAX_THUMBNAIL_DIMENSION),
                "-an", "-sn", "-dn",
                str(thumbnail_path),
            ],
        )
        if not thumbnail_path.is_file() or thumbnail_path.stat().st_size == 0:
            raise ValueError("No se pudo crear la miniatura del video.")
        return stored_video, _thumbnail_bytes_from_data(thumbnail_path.read_bytes())


def _thumbnail_bytes(image):
    thumbnail = image.copy()
    thumbnail.thumbnail(
        (MAX_THUMBNAIL_DIMENSION, MAX_THUMBNAIL_DIMENSION),
        Image.Resampling.LANCZOS,
    )
    output = io.BytesIO()
    thumbnail.save(output, format="WEBP", quality=76, method=5)
    return output.getvalue()


def _thumbnail_bytes_from_data(image_data):
    try:
        with Image.open(io.BytesIO(image_data)) as image:
            image.load()
            return _thumbnail_bytes(image)
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("No se pudo leer el cuadro de miniatura del video.") from error


def _run_ffmpeg(executable, arguments):
    try:
        result = subprocess.run(
            [executable, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *arguments],
            check=False,
            capture_output=True,
            timeout=FFMPEG_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise ValueError("El procesamiento del video excedió el tiempo permitido.") from error
    if result.returncode != 0:
        raise ValueError("No se pudo procesar el video. Comprueba que sea un archivo MP4 o WebM válido.")
