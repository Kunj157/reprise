from pathlib import Path

import pytest
from test_rebuild import block, drive_past

from reprise.recording import Recording, RecordingError
from reprise.view import write

CLOSED = block(2.925, -0.4, 3.225, 0.8)


def test_a_view_shows_both_drives(tmp_path: Path) -> None:
    recording = drive_past(CLOSED)
    recording.result, recording.result_time = "aborted", 7.0
    write(tmp_path / "both.rrd", recording, recording)
    content = (tmp_path / "both.rrd").read_bytes()
    assert content.startswith(b"RRF")
    write(tmp_path / "one.rrd", recording)
    assert (tmp_path / "one.rrd").stat().st_size < len(content)


def test_a_recording_without_a_map_has_no_view(tmp_path: Path) -> None:
    with pytest.raises(RecordingError):
        write(tmp_path / "none.rrd", Recording())
