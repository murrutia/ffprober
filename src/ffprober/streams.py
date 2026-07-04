"""Modèle typé des pistes d'un fichier media.

Chaque classe enveloppe le dictionnaire brut renvoyé par ffprobe (accessible
via .data / .get()) et expose des propriétés typées. Les valeurs absentes
donnent None plutôt qu'une valeur neutre déguisée.
"""

from __future__ import annotations

from fractions import Fraction
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .probe import FFProbe

# Résolutions dont le DAR d'usage diffère du simple rapport largeur/hauteur
# quand ni le DAR ni le SAR ne sont renseignés (héritages SD/HDV).
_KNOWN_DARS = {
    (720, 576): Fraction(4, 3),
    (960, 720): Fraction(16, 9),
    (1440, 1080): Fraction(16, 9),
}


def _fraction_or_none(value: str | None) -> Fraction | None:
    """Parse '16:9' ou '30000/1001' en Fraction ; None si absent ou invalide (ex: '0/0')."""
    if not value:
        return None
    try:
        return Fraction(str(value).replace(":", "/"))
    except (ValueError, ZeroDivisionError):
        return None


def _int_or_none(value) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


class Stream:
    """Piste générique. Les sous-classes ajoutent les propriétés propres à leur type."""

    def __init__(self, data: dict, probe: "FFProbe | None" = None):
        self.data = data
        self._probe = probe

    def get(self, key: str, default=None):
        """Accès direct à une entrée du dictionnaire brut de ffprobe."""
        return self.data.get(key, default)

    @property
    def index(self) -> int | None:
        return _int_or_none(self.data.get("index"))

    @property
    def codec_type(self) -> str | None:
        return self.data.get("codec_type")

    @property
    def codec(self) -> str | None:
        return self.data.get("codec_name") or self.data.get("codec_tag_string")

    @property
    def tags(self) -> dict:
        return self.data.get("tags", {})

    @property
    def language(self) -> str | None:
        """Code langue ISO 639-2 ('fra', 'eng'…) ou None."""
        return self.tags.get("language")

    @property
    def title(self) -> str | None:
        return self.tags.get("title")

    @property
    def disposition(self) -> dict:
        return self.data.get("disposition", {})

    @property
    def side_data_list(self) -> list[dict]:
        return self.data.get("side_data_list", [])

    @property
    def time_base(self) -> Fraction | None:
        return _fraction_or_none(self.data.get("time_base"))

    @property
    def time_scale(self) -> int | None:
        """Dénominateur du time_base (ex: 1/90000 → 90000)."""
        tb = self.time_base
        return tb.denominator if tb is not None else None

    @property
    def duration(self) -> float | None:
        """Durée de la piste, ou à défaut celle du conteneur."""
        d = self.data.get("duration")
        if d is not None:
            try:
                return float(d)
            except ValueError:
                pass
        return self._probe.duration if self._probe else None

    @property
    def bit_rate(self) -> int | None:
        """Bitrate déclaré (champ natif, puis tags BPS écrits par ex. par MKVToolNix)."""
        br = self.data.get("bit_rate")
        if br is not None:
            try:
                if float(br) > 0:
                    return int(float(br))
            except ValueError:
                pass
        for key in ("BPS", "BPS-eng", "bps"):
            if key in self.tags:
                try:
                    return int(float(self.tags[key]))
                except ValueError:
                    pass
        return None

    def estimated_bit_rate(self) -> int | None:
        """Bitrate déclaré, ou estimé en sommant la taille des paquets.

        L'estimation lit le fichier en entier via ffprobe (coûteux, mais le
        résultat est mis en cache au niveau du FFProbe parent).
        """
        if (br := self.bit_rate) is not None:
            return br
        if self._probe is None:
            return None
        return self._probe._estimate_bit_rate(self)

    def __repr__(self):
        return f"<{type(self).__name__} #{self.index} {self.codec}>"


