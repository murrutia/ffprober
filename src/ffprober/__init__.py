"""ffprober — wrapper Python typé autour de ffprobe.

Usage :
    from ffprober import FFProbe, FFProbeError

    ffp = FFProbe("film.mkv")           # lève FFProbeError en cas d'échec
    ffp.video.resolution                # '1920x1080'
    [a.language for a in ffp.audios]    # toutes les pistes audio
"""

from .errors import FFProbeError
from .probe import FFProbe
from .raw import ffprobe_raw
from .streams import AudioStream, DataStream, Stream, SubtitleStream, VideoStream

__version__ = "0.1.0"

__all__ = [
    "FFProbe",
    "FFProbeError",
    "ffprobe_raw",
    "Stream",
    "VideoStream",
    "AudioStream",
    "SubtitleStream",
    "DataStream",
]
