from ffprober.humanize import (
    format_bitrate,
    format_duration,
    format_frequency,
    format_size,
    language_name,
    si_value,
)


class TestSiValue:
    def test_below_factor(self):
        assert si_value(512) == "512"

    def test_exact_factor(self):
        assert si_value(1024) == "1K"

    def test_decimal(self):
        assert si_value(1536) == "1.5K"

    def test_decimal_factor_1000(self):
        assert si_value(2_500_000, 1000) == "2.5M"


class TestFormatters:
    def test_size(self):
        assert format_size(1536) == "1.5Ko"
        assert format_size(None) == "N/A"

    def test_bitrate(self):
        assert format_bitrate(2_500_000) == "2.5Mb/s"
        assert format_bitrate(None) == "N/A"
        assert format_bitrate(0) == "N/A"

    def test_frequency(self):
        assert format_frequency(44100) == "44.1KHz"


class TestFormatDuration:
    def test_hours(self):
        assert format_duration(3661) == "01h 01m 01s"

    def test_short_skips_zero_hours(self):
        assert format_duration(61) == "01m 01s"

    def test_short_skips_zero_minutes(self):
        assert format_duration(5) == "05s"

    def test_long_format(self):
        assert format_duration(5, short=False) == "00h 00m 05s"

    def test_milliseconds_in_long_format(self):
        assert format_duration(5.5, short=False) == "00h 00m 05s500ms"

    def test_none(self):
        assert format_duration(None) == "N/A"


class TestLanguageName:
    def test_known(self):
        assert language_name("fra") == "Français"

    def test_unknown_returns_code(self):
        assert language_name("xyz") == "xyz"

    def test_none(self):
        assert language_name(None) is None
