"""Couche basse : invocation de ffprobe et récupération de sa sortie brute."""

import json
import os
import shutil
from pathlib import Path
from subprocess import run

from .errors import FFProbeError

FFPROBE_PATH = os.getenv("FFPROBE_PATH", "ffprobe")


def ffprobe_raw(filepath: Path | str, ffprobe_path: str | None = None) -> dict:
    """Lance ffprobe sur le fichier et renvoie sa sortie JSON (streams, format, chapters).

    Lève FFProbeError si l'exécutable est introuvable, si ffprobe échoue
    (fichier absent, corrompu, format inconnu…) ou si sa sortie est illisible.
    """
    exe = ffprobe_path or FFPROBE_PATH
    if shutil.which(exe) is None:
        raise FFProbeError(filepath, f"exécutable ffprobe introuvable : {exe}")

    command = [
        exe,
        "-v", "error",
        "-show_entries", "streams:format:chapters",
        "-of", "json",
        str(filepath),
    ]
    result = run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise FFProbeError(filepath, "ffprobe a échoué", stderr=result.stderr)

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as e:
        raise FFProbeError(filepath, f"sortie ffprobe illisible : {e}", stderr=result.stderr)


def packet_sizes(filepath: Path | str, ffprobe_path: str | None = None) -> dict[int, int]:
    """Somme la taille des paquets, par index de stream.

    Attention : ffprobe lit alors le fichier en entier, ce qui peut prendre
    plusieurs secondes sur un gros fichier. Utile pour estimer les bitrates
    absents des métadonnées (cas fréquent en MKV).
    """
    exe = ffprobe_path or FFPROBE_PATH
    command = [
        exe,
        "-v", "error",
        "-show_entries", "packet=stream_index,size",
        "-of", "csv=p=0",
        str(filepath),
    ]
    result = run(command, capture_output=True, text=True)

    sizes: dict[int, int] = {}
    for line in result.stdout.splitlines():
        parts = line.split(",")
        if len(parts) != 2:
            continue
        try:
            idx, size = int(parts[0]), int(parts[1])
        except ValueError:
            continue
        sizes[idx] = sizes.get(idx, 0) + size
    return sizes
