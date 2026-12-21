"""On-screen object tracking for the ``Enemy_*`` events.

Semantics, as specified for these datasets:

* An object's event starts when it becomes **visible on screen** and ends when it leaves
  the screen (or is defeated).
* An object that moves between RAM slots without leaving the screen is **one** event.
* An object that leaves the screen and comes back is **two** events.

The slot-migration diagnostic over 10 mario replays found 2 candidate migrations in 274
visible appearances (0.73%), both in a water level where same-type enemies spawn
continuously and are more likely detector false positives than real migrations. The
tracker is therefore built per-slot, with an optional position-based merge for the games
where per-slot coordinates exist (mario, mario3). mariostars has no per-slot coordinates
and does not need them.

A short debounce merges runs separated by a few frames, because a one-frame flicker of
the slot bookkeeping is not a disappearance the player perceives.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence

#: Frames of invisibility tolerated inside a single track (~67 ms at 60 fps).
DEFAULT_DEBOUNCE = 4

#: Tracks shorter than this are dropped as slot churn rather than perceived objects.
#: Spawner objects (e.g. SMB1's BulletBillCannon) produce runs of a single frame.
DEFAULT_MIN_FRAMES = 5


@dataclass
class Track:
    """One object's continuous visible presence on screen.

    Attributes:
        slot: RAM slot the object occupied when it appeared.
        type_id: Object id at appearance.
        frame_start: First visible frame.
        frame_stop: Last visible frame.
        type_ids: Every id the slot held during the track, in order of first appearance.
            A Green Paratroopa stomped into a Green Koopa changes id mid-track without
            leaving the screen, so this is not always a single value.
        ended_defeated: Set by the caller when the track ended in a defeat rather than
            the object leaving the screen.
    """

    slot: int
    type_id: int
    frame_start: int
    frame_stop: int
    type_ids: List[int]
    ended_defeated: bool = False
    #: ``(frame, method)`` of the defeat that ended this track, when it ended in one.
    defeat: Optional[tuple] = None

    @property
    def n_frames(self) -> int:
        return self.frame_stop - self.frame_start + 1

    @property
    def changed_type(self) -> bool:
        return len(self.type_ids) > 1


def find_tracks(
    n_frames: int,
    n_slots: int,
    visible: Callable[[int, int], bool],
    type_id: Callable[[int, int], int],
    debounce: int = DEFAULT_DEBOUNCE,
    min_frames: int = DEFAULT_MIN_FRAMES,
    keep: Optional[Callable[[int], bool]] = None,
    split_on_id_change: bool = False,
    split_at: Optional[Callable[[int, int], bool]] = None,
) -> List[Track]:
    """Build tracks from per-frame, per-slot visibility.

    Args:
        n_frames: Number of frames in the repetition.
        n_slots: Number of object slots.
        visible: ``visible(slot, frame)`` -> is this slot showing an object on screen?
        type_id: ``type_id(slot, frame)`` -> the object id in this slot on this frame.
        debounce: Merge two runs in the same slot separated by at most this many
            invisible frames. The type is compared only with ``split_on_id_change``.
        min_frames: Drop tracks shorter than this.
        keep: Optional filter on the track's type id; tracks whose id fails it are
            dropped (used to exclude spawners, platforms and scenery).
        split_on_id_change: End a track when the id of its slot changes and start a new
            one on that frame. Without it a track keeps the id it started with for as
            long as the slot stays visible, so an object that takes over the slot of
            another (or an enemy that turns into another, such as a Paratroopa losing
            its wings) is counted under the first one's id.
        split_at: ``split_at(slot, frame)`` -> does another object take the slot on this
            frame? Ends the track and starts a new one there, for a slot that is reused
            for an object of the same id without being freed in between.

    Returns:
        Tracks sorted by onset frame.
    """
    tracks: List[Track] = []

    for slot in range(n_slots):
        current: Optional[Track] = None
        gap = 0
        for frame in range(n_frames):
            if visible(slot, frame):
                tid = type_id(slot, frame)
                if current is not None and (
                        (split_on_id_change and tid != current.type_id)
                        or (split_at is not None and split_at(slot, frame))):
                    tracks.append(current)
                    current = None
                if current is None:
                    current = Track(slot, tid, frame, frame, [tid])
                else:
                    current.frame_stop = frame
                    if tid != current.type_ids[-1]:
                        current.type_ids.append(tid)
                gap = 0
            elif current is not None:
                gap += 1
                if gap > debounce:
                    tracks.append(current)
                    current = None
                    gap = 0
        if current is not None:
            tracks.append(current)

    if keep is not None:
        tracks = [t for t in tracks if keep(t.type_id)]
    tracks = [t for t in tracks if t.n_frames >= min_frames]
    tracks.sort(key=lambda t: (t.frame_start, t.slot))
    return tracks


def counter_series(
    n_frames: int,
    n_slots: int,
    visible: Callable[[int, int], bool],
    keep: Optional[Callable[[int, int], bool]] = None,
) -> List[tuple]:
    """Number of visible objects per frame, as change points.

    Args:
        keep: Optional ``keep(slot, frame)`` filter applied on top of ``visible``.

    Returns:
        A list of ``(frame_start, frame_stop, count)`` spans covering every frame, where
        the count is constant within each span. Spans are contiguous and non-empty.
    """
    spans: List[tuple] = []
    prev_count = None
    start = 0
    for frame in range(n_frames):
        count = 0
        for slot in range(n_slots):
            if visible(slot, frame) and (keep is None or keep(slot, frame)):
                count += 1
        if prev_count is None:
            prev_count = count
        elif count != prev_count:
            spans.append((start, frame - 1, prev_count))
            start = frame
            prev_count = count
    if prev_count is not None and n_frames:
        spans.append((start, n_frames - 1, prev_count))
    return spans
