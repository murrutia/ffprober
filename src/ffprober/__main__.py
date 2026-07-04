"""CLI minimale : `ffprober <fichier>` ou `python -m ffprober <fichier>`."""

import argparse
import json
import sys

from . import FFProbe, FFProbeError


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="ffprober",
        description="Affiche un rapport JSON des pistes d'un fichier media.",
    )
    parser.add_argument("file", help="fichier media à analyser")
    parser.add_argument(
        "--raw", action="store_true", help="sortie ffprobe brute au lieu du rapport"
    )
    args = parser.parse_args()

    try:
        ffp = FFProbe(args.file)
    except FFProbeError as e:
        print(e, file=sys.stderr)
        return 1

    data = ffp.raw if args.raw else ffp.summary()
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