class VideoStream(Stream):

    @property
    def width(self) -> int | None:
        return _int_or_none(self.data.get("width"))

    @property
    def height(self) -> int | None:
        return _int_or_none(self.data.get("height"))

    @property
    def resolution(self) -> str | None:
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return None

    @property
    def ratio(self) -> Fraction | None:
        """Rapport largeur/hauteur en pixels (indépendant du SAR)."""
        if self.width and self.height:
            return Fraction(self.width, self.height)
        return None

    @property
    def frame_rate(self) -> Fraction | None:
        """Cadence d'images. Privilégie avg_frame_rate (fiable en VFR),
        retombe sur r_frame_rate. None si aucun n'est exploitable ('0/0'…)."""
        for key in ("avg_frame_rate", "r_frame_rate"):
            fr = _fraction_or_none(self.data.get(key))
            if fr:
                return fr
        return None

    @property
    def pix_fmt(self) -> str | None:
        return self.data.get("pix_fmt")

    @property
    def nb_frames(self) -> int | None:
        """Nombre d'images déclaré dans les métadonnées (souvent absent en MKV)."""
        return _int_or_none(self.data.get("nb_frames"))

    def estimate_nb_frames(self) -> float | None:
        """Nombre d'images déclaré, sinon estimé par frame_rate × durée."""
        if (n := self.nb_frames) is not None:
            return float(n)
        if self.frame_rate and self.duration:
            return float(self.frame_rate) * self.duration
        return None

    @property
    def is_attached_pic(self) -> bool:
        """Vrai pour les images embarquées (pochette d'album…), qui ne sont
        pas de vraies pistes vidéo malgré leur codec_type."""
        return bool(self.disposition.get("attached_pic"))

    @property
    def sar(self) -> Fraction:
        """Sample aspect ratio. 1/1 si absent ou indéfini ('0:1')."""
        sar = _fraction_or_none(self.data.get("sample_aspect_ratio"))
        return sar if sar and sar > 0 else Fraction(1)

    @property
    def dar(self) -> Fraction | None:
        """Display aspect ratio : déclaré, sinon SAR × ratio, sinon heuristique
        sur les résolutions SD/HDV connues, sinon le simple ratio des pixels."""
        dar = _fraction_or_none(self.data.get("display_aspect_ratio"))
        if dar and dar > 0:
            return dar

        w, h = self.width, self.height
        if not w or not h:
            return None

        if "sample_aspect_ratio" in self.data:
            sar = _fraction_or_none(self.data["sample_aspect_ratio"])
            if sar and sar > 0:
                return sar * Fraction(w, h)

        return _KNOWN_DARS.get((w, h), Fraction(w, h))

    @property
    def rotation(self) -> int:
        """Rotation d'affichage en degrés, dans [0, 360).

        Typiquement les vidéos filmées en mode portrait. La valeur est
        normalisée modulo 360 car l'option ffmpeg '-display_rotation'
        ne prend que des valeurs positives.
        """
        r = 0
        if (rot := self.tags.get("rotate")) is not None:
            try:
                r = int(rot)
            except (ValueError, TypeError):
                pass
        # La Display Matrix n'est pas forcément la première entrée du side data
        for sd in self.side_data_list:
            if "rotation" in sd:
                try:
                    r = int(sd["rotation"])
                    break
                except (ValueError, TypeError):
                    pass
        return r % 360

    @property
    def bpp(self) -> float | None:
        """Bits par pixel (bitrate / fps / largeur / hauteur), indicateur de qualité."""
        br, fr, w, h = self.bit_rate, self.frame_rate, self.width, self.height
        if not br or not fr or not w or not h:
            return None
        return round(br / float(fr) / w / h, 6)


class AudioStream(Stream):

    @property
    def sample_rate(self) -> int | None:
        return _int_or_none(self.data.get("sample_rate"))

    @property
    def channels(self) -> int | None:
        return _int_or_none(self.data.get("channels"))

    @property
    def channel_layout(self) -> str | None:
        return self.data.get("channel_layout")


class SubtitleStream(Stream):
    pass


class DataStream(Stream):
    pass
