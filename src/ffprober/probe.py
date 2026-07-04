"""Classe principale : analyse d'un fichier media et accès typé à toutes ses pistes."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from .dates import ensure_tz, guess_date_from_path, parse_date
from .raw import ffprobe_raw, packet_sizes
from .streams import AudioStream, DataStream, Stream, SubtitleStream, VideoStream

_DATE_TAG_RE = re.compile(r"(time|date)$", re.IGNORECASE)


class FFProbe:
    """Analyse un fichier media avec ffprobe et expose ses pistes typées.

    Lève FFProbeError à la construction si le fichier ne peut pas être analysé.

    >>> ffp = FFProbe("film.mkv")
    >>> ffp.video.resolution, float(ffp.video.frame_rate)
    ('1920x1080', 24.0)
    >>> [a.language for a in ffp.audios]
    ['fra', 'eng']
    """

    def __init__(self, filepath: Path | str, ffprobe_path: str | None = None):
        self.filepath = Path(filepath)
        self._ffprobe_path = ffprobe_path
        self._load(ffprobe_raw(self.filepath, ffprobe_path))

    @classmethod
    def from_raw(cls, raw: dict, filepath: Path | str = "<raw>") -> "FFProbe":
        """Construit une instance depuis une sortie ffprobe déjà obtenue
        (sans lancer de sous-processus). Utile pour les tests."""
        obj = cls.__new__(cls)
        obj.filepath = Path(filepath)
        obj._ffprobe_path = None
        obj._load(raw)
        return obj

    def _load(self, raw: dict):
        self.raw = raw
        self.format: dict = raw.get("format", {})
        self.chapters: list[dict] = raw.get("chapters", [])
        self._packet_sizes_cache: dict[int, int] | None = None

        self.videos: list[VideoStream] = []
        self.audios: list[AudioStream] = []
        self.subtitles: list[SubtitleStream] = []
        self.data_streams: list[DataStream] = []
        self.attached_pics: list[VideoStream] = []
        self.other_streams: list[Stream] = []

        for s in raw.get("streams", []):
            codec_type = s.get("codec_type")
            if codec_type == "video":
                vs = VideoStream(s, self)
                # Les pochettes embarquées se présentent comme des pistes vidéo
                (self.attached_pics if vs.is_attached_pic else self.videos).append(vs)
            elif codec_type == "audio":
                self.audios.append(AudioStream(s, self))
            elif codec_type == "subtitle":
                self.subtitles.append(SubtitleStream(s, self))
            elif codec_type == "data":
                self.data_streams.append(DataStream(s, self))
            else:
                self.other_streams.append(Stream(s, self))

    # ---------------------------------------------------------------- pistes

    @property
    def streams(self) -> list[Stream]:
        """Toutes les pistes, dans l'ordre de leur index."""
        all_streams = (
            self.videos + self.audios + self.subtitles
            + self.data_streams + self.attached_pics + self.other_streams
        )
        return sorted(all_streams, key=lambda s: s.index if s.index is not None else -1)

    @property
    def video(self) -> VideoStream | None:
        """La piste vidéo principale (la première hors pochettes), ou None."""
        return self.videos[0] if self.videos else None

    @property
    def audio(self) -> AudioStream | None:
        """La piste audio principale, ou None."""
        return self.audios[0] if self.audios else None

    @property
    def subtitle(self) -> SubtitleStream | None:
        return self.subtitles[0] if self.subtitles else None

    # ------------------------------------------------------------- conteneur

    @property
    def duration(self) -> float | None:
        d = self.format.get("duration")
        try:
            return float(d) if d is not None else None
        except ValueError:
            return None

    @property
    def size(self) -> int | None:
        """Taille du fichier en octets (métadonnées, sinon stat du fichier)."""
        s = self.format.get("size")
        if s is not None:
            return int(s)
        if self.filepath.exists():
            return self.filepath.stat().st_size
        return None

    @property
    def bit_rate(self) -> int | None:
        """Bitrate global du conteneur."""
        br = self.format.get("bit_rate")
        try:
            return int(float(br)) if br is not None and float(br) > 0 else None
        except ValueError:
            return None

    @property
    def tags(self) -> dict:
        return self.format.get("tags", {})

    def get_tag(self, key: str, default=None):
        return self.tags.get(key, default)

    def tags_matching(self, pattern: str) -> dict:
        """Les tags du conteneur dont la clé matche le motif (regex, insensible à la casse)."""
        return {
            k: v for k, v in self.tags.items() if re.search(pattern, k, re.IGNORECASE)
        }

    # ----------------------------------------------------------------- dates

    @property
    def creation_time(self) -> datetime | None:
        """La plus ancienne date trouvée dans les tags du conteneur, ou None.

        Toutes les clés se terminant par 'time' ou 'date' sont considérées.
        """
        dates = self._tag_dates()
        return min(dates) if dates else None

    def best_creation_time(self, use_path: bool = True) -> datetime:
        """La plus ancienne date entre les tags et, si use_path, celle déduite
        du chemin du fichier (à défaut : date du fichier ou date courante).

        Contrairement à creation_time, renvoie toujours une date — au prix
        d'heuristiques qui peuvent se tromper.
        """
        dates = self._tag_dates()
        if use_path or not dates:
            dates.append(guess_date_from_path(self.filepath))
        return min(dates)

    def _tag_dates(self) -> list[datetime]:
        dates = []
        for key, value in self.tags.items():
            if not _DATE_TAG_RE.search(key):
                continue
            try:
                dates.append(ensure_tz(parse_date(value)))
            except (ValueError, TypeError, OverflowError):
                pass
        return dates

    # ------------------------------------------------------------- bitrates

    def _estimate_bit_rate(self, stream: Stream) -> int | None:
        duration = self.duration
        if not duration or stream.index is None or not self.filepath.exists():
            return None
        nbytes = self._packet_sizes().get(stream.index)
        return int(nbytes * 8 / duration) if nbytes else None

    def _packet_sizes(self) -> dict[int, int]:
        if self._packet_sizes_cache is None:
            self._packet_sizes_cache = packet_sizes(self.filepath, self._ffprobe_path)
        return self._packet_sizes_cache

    # -------------------------------------------------------------- rapport

    def summary(self) -> dict:
        """Rapport synthétique, sérialisable en JSON, listant toutes les pistes."""
        from .humanize import (
            format_bitrate,
            format_duration,
            format_frequency,
            format_size,
            language_name,
        )

        def common(s: Stream) -> dict:
            return {
                "index": s.index,
                "codec": s.codec,
                "language": s.language,
                "language_name": language_name(s.language),
                "title": s.title,
                "bit_rate": s.bit_rate,
                "bit_rate_human": format_bitrate(s.bit_rate),
            }

        return {
            "path": str(self.filepath),
            "duration": self.duration,
            "duration_human": format_duration(self.duration),
            "size": self.size,
            "size_human": format_size(self.size),
            "bit_rate": self.bit_rate,
            "bit_rate_human": format_bitrate(self.bit_rate),
            "creation_time": ct.isoformat() if (ct := self.creation_time) else None,
            "tags": self.tags,
            "chapters": len(self.chapters),
            "videos": [
                common(v) | {
                    "resolution": v.resolution,
                    "frame_rate": float(v.frame_rate) if v.frame_rate else None,
                    "pix_fmt": v.pix_fmt,
                    "sar": str(v.sar),
                    "dar": str(v.dar) if v.dar else None,
                    "rotation": v.rotation,
                    "bpp": v.bpp,
                }
                for v in self.videos
            ],
            "audios": [
                common(a) | {
                    "sample_rate": a.sample_rate,
                    "sample_rate_human": format_frequency(a.sample_rate),
                    "channels": a.channels,
                    "channel_layout": a.channel_layout,
                }
                for a in self.audios
            ],
            "subtitles": [common(s) for s in self.subtitles],
            "attached_pics": len(self.attached_pics),
        }

    def __repr__(self):
        return (
            f"<FFProbe {self.filepath.name!r} "
            f"video×{len(self.videos)} audio×{len(self.audios)} subtitle×{len(self.subtitles)}>"
        )
