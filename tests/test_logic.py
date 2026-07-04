"""Tests de la logique métier via FFProbe.from_raw, sans lancer ffprobe."""

from fractions import Fraction

from ffprober import FFProbe


def make_probe(streams=None, format=None):
    return FFProbe.from_raw({"streams": streams or [], "format": format or {}})


def video_stream(**overrides):
    data = {
        "index": 0,
        "codec_type": "video",
        "codec_name": "h264",
        "width": 1920,
        "height": 1080,
        "avg_frame_rate": "25/1",
        "r_frame_rate": "25/1",
        "time_base": "1/90000",
        "disposition": {"attached_pic": 0},
    }
    data.update(overrides)
    return data


class TestStreamDispatch:
    def test_multi_audio_all_listed(self):
        probe = make_probe([
            video_stream(),
            {"index": 1, "codec_type": "audio", "codec_name": "aac",
             "tags": {"language": "fra"}},
            {"index": 2, "codec_type": "audio", "codec_name": "ac3",
             "tags": {"language": "eng"}},
        ])
        assert [a.language for a in probe.audios] == ["fra", "eng"]
        assert probe.audio.codec == "aac"
        assert [s.index for s in probe.streams] == [0, 1, 2]

    def test_attached_pic_is_not_a_video(self):
        probe = make_probe([
            {"index": 0, "codec_type": "video", "codec_name": "mjpeg",
             "width": 500, "height": 500, "disposition": {"attached_pic": 1}},
            {"index": 1, "codec_type": "audio", "codec_name": "mp3"},
        ])
        assert probe.videos == []
        assert probe.video is None
        assert len(probe.attached_pics) == 1
        assert probe.audio is not None


class TestVideoStream:
    def test_basic_properties(self):
        v = make_probe([video_stream()]).video
        assert v.width == 1920
        assert v.height == 1080
        assert v.resolution == "1920x1080"
        assert v.ratio == Fraction(16, 9)
        assert v.time_scale == 90000

    def test_frame_rate_prefers_avg(self):
        v = make_probe([video_stream(avg_frame_rate="24000/1001", r_frame_rate="30/1")]).video
        assert v.frame_rate == Fraction(24000, 1001)

    def test_frame_rate_falls_back_when_avg_invalid(self):
        v = make_probe([video_stream(avg_frame_rate="0/0", r_frame_rate="25/1")]).video
        assert v.frame_rate == Fraction(25)

    def test_frame_rate_none_when_all_invalid(self):
        v = make_probe([video_stream(avg_frame_rate="0/0", r_frame_rate="0/0")]).video
        assert v.frame_rate is None

    def test_nb_frames_is_an_int(self):
        v = make_probe([video_stream(nb_frames="1500")]).video
        assert v.nb_frames == 1500

    def test_estimate_nb_frames_from_duration(self):
        probe = make_probe([video_stream()], format={"duration": "10.0"})
        assert probe.video.estimate_nb_frames() == 250.0


class TestAspectRatios:
    def test_sar_defaults_to_one(self):
        v = make_probe([video_stream()]).video
        assert v.sar == Fraction(1)

    def test_sar_zero_means_unspecified(self):
        v = make_probe([video_stream(sample_aspect_ratio="0:1")]).video
        assert v.sar == Fraction(1)

    def test_dar_explicit(self):
        v = make_probe([video_stream(display_aspect_ratio="16:9")]).video
        assert v.dar == Fraction(16, 9)

    def test_dar_from_sar(self):
        v = make_probe([
            video_stream(width=720, height=576, sample_aspect_ratio="16:15")
        ]).video
        assert v.dar == Fraction(4, 3)

    def test_dar_known_resolution_heuristic(self):
        v = make_probe([video_stream(width=720, height=576)]).video
        assert v.dar == Fraction(4, 3)
        v = make_probe([video_stream(width=1440, height=1080)]).video
        assert v.dar == Fraction(16, 9)

    def test_dar_defaults_to_pixel_ratio(self):
        v = make_probe([video_stream(width=1280, height=720)]).video
        assert v.dar == Fraction(16, 9)


class TestRotation:
    def test_no_rotation(self):
        assert make_probe([video_stream()]).video.rotation == 0

    def test_rotation_from_display_matrix_not_first_entry(self):
        v = make_probe([video_stream(side_data_list=[
            {"side_data_type": "Mastering display metadata"},
            {"side_data_type": "Display Matrix", "rotation": -90},
        ])]).video
        assert v.rotation == 270

    def test_rotation_from_legacy_tag(self):
        v = make_probe([video_stream(tags={"rotate": "180"})]).video
        assert v.rotation == 180


class TestBitrates:
    def test_bit_rate_native(self):
        v = make_probe([video_stream(bit_rate="2500000")]).video
        assert v.bit_rate == 2500000

    def test_bit_rate_from_mkv_bps_tag(self):
        v = make_probe([video_stream(tags={"BPS": "1500000"})]).video
        assert v.bit_rate == 1500000

    def test_bit_rate_missing(self):
        v = make_probe([video_stream()]).video
        assert v.bit_rate is None

    def test_estimated_bit_rate_without_file_is_none(self):
        # from_raw ne pointe vers aucun fichier réel : pas de scan possible
        v = make_probe([video_stream()], format={"duration": "10"}).video
        assert v.estimated_bit_rate() is None

    def test_bpp(self):
        v = make_probe([video_stream(bit_rate="2500000")]).video
        assert v.bpp == round(2500000 / 25 / 1920 / 1080, 6)

    def test_bpp_none_when_no_bitrate(self):
        assert make_probe([video_stream()]).video.bpp is None


class TestContainer:
    def test_duration_and_size(self):
        probe = make_probe(format={"duration": "12.5", "size": "1024"})
        assert probe.duration == 12.5
        assert probe.size == 1024

    def test_missing_values_are_none(self):
        probe = make_probe()
        assert probe.duration is None
        assert probe.bit_rate is None
        assert probe.video is None

    def test_creation_time_earliest_tag_wins(self):
        probe = make_probe(format={"tags": {
            "creation_time": "2022-01-01T00:00:00Z",
            "com.apple.quicktime.creationdate": "2021-06-15T12:00:00Z",
        }})
        assert probe.creation_time.year == 2021

    def test_creation_time_exif_format(self):
        probe = make_probe(format={"tags": {"creation_time": "2021:12:05 10:03:13"}})
        ct = probe.creation_time
        assert (ct.year, ct.month, ct.day) == (2021, 12, 5)

    def test_creation_time_none_without_tags(self):
        assert make_probe().creation_time is None

    def test_tags_matching(self):
        probe = make_probe(format={"tags": {
            "creation_time": "x", "DATE_RELEASED": "y", "title": "z",
        }})
        assert set(probe.tags_matching(r"(time|date)")) == {"creation_time", "DATE_RELEASED"}

    def test_summary_is_json_serializable(self):
        import json

        probe = make_probe(
            [video_stream(bit_rate="2500000"),
             {"index": 1, "codec_type": "audio", "codec_name": "aac",
              "sample_rate": "48000", "channels": 2}],
            format={"duration": "2.0", "size": "100000"},
        )
        report = probe.summary()
        json.dumps(report)
        assert len(report["videos"]) == 1
        assert len(report["audios"]) == 1
        assert report["videos"][0]["resolution"] == "1920x1080"
