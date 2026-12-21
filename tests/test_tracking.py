"""Tests of the object tracker on hand-written slots."""

from videogames_utils.events.tracking import find_tracks


def _tracks(ids, visible=None, **options):
    """Tracks of one slot whose id on each frame is ``ids`` (0: nothing visible)."""
    seen = visible or [bool(i) for i in ids]
    return [(t.type_id, t.frame_start, t.frame_stop)
            for t in find_tracks(len(ids), 1, lambda s, f: seen[f], lambda s, f: ids[f],
                                 min_frames=1, **options)]


def test_one_object_is_one_track():
    assert _tracks([0, 0, 7, 7, 7, 0]) == [(7, 2, 4)]


def test_a_short_gap_is_bridged():
    assert _tracks([7, 7, 0, 0, 7, 7], debounce=2) == [(7, 0, 5)]
    assert _tracks([7, 7, 0, 0, 7, 7], debounce=1) == [(7, 0, 1), (7, 4, 5)]


def test_by_default_a_track_keeps_its_first_id():
    assert _tracks([7, 7, 9, 9, 9]) == [(7, 0, 4)]


def test_split_on_id_change():
    assert _tracks([7, 7, 9, 9, 9], split_on_id_change=True) == [(7, 0, 1), (9, 2, 4)]


def test_split_applies_after_a_bridged_gap():
    ids, seen = [7, 7, 9, 9, 9, 9], [True, True, False, False, True, True]
    assert _tracks(ids, seen, debounce=3) == [(7, 0, 5)]
    assert _tracks(ids, seen, debounce=3, split_on_id_change=True) == [(7, 0, 1), (9, 4, 5)]


def test_the_filter_applies_to_each_part():
    assert _tracks([7, 7, 9, 9, 9], split_on_id_change=True, keep=lambda tid: tid == 9) == [(9, 2, 4)]


def test_split_at_a_frame_the_caller_names():
    assert _tracks([7, 7, 7, 7, 7], split_at=lambda slot, frame: frame == 3) == [(7, 0, 2), (7, 3, 4)]
