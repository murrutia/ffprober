"""Analyse de dates : métadonnées de fichiers media et heuristiques sur les chemins."""

import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from dateutil.parser import parse as _dateutil_parse

    _HAS_DATEUTIL = True
except ImportError:
    _HAS_DATEUTIL = False

_BASIC_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y",
]


def ensure_tz(d: datetime) -> datetime:
    """Localise un datetime en UTC s'il est naïf, pour permettre les comparaisons."""
    if d.tzinfo is None or d.tzinfo.utcoffset(d) is None:
        d = d.replace(tzinfo=ZoneInfo("UTC"))
    return d


def _parse_basic(dt_str: str) -> datetime:
    dt_str = dt_str.strip()
    try:
        if dt_str.endswith("Z"):
            dt_str = dt_str[:-1] + "+00:00"
        return datetime.fromisoformat(dt_str)
    except ValueError:
        pass

    dt_str = dt_str.replace("_", " ")
    for fmt in _BASIC_FORMATS:
        try:
            return datetime.strptime(dt_str, fmt)
        except ValueError:
            continue

    raise ValueError(f"Format de date non supporté : {dt_str}")


def parse_date(dt_str: str) -> datetime:
    """Parse une chaîne de date, y compris le format Exif '2021:12:05 10:03:13'.

    Utilise python-dateutil s'il est installé, sinon un parseur basique.
    Lève ValueError si rien ne fonctionne.
    """
    parse = _dateutil_parse if _HAS_DATEUTIL else _parse_basic
    try:
        return parse(dt_str)
    except (ValueError, TypeError, OverflowError):
        # Format Exif : la partie date utilise ':' comme séparateur
        if r := re.match(r"^(\d{4}):(\d{2}):(\d{2})(.*)$", dt_str):
            return parse(f"{r[1]}-{r[2]}-{r[3]}{r[4]}")
        raise


def guess_date_from_path(filepath: Path | str) -> datetime:
    """Tente d'extraire une date du chemin du fichier.

    À défaut, retombe sur la date de création/modification du fichier,
    ou sur la date courante si le fichier n'existe pas. Le résultat est
    donc une heuristique : toujours renseigné, jamais garanti exact.
    """
    filepath = Path(filepath)

    # Les exemples qui suivent utilisent l'instant : 10:03:13 05/12/2021
    # et l'expression '(^)' représente un caractère non numérique
    parts = filepath.absolute().as_posix().split("/")
    for part in reversed(parts):
        # format : GMT20211205-100313(^)
        if r := re.search(r"GMT([0-9]{8}-[0-9]{6})([^0-9]|$)", part):
            try:
                return ensure_tz(datetime.strptime(r[1], "%Y%m%d-%H%M%S"))
            except ValueError:
                pass

        # format : 2021-12-05_10-03-13(^)
        if r := re.search(
            r"([1-2][0-9]{3}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}-[0-9]{2})([^0-9]|$)",
            part,
        ):
            try:
                return ensure_tz(datetime.strptime(r[1], "%Y-%m-%d_%H-%M-%S"))
            except ValueError:
                pass

        # format : 2021-12-05(^)
        if r := re.search(r"([1-2][0-9]{3}-[0-9]{2}-[0-9]{2})([^0-9]|$)", part):
            try:
                return ensure_tz(datetime.strptime(r[1], "%Y-%m-%d"))
            except ValueError:
                pass

        # format : 211205(^) — année sur 2 chiffres, ex: 211205 → 05/12/2021.
        # Toute suite de 6 chiffres formant une date valide matche : faux positifs possibles.
        if r := re.search(r"([0-9]{6})([^0-9]|$)", part):
            try:
                return ensure_tz(datetime.strptime(r[1], "%y%m%d"))
            except ValueError:
                pass

    if filepath.exists():
        fstat = filepath.stat()
        ts = fstat.st_ctime or fstat.st_mtime
        return datetime.fromtimestamp(ts).astimezone()

    return datetime.today().astimezone()
