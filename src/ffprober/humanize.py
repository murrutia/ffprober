"""Formatage lisible : durées, tailles, bitrates, dates, langues.

Le modèle (FFProbe, streams) renvoie des valeurs typées ; ce module les
transforme en chaînes destinées à l'affichage.
"""

import os
from datetime import datetime

DATETIME_HUMAN_FORMAT = os.getenv("DATETIME_HUMAN_FORMAT", "%Y-%m-%d %Hh%Mm%Ss")

LANGUAGE_NAMES = {
    "afr": "Afrikaans",
    "ara": "العربية",
    "eng": "English",
    "spa": "Español",
    "epo": "Esperanto",
    "fra": "Français",
    "fre": "Français",
    "ger": "Deutsch",
    "deu": "Deutsch",
    "ita": "Italiano",
    "jpn": "日本語",
    "kor": "한국어",
    "nld": "Nederlands",
    "por": "Português",
    "swe": "Svenska",
    "tur": "Türkçe",
    "zho": "中文",
}

_PREFIXES = ["", "K", "M", "G", "T"]


def si_value(value: float | int, factor: int = 1024) -> str:
    """Réduit une valeur avec un préfixe K/M/G/T : si_value(1536) → '1.5K'."""
    value = float(value)
    i = 0
    while value >= factor and i < len(_PREFIXES) - 1:
        value = value / factor
        i += 1
    return f"{round(value, 2):g}{_PREFIXES[i]}"


def format_size(nbytes: int | None, factor: int = 1024) -> str:
    """Formate une taille en octets : 1572864 → '1.5Mo'."""
    if nbytes is None:
        return "N/A"
    return si_value(nbytes, factor) + "o"


def format_bitrate(bps: float | int | None) -> str:
    """Formate un bitrate en bits/s : 2500000 → '2.5Mb/s'."""
    if not bps or bps <= 0:
        return "N/A"
    return si_value(bps, 1000) + "b/s"


def format_frequency(hz: int | None) -> str:
    """Formate une fréquence : 44100 → '44.1KHz'."""
    if not hz:
        return "N/A"
    return si_value(hz, 1000) + "Hz"


def format_duration(seconds: float | int | None, short: bool = True) -> str:
    """Convertit une durée en secondes en chaîne lisible.

    Si short est True, les heures et minutes nulles sont omises :
    3661 → '01h 01m 01s', 61 → '01m 01s'.
    """
    if seconds is None:
        return "N/A"

    total_milliseconds = int(float(seconds) * 1000)
    ms = total_milliseconds % 1000
    total_seconds = total_milliseconds // 1000

    s = total_seconds % 60
    m = (total_seconds // 60) % 60
    h = total_seconds // 3600

    parts = []
    if h > 0 or not short:
        parts.append(f"{h:02d}h")
    if h > 0 or m > 0 or not short:
        parts.append(f"{m:02d}m")
    parts.append(f"{s:02d}s")

    result = " ".join(parts)
    if ms > 0 and not short:
        result += f"{ms:03d}ms"
    return result


def format_datetime(dt: datetime | None, fmt: str = DATETIME_HUMAN_FORMAT) -> str:
    """Formate un datetime pour l'affichage."""
    return dt.strftime(fmt) if dt else "N/A"


def language_name(code: str | None) -> str | None:
    """Nom complet d'un code langue ISO 639-2 ('fra' → 'Français'), ou le code inconnu tel quel."""
    if code is None:
        return None
    return LANGUAGE_NAMES.get(code, code)
