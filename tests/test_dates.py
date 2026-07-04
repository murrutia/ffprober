from datetime import datetime, timezone

import pytest

from ffprober.dates import ensure_tz, guess_date_from_path, parse_date


class TestParseDate:
    def test_iso_with_z(self):
        d = parse_date("2021-12-05T10:03:13Z")
        assert (d.year, d.month, d.day, d.hour) == (2021, 12, 5, 10)

    def test_exif_colons(self):
        d = parse_date("2021:12:05 10:03:13")
        assert (d.year, d.month, d.day, d.second) == (2021, 12, 5, 13)

    def test_invalid_raises(self):
        with pytest.raises((ValueError, TypeError)):
            parse_date("pas une date")


class TestEnsureTz:
    def test_naive_becomes_utc(self):
        d = ensure_tz(datetime(2021, 12, 5))
        assert d.tzinfo is not None
        assert d.utcoffset().total_seconds() == 0

    def test_aware_untouched(self):
        d = datetime(2021, 12, 5, tzinfo=timezone.utc)
        assert ensure_tz(d) is d


class TestGuessDateFromPath:
    def test_gmt_format(self):
        d = guess_date_from_path("/x/GMT20211205-100313_meeting.mp4")
        assert (d.year, d.month, d.day, d.hour, d.minute) == (2021, 12, 5, 10, 3)

    def test_full_datetime_format(self):
        d = guess_date_from_path("/x/video_2021-12-05_10-03-13_final.mkv")
        assert (d.year, d.hour, d.second) == (2021, 10, 13)

    def test_date_only(self):
        d = guess_date_from_path("/x/vacances 2021-12-05.mp4")
        assert (d.year, d.month, d.day) == (2021, 12, 5)

    def test_six_digits(self):
        d = guess_date_from_path("/x/rec-211205.mp4")
        assert (d.year, d.month, d.day) == (2021, 12, 5)

    def test_six_digits_invalid_date_ignored(self):
        # 259999 n'est pas une date : on retombe sur la date courante (fichier absent)
        d = guess_date_from_path("/nonexistent/rec-259999.mp4")
        assert d.year >= 2026

    def test_fallback_is_tz_aware(self):
        d = guess_date_from_path("/nonexistent/video.mp4")
        assert d.tzinfo is not None
