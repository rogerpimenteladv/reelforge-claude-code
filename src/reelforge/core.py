"""Core edit-planning logic for ReelForge.

Everything in this module is deterministic and dependency-free so that an
agent (Claude Code Desktop or Codex Desktop, Windows or Mac) can inspect, diff and
re-run every decision before a single frame is rendered.
"""

from __future__ import annotations

import bisect
import errno
import os
import reprlib
import secrets
import stat
import json
import math
import re
import sys
import tempfile
import threading
import time
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

PRESETS: dict[str, tuple[int, int]] = {
    "reels": (1080, 1920),
    "tiktok": (1080, 1920),
    "shorts": (1080, 1920),
    "youtube": (1920, 1080),
    "square": (1080, 1080),
    "portrait": (1080, 1350),
}


MAX_TIMELINE_SECONDS = 7 * 24 * 3600  # teto: 7 dias de timeline
MAX_WORDS = 200_000  # teto de coleção: transcrição maior é erro/ataque
MAX_SEGMENTS = 100_000
_PROTOCOL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")
_C0_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f"
                    r"\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180e"
                    r"\u200b\u2028\u2029\u202a-\u202e"
                    r"\u2060-\u2064\u2066-\u206f"
                    r"\u2800\u3164\ufeff\uffa0"
                    r"\U000e0001\U000e0020-\U000e007f]")
_UMASK_LOCK = threading.Lock()
_WINDOWS_RESERVED = (
    {"con", "prn", "aux", "nul", "conin$", "conout$"}
    | {f"com{i}" for i in range(0, 10)}
    | {f"lpt{i}" for i in range(0, 10)}
    # Superscript-digit device aliases Windows also reserves.
    | {f"com{c}" for c in "¹²³"}
    | {f"lpt{c}" for c in "¹²³"}
)


_REPR = reprlib.Repr()
_REPR.maxlevel = 2
_REPR.maxdict = 4
_REPR.maxarray = 4
_REPR.maxlong = 24
_REPR.maxstring = 48
_REPR.maxother = 48
_REPR.maxtuple = 4
_REPR.maxlist = 4


def _short_repr(value: object) -> str:
    # reprlib caps BEFORE materializing: a forged shared DAG
    # (a=[a,a] x30) or a 10MB string must not blow up the error path.
    try:
        text = _REPR.repr(value)
    except Exception:
        text = f"<{type(value).__name__}>"
    return text if len(text) <= 80 else text[:77] + "..."


def finite_float(value: object, *, field: str = "value") -> float:
    """float(value) that is guaranteed finite, as a ValueError naming
    the field. A giant int (10**400 from forged JSON) makes float()
    and math.isfinite() raise OverflowError, which callers reading
    "invalid input" as ValueError would miss; bool is never a number
    here. Numeric strings keep float()'s usual acceptance."""
    if isinstance(value, bool):
        raise ValueError(
            f"{field} must be a finite number: {_short_repr(value)}")
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(
            f"{field} must be a finite number: {_short_repr(value)}"
        ) from error
    if not math.isfinite(number):
        raise ValueError(
            f"{field} must be a finite number: {_short_repr(value)}")
    return number


# Joiners/marks with legitimate typographic use: ZWNJ/ZWJ (Persian/
# Arabic orthography, Indic conjuncts, composed emoji), LRM/RLM and
# variation selectors (heart/keycap/rainbow-flag sequences). Removing
# them corrupted real captions; keeping them unconditionally would let
# an invisible-only title pass. Keep one only next to a visible base.
_JOINERS = frozenset(
    "\u200c\u200d\u200e\u200f" + "".join(
        chr(c) for c in range(0xFE00, 0xFE10)))


def strip_c0(text: str) -> str:
    """Drop C0/DEL control chars (keep tab/CR/LF for the caller to map).

    A raw control char inside ASS/SRT/motion text can corrupt the event
    line or smuggle terminal escapes into logs; captions never need it.
    Joiners/variation selectors survive only adjacent to a visible
    glyph, so composed emoji and RTL/Indic text stay intact while a
    joiner-only string still strips to empty.
    """
    cleaned = _C0_RE.sub("", str(text))
    if not any(char in _JOINERS for char in cleaned):
        return cleaned

    def _visible(char: str) -> bool:
        return unicodedata.category(char)[0] not in "MCZ"

    kept = []
    for index, char in enumerate(cleaned):
        if char in _JOINERS:
            neighbours = cleaned[max(0, index - 1):index] + \
                cleaned[index + 1:index + 2]
            if not any(_visible(n) for n in neighbours):
                continue
        kept.append(char)
    return "".join(kept)


def has_visible_text(text: object) -> bool:
    """True when text holds a glyph a viewer can actually see.

    Invisible format/bidi/tag chars are stripped by strip_c0, but a
    title made only of combining marks (U+0301) or other format
    chars still passed every "non-empty" check and rendered blank.
    A character counts as visible only outside the mark (M*),
    format/control/separator (C*/Z*) categories.
    """
    if not isinstance(text, str):
        return False
    return any(unicodedata.category(char)[0] not in "MCZ"
               for char in strip_c0(text))


def require_visible_text(text: object, label: str) -> str:
    if not isinstance(text, str) or not has_visible_text(text):
        raise ValueError(
            f"{label} must contain visible text (not only "
            "invisible/format/combining characters)")
    return text


def validate_local_path(path: str | Path, *, label: str = "path") -> str:
    """Reject network/FFmpeg-protocol inputs (http:, rtsp:, concat:, pipe:).

    ReelForge edits local files; a URL/protocol string reaching FFmpeg is
    an SSRF / local-file-disclosure vector via a crafted plan/EDL JSON.
    A single-letter Windows drive (``C:\\...``) is not a protocol.
    """
    if not isinstance(path, (str, Path)):
        raise ValueError(
            f"{label} must be a path string: {_short_repr(path)}")
    text = str(path)
    if not text.strip():
        raise ValueError(f"{label} must not be empty")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as error:
        # Lone surrogate (forged JSON/API): the Windows component
        # check encoded utf-16-le and leaked a raw
        # UnicodeEncodeError instead of a named ValueError.
        raise ValueError(
            f"{label} must be encodable text (no lone surrogates): "
            f"{_short_repr(text)}") from error
    # A component over THIS filesystem's limit can never exist
    # here; refuse up front (dry-run included) instead of rc=0
    # dry-run followed by a raw ENAMETOOLONG echoing the whole
    # 404-char name. Windows/NTFS counts UTF-16 units (é*200 is
    # legal there); POSIX filesystems count UTF-8 bytes (é*200 =
    # 400 bytes can never be created). The message carries only
    # the counts, never the component itself.
    _on_windows = sys.platform.startswith("win")
    for _component in re.split(r"[/\\]+", text):
        _utf8 = len(_component.encode("utf-8"))
        _utf16 = len(_component.encode("utf-16-le")) // 2
        if (_utf16 if _on_windows else _utf8) > 255:
            _unit = "UTF-16 units" if _on_windows else "UTF-8 bytes"
            _size = _utf16 if _on_windows else _utf8
            raise ValueError(
                f"{label} component is {_size} {_unit}, over the "
                "255 filesystem limit; shorten the file name")
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in text):
        # A newline/ESC in a path breaks the FFmpeg filtergraph parse
        # (subtitles=/tmp/a<LF>b.ass) and smuggles terminal escapes.
        raise ValueError(
            f"{label} must not contain control characters: {_short_repr(text)}")
    if re.search(r"%\d*d", text):
        # image2 sequence pattern (frame%03d.png): FFmpeg would read
        # sibling files the caller never named.
        raise ValueError(
            f"{label} must not contain an image-sequence pattern "
            f"(%03d-style): {_short_repr(text)}")
    match = _PROTOCOL_RE.match(text)
    if match and len(match.group(1)) > 1:
        raise ValueError(
            f"{label} must be a local file path, not a URL/protocol: {_short_repr(text)}")
    # UNC, POSIX network path and the mixed-slash variants Windows
    # also treats as UNC.
    if text.startswith(("//", "\\\\", "/\\", "\\/")):
        raise ValueError(
            f"{label} must be a local file path, not a network/UNC path: {_short_repr(text)}")
    # Windows semantics apply to inputs too, not only outputs: a
    # drive-relative "C:foo" resolves against that drive's current
    # directory (a different file than the caller named), a colon
    # inside any later component is an NTFS alternate data stream
    # ("video.mp4:hidden" reads a stream, not the video), reserved
    # device stems (CON/NUL/COM1...) name devices, and a trailing
    # dot/space is silently stripped by Windows so the path opens
    # a different file than written. Refuse all of them on every
    # platform so a plan built on Mac cannot change meaning on
    # Windows. "." / ".." navigation components stay legal here;
    # the output validator separately refuses them as the final
    # component.
    if re.match(r"^[A-Za-z]:(?![\\/])", text):
        raise ValueError(
            f"{label} {_short_repr(text)} is drive-relative (C:name), "
            "resolves against that drive's current directory; "
            "use C:\\name")
    for index, component in enumerate(re.split(r"[/\\]+", text)):
        if component in {"", ".", ".."}:
            continue
        if index == 0 and re.fullmatch(r"[A-Za-z]:", component):
            continue  # leading Windows drive letter
        if ":" in component:
            raise ValueError(
                f"{label} component {_short_repr(component)} contains "
                "a colon (NTFS alternate data stream / stray drive); "
                "rename it")
        _bad = sorted(set(component) & set('<>"|?*'))
        if _bad:
            # Same Windows-forbidden set the output validator
            # refuses: an input named on Mac/Linux with < > " | ? *
            # cannot exist on Windows, so a plan referencing it
            # breaks when the project moves. Refuse on input too.
            raise ValueError(
                f"{label} component {_short_repr(component)} contains "
                f"Windows-forbidden character(s) {''.join(_bad)!r} "
                '(< > " | ? *); rename it')
        if component.endswith((".", " ")):
            raise ValueError(
                f"{label} component {_short_repr(component)} has a "
                "trailing dot/space, which Windows silently strips; "
                "choose another name")
        stem = component.split(".")[0].strip().lower()
        if stem in _WINDOWS_RESERVED:
            raise ValueError(
                f"{label} name {_short_repr(component)} uses a Windows "
                f"reserved device name ({stem.upper()}); "
                "choose another file name")
    return text


# A local file can still be a playlist/container in disguise: an .m3u8
# (HLS) or ffconcat list named .mp4 makes FFmpeg fetch remote segments
# or read other local files, defeating validate_local_path. Every -i of
# a user file therefore carries a protocol+format whitelist (lavfi and
# the generated voice concat list are internal and exempt).
_LOCAL_FORMATS = ("mov,matroska,webm,avi,mpegts,mpegvideo,asf,mp3,wav,"
                  "flac,ogg,aac,image2,image2pipe,png_pipe,jpeg_pipe,"
                  "webp_pipe,gif,ass,srt")


def local_input_args() -> list[str]:
    """FFmpeg input options restricting a user file to local media."""
    return ["-protocol_whitelist", "file",
            "-format_whitelist", _LOCAL_FORMATS]


def _crosses_regular_file(text: str) -> bool:
    """An ancestor component exists as a regular file.

    POSIX reports ENOTDIR; Windows reports WinError 3 (ENOENT
    errno) for the same shape, so errno alone misnames it
    "not found" there."""
    for ancestor in Path(text).parents:
        try:
            if ancestor.is_file():
                return True
        except OSError:
            continue
    return False


def require_regular_file(path: str | Path, *, label: str = "path") -> Path:
    """Existing regular file only: FIFO/device/dir inputs block or lie."""
    text = validate_local_path(path, label=label)
    # Never stat() through a link first: a planted symlink/junction
    # to UNC/SMB would be touched (network contact) before refusal.
    if symlinked_components(text):
        raise ValueError(
            f"{label} is a symlink or crosses a linked folder; "
            f"pass the real file (not the link): {text}")
    try:
        info = Path(text).stat()
    except OSError as error:
        # ENOTDIR (a file where a folder should be) reported as
        # "not found" sent users hunting for a missing file that
        # exists; name the actual problem per errno.
        if error.errno == errno.ENOTDIR or _crosses_regular_file(text):
            raise ValueError(
                f"{label} path crosses a file, not a folder: "
                f"{_short_repr(text)}; a component before the final "
                "name is a regular file") from error
        if error.errno == errno.ELOOP:
            raise ValueError(
                f"{label} is a symlink loop: {_short_repr(text)}"
            ) from error
        if error.errno in (errno.EACCES, errno.EPERM):
            raise ValueError(
                f"{label} is not readable (permission denied): "
                f"{_short_repr(text)}") from error
        if error.errno == errno.ENOENT:
            raise ValueError(
                f"{label} not found: {_short_repr(text)}") from error
        raise ValueError(
            f"{label} cannot be accessed "
            f"({error.strerror or error}): {_short_repr(text)}"
        ) from error
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(
            f"{label} must be a regular file: {_short_repr(text)}")
    return Path(text)


def read_bounded_text(path: str | Path, *, label: str = "file",
                      cap: int = 64 * 1024 * 1024,
                      encoding: str = "utf-8-sig") -> str:
    """Read a regular file with a hard byte cap.

    Single os.open(O_NONBLOCK|O_NOFOLLOW) + fstat on the fd, the same
    pattern as tracking/voice/broll: require_regular_file()+open()
    raced a swap to FIFO/symlink between stat and open (FIFO then
    blocks forever), and a growing file must not slip past the cap.
    O_NONBLOCK/O_NOFOLLOW do not exist on Windows (getattr 0); the
    fstat regular-file check still applies there."""
    # Validate the bounds before touching the file: cap=-1 made
    # read(cap+1) return b"" (a silently empty transcript), a float
    # cap leaked a bare TypeError from read(), cap=True read 2
    # bytes, and an astronomical cap defeats the bound entirely.
    if isinstance(cap, bool) or not isinstance(cap, int) \
            or not 1 <= cap <= 256 * 1024 * 1024:
        raise ValueError(
            f"{label} cap must be an integer within "
            f"1..{256 * 1024 * 1024} bytes (256 MiB): "
            f"{_short_repr(cap)}")
    # Encoding allowlist: an arbitrary codec (utf-7, latin-1,
    # zip/base64 transforms) silently reinterprets the bytes, and
    # an unknown name leaked a bare LookupError. Only UTF-8 forms
    # are meaningful here; a UTF-16 BOM is still auto-detected
    # below (PowerShell 5.1 output).
    if not isinstance(encoding, str) or encoding.strip().lower() \
            .replace("_", "-") not in {"utf-8", "utf-8-sig"}:
        raise ValueError(
            f"{label} encoding must be 'utf-8' or 'utf-8-sig': "
            f"{_short_repr(encoding)}")
    encoding = encoding.strip().lower().replace("_", "-")
    text = validate_local_path(path, label=label)
    # Relative paths: symlinked_components walks only the written
    # components, so a cwd that is itself a junction/symlink to a
    # UNC share was read through. refuse_network_link walks the
    # absolute form (cwd included) and refuses only network
    # targets; a cwd link to a local folder stays legal.
    refuse_network_link(text, label=label)
    # Windows has no O_NOFOLLOW: without this pre-check a final
    # symlink/junction was refused on POSIX but read through on
    # Windows (voice/tracking/broll already pre-check this way).
    # Ancestors too: a junctioned/symlinked parent folder (e.g.
    # pointing at a UNC share) was read through on Windows, where
    # O_NOFOLLOW does not exist; symlinked_components keeps the
    # macOS system-link exemption (/tmp, /var, /etc).
    if symlinked_components(text):
        raise ValueError(
            "symlink not accepted; pass the real file "
            f"(not the link): {path}")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) \
        | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(text, flags)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise ValueError(
                "symlink not accepted; pass the real file "
                f"(not the link): {path}") from error
        if error.errno == errno.ENOTDIR or _crosses_regular_file(text):
            raise ValueError(
                f"{label} path crosses a file, not a folder: "
                f"{text}; a component before the final name is a "
                "regular file") from error
        if error.errno == errno.ENOENT:
            raise ValueError(f"{label} not found: {text}") from error
        if False:  # ENOTDIR handled above
            raise ValueError(
                f"{label} path crosses a file, not a folder: "
                f"{text}; a component before the final name is a "
                "regular file") from error
        if error.errno in (errno.EACCES, errno.EPERM) \
                and not Path(text).is_dir():
            raise ValueError(
                f"{label} is not readable (permission denied): "
                f"{text}") from error
        if Path(text).is_dir():
            # Windows os.open on a directory raises PermissionError
            # instead of yielding an fd for the fstat check below.
            raise ValueError(
                f"{label} must be a regular file: {text}") from error
        raise
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{label} must be a regular file: {text}")
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            data = handle.read(cap + 1)
    finally:
        if fd >= 0:
            os.close(fd)
    if len(data) > cap:
        # Exact bytes: cap//MiB reported ">0 MiB" for a 1024 cap.
        raise ValueError(f"{label} too large (>{cap} bytes): {path}")
    # PowerShell 5.1 `>`/Set-Content defaults to UTF-16 with BOM:
    # accept it instead of a bare "not valid UTF-8" dead end.
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError as error:
            raise ValueError(
                f"{label} is not valid UTF-16: {path} ({error})") from error
    try:
        return data.decode(encoding)
    except UnicodeDecodeError as error:
        raise ValueError(
            f"{label} is not valid {encoding}: {path} ({error})") from error


def validate_windows_output_path(path: str | Path,
                                 *, label: str = "output") -> str:
    """Reject names Windows cannot create / silently rewrites.

    Reserved device stems (CON.mp4, nul.mov, COM1.mp4) and components
    with a trailing dot/space (``folder./out.mp4``) fail or change
    meaning on Windows; refuse them on every platform so a plan built
    on Mac does not explode when the project opens on Windows.
    """
    text = validate_local_path(path, label=label)
    if re.match(r"^[A-Za-z]:(?![\\/])", text):
        raise ValueError(
            f"{label} {_short_repr(text)} is drive-relative (C:name), "
            "resolves against that drive's current directory; use C:\\name")
    # An output must name a final component: a trailing separator
    # ("novodir/"), or a final "", "." or "..", names a directory
    # (atomic_write_text then created that directory and died
    # replacing it, or wrote somewhere the caller never named).
    # Split WITHOUT "+" so a trailing separator yields the empty
    # final component instead of being folded away.
    final = re.split(r"[/\\]", text)[-1]
    if text.endswith(("/", "\\")) or final in {"", ".", ".."}:
        raise ValueError(
            f"{label} {_short_repr(text)} must name a file/output "
            "component, not end in a separator or '.'/'..'; "
            "pass the full output path")
    for index, component in enumerate(re.split(r"[/\\]+", text)):
        if component in {"", ".", ".."}:
            continue
        if index == 0 and re.fullmatch(r"[A-Za-z]:", component):
            continue  # leading Windows drive letter only
        if re.fullmatch(r"[A-Za-z]:", component):
            # A drive letter anywhere but the first component
            # ("dir/C:/out.mp4") is not a drive at all on Windows;
            # it is a colon component (ADS) and must not be
            # skipped as if it were one.
            raise ValueError(
                f"{label} component {_short_repr(component)} is a "
                "drive letter outside the first component; "
                "pass a plain local output path")
        bad = sorted(set(component) & set('<>:"|?*'))
        if bad or _C0_RE.search(component) or "\\x00" in component:
            raise ValueError(
                f"{label} component {_short_repr(component)} contains "
                "Windows forbids (<>: \" | ? * or control chars; a colon "
                "also means an NTFS alternate data stream); rename it")
        # NTFS caps a component at 255 UTF-16 code units, not UTF-8
        # bytes: "é"*200 (400 UTF-8 bytes, 200 units) is legal on
        # Windows, and an astral emoji counts 2 units, not 4 bytes.
        if len(component.encode("utf-16-le")) // 2 > 255:
            raise ValueError(
                f"{label} component {_short_repr(component)} exceeds "
                "UTF-16 code-unit Windows filename limit; shorten it")
        if component != component.strip() or component.endswith("."):
            raise ValueError(
                f"{label} component {_short_repr(component)} has a "
                "trailing space/dot, which Windows silently strips; "
                "choose another name")
        stem = component.split(".")[0].strip().lower()
        if stem in _WINDOWS_RESERVED:
            raise ValueError(
                f"{label} name {_short_repr(component)} uses a Windows "
                f"reserved device name ({stem.upper()}); choose "
                "another file name")
    return text


def is_link_or_junction(path: str | Path) -> bool:
    """Symlink OR Windows junction/reparse point.

    Path.is_junction() only exists on Python 3.12+ while the
    supported floor is 3.11, and is_symlink() is False for a
    junction: on 3.11/Windows a junctioned folder walked straight
    through every symlink guard. Fall back to the reparse-point
    file attribute (FILE_ATTRIBUTE_REPARSE_POINT, 0x400) from
    lstat, the same check broll uses.
    """
    candidate = Path(str(path))
    try:
        if candidate.is_symlink():
            return True
    except OSError:
        pass
    is_junction = getattr(candidate, "is_junction", None)
    if callable(is_junction):
        try:
            if is_junction():
                return True
        except OSError:
            pass
    try:
        info = os.lstat(candidate)
    except OSError:
        return False
    return bool(getattr(info, "st_file_attributes", 0) & 0x400)


def refuse_network_link(path: object, *, label: str = "path") -> None:
    """Refuse a UNC string or a symlink/junction chain to UNC.

    Must run BEFORE resolve()/exists()/samefile(): on Windows those
    stat through the link and touch SMB (NTLM leak) before any
    later validation can refuse. Link targets are validated as
    written (POSIX resolve() collapses //server/share, losing the
    UNC form). Local links to local files stay legal here; callers
    that must not follow links at all use symlinked_components().
    """
    text = str(path)
    if text.startswith(("//", "\\\\", "/\\", "\\/")):
        raise ValueError(
            f"{label} must be a local file path, not a network/UNC "
            f"path: {_short_repr(text)}")
    absolute = Path(text).absolute()
    cumulative = Path(absolute.anchor) if absolute.anchor else Path()
    parts = absolute.parts[1:] if absolute.anchor else absolute.parts
    for part in parts:
        cumulative = cumulative / part
        # Follow the WHOLE link chain as written (readlink only,
        # never stat the destination): a -> b -> //server/share
        # must refuse at b's target, not slip through because a's
        # immediate target is an innocent local name. Relative
        # targets resolve against the link's directory.
        current = cumulative
        for _hop in range(40):
            if not is_link_or_junction(current):
                break
            try:
                target = os.readlink(current)
            except OSError:
                break
            if isinstance(target, bytes):
                target = os.fsdecode(target)
            lowered = target.lower()
            for prefix in ("\\\\?\\unc\\", "\\??\\unc\\",
                           "\\\\.\\unc\\"):
                if lowered.startswith(prefix):
                    raise ValueError(
                        f"{label} is a symlink/junction to a "
                        f"network/UNC path, not followed: "
                        f"{_short_repr(text)}")
            for prefix in ("\\\\?\\", "\\??\\", "\\\\.\\"):
                if target.startswith(prefix):
                    target = target[len(prefix):]
                    break
            if target.startswith(("//", "\\\\", "/\\", "\\/")):
                raise ValueError(
                    f"{label} is a symlink/junction to a network/UNC "
                    f"path, not followed: {_short_repr(text)}")
            target_path = Path(target)
            if not target_path.is_absolute():
                target_path = current.parent / target_path
            current = Path(os.path.normpath(target_path))


def symlinked_components(path: object) -> list[str]:
    """Symlink/junction components of ``path`` and its ancestors.

    Relative paths are walked component by component from the cwd.
    Absolute paths are walked too, except the anchor and the macOS
    system links (``/tmp`` -> ``/private/tmp`` etc.), which every
    legitimate temp output would otherwise trip over. Shared by
    cli/ffmpeg_tools/other modules: an output written through a
    linked component lands outside the folder the user named.
    """
    raw = Path(str(path))
    candidates: list[Path] = []
    if raw.is_absolute():
        current = Path(raw.anchor)
        for part in raw.parts[1:]:
            current = current / part
            if str(current) in {"/tmp", "/var", "/etc"}:
                continue
            candidates.append(current)
    else:
        current = Path()
        for part in raw.parts:
            if part in {"", "."}:
                continue
            current = current / part
            candidates.append(current)
    linked: list[str] = []
    for candidate in candidates:
        if is_link_or_junction(candidate) \
                and str(candidate) not in linked:
            linked.append(str(candidate))
    return linked


# Backwards-compatible private aliases (cli and older callers).
_is_link = is_link_or_junction
_symlinked_components = symlinked_components


def validate_windows_directory_path(path: str | Path,
                                    *, label: str = "directory") -> str:
    """Validate a DIRECTORY path (init/batch/preview folders).

    The output-file validator refuses a trailing separator and a
    final "."/".." because a file output must name a component;
    applied to directories it refused perfectly good spellings
    (``init ./``, ``init proj//``, ``batch in out/``). A directory
    may end in separators and may be "."/".." itself; every named
    component still gets the full Windows rules (reserved stems,
    forbidden chars, trailing dot/space, ADS colon) via
    validate_local_path, and a drive letter outside the first
    component is still refused.
    """
    text = validate_local_path(path, label=label)
    stripped = text.rstrip("/\\")
    if not stripped:
        # "/" or "\\": the filesystem root is a real directory.
        return text
    if re.fullmatch(r"[A-Za-z]:", stripped):
        return text  # drive root "C:/" / "C:\\"
    for index, component in enumerate(re.split(r"[/\\]+", stripped)):
        if component in {"", ".", ".."}:
            continue
        if index == 0 and re.fullmatch(r"[A-Za-z]:", component):
            continue
        if re.fullmatch(r"[A-Za-z]:", component):
            raise ValueError(
                f"{label} component {_short_repr(component)} is a "
                "drive letter outside the first component; pass a "
                "plain local directory path")
    return text


# Inline -filter_complex graphs blow the Windows CreateProcess limit
# (32,767 chars) on long EDLs; beyond this size the graph goes to a
# script file. The builder only names the file (dry-run shows the
# path, creates nothing); run_render materializes it before FFmpeg.
FILTER_SCRIPT_THRESHOLD = 3_000  # v6.4.32: inline graph + per-input args must fit the Windows 32767 cmdline
# Pending (built, not yet cleaned up) filter scripts. The old code
# silently clear()ed the registry at 64 entries, so the 65th large
# graph destroyed the first 64 pending ones and their renders failed
# later with a misleading "not found". Nothing is ever discarded
# silently now: entries live until cleanup_filter_scripts, with a
# high explicit cap against unbounded retention in a long process.
MAX_PENDING_FILTER_SCRIPTS = 4096
_FILTER_SCRIPTS: dict[str, str] = {}
_MATERIALIZED_SCRIPTS: set[str] = set()
_MATERIALIZED_BY_PLACEHOLDER: dict[str, str] = {}
# Bounded cache of cleaned-up scripts (placeholder -> (real, graph))
# so retrying/re-materializing the same command after cleanup
# recreates its script instead of breaking; pending entries above
# are never evicted, only this already-used cache is LRU-capped.
_CLEANED_FILTER_SCRIPTS: dict[str, tuple[str, str]] = {}
_MAX_CLEANED_FILTER_SCRIPTS = 64


def cleanup_filter_scripts(command: list[str]) -> None:
    """Delete filter-script files materialize_filter_scripts created
    and release their registry entries."""
    for arg in command:
        real = str(arg)
        if real in _MATERIALIZED_SCRIPTS:
            _MATERIALIZED_SCRIPTS.discard(real)
            for placeholder, mapped in list(
                    _MATERIALIZED_BY_PLACEHOLDER.items()):
                if mapped == real:
                    del _MATERIALIZED_BY_PLACEHOLDER[placeholder]
                    graph = _FILTER_SCRIPTS.pop(placeholder, None)
                    if graph is not None:
                        _CLEANED_FILTER_SCRIPTS[placeholder] = (real, graph)
                        while len(_CLEANED_FILTER_SCRIPTS) > \
                                _MAX_CLEANED_FILTER_SCRIPTS:
                            _CLEANED_FILTER_SCRIPTS.pop(
                                next(iter(_CLEANED_FILTER_SCRIPTS)))
            try:
                os.unlink(real)
            except OSError:
                pass


# FFmpeg 9.1 removed -filter_complex_script; the generic
# -/filter_complex <file> form (read the option value from a file)
# is supported by old and new builds alike, so long graphs always
# use it. The matchers below still recognise the legacy token so
# commands built by older ReelForge versions materialize/clean up.
FILTER_SCRIPT_OPTIONS = ("-/filter_complex", "-filter_complex_script")


def filter_complex_args(graph: str) -> list[str]:
    """``-filter_complex <graph>`` or ``-/filter_complex <file>``."""
    if not isinstance(graph, str) or not graph:
        raise ValueError(f"filter graph must be a non-empty string: {graph!r}")
    if len(graph) <= FILTER_SCRIPT_THRESHOLD:
        return ["-filter_complex", graph]
    # Random placeholder name: a predictable digest name in the shared
    # tempdir let a pre-planted symlink redirect the write. The real
    # file is created O_EXCL by materialize_filter_scripts.
    if len(_FILTER_SCRIPTS) >= MAX_PENDING_FILTER_SCRIPTS:
        raise ValueError(
            f"too many pending filter scripts "
            f"(cap {MAX_PENDING_FILTER_SCRIPTS}); materialize and "
            "clean up earlier commands before building more")
    script = str(Path(tempfile.gettempdir())
                 / f"reelforge-filter-{secrets.token_hex(16)}.txt")
    _FILTER_SCRIPTS[script] = graph
    return ["-/filter_complex", script]


def discard_filter_scripts(command: list[str]) -> None:
    """Unregister pending filter scripts a refused command referenced.

    A builder that registers a graph and then rejects its own command
    (Windows command-line length, bad output path) must not leak the
    registry entry: leaked entries accumulate toward
    MAX_PENDING_FILTER_SCRIPTS and retain whole graphs forever.
    Only pending entries are dropped; materialized files belong to
    cleanup_filter_scripts."""
    for index, arg in enumerate(command[:-1]):
        if arg in FILTER_SCRIPT_OPTIONS:
            _FILTER_SCRIPTS.pop(str(command[index + 1]), None)


WINDOWS_CMDLINE_LIMIT = 30_000  # headroom under CreateProcess 32767


def check_command_length(command: list[str], *,
                         label: str = "command") -> list[str]:
    """Refuse a command that cannot start on Windows (~32767 chars).

    Every FFmpeg builder runs this on its final argv: long paths,
    many inputs/cues/slots or an inline graph otherwise build fine
    on Mac/Linux and die at CreateProcess on Windows. A refused
    command unregisters any pending filter script it referenced
    (discard_filter_scripts) so refusals never leak registry
    entries/graphs toward MAX_PENDING_FILTER_SCRIPTS.
    """
    try:
        # Windows counts UTF-16 code units: emoji/surrogate pairs
        # count 2, not 1 code point.
        total = sum(len(str(arg).encode("utf-16-le")) // 2 + 3
                    for arg in command)
    except UnicodeEncodeError as error:
        discard_filter_scripts(command)
        raise ValueError(
            f"{label} contains unencodable text: {error}") from error
    if total > WINDOWS_CMDLINE_LIMIT:
        discard_filter_scripts(command)
        raise ValueError(
            f"{label} exceeds the Windows command-line limit "
            f"(~32767 chars, built {total}); shorten paths or "
            "split the work into fewer inputs/segments")
    return command


def materialize_filter_scripts(command: list[str]) -> list[str]:
    """Write any registered filter-script files a command references.

    Idempotent: materializing the same command twice (or the already
    materialized command again) reuses/recreates the script instead
    of failing because the first call consumed the registry entry.
    Entries are released by cleanup_filter_scripts, not here.

    Two-phase: every referenced script is resolved/validated
    BEFORE any file is written, and a failure part-way rolls back
    the files and registry entries this call created. The old
    single pass wrote script #1 and only then discovered script
    #2 was unknown, leaking an orphan temp file and a registry
    entry no cleanup would ever reach (the command never ran).
    """
    cmd = [str(arg) for arg in command]

    # Phase 1 -- resolve only; no writes, no registry mutation.
    # Each plan: (arg index, placeholder, graph bytes or None,
    # reuse path or None, cleaned-cache key or None). A reuse path
    # means an already-materialized (or plain existing) file is
    # handed back unchanged; graph bytes mean "write a new file".
    plans: list[tuple[int, str, bytes | None, str | None,
                      str | None]] = []
    planned: dict[str, int] = {}  # placeholder -> first plan index
    for index, arg in enumerate(cmd[:-1]):
        if arg not in FILTER_SCRIPT_OPTIONS:
            continue
        script = cmd[index + 1]
        placeholder = script
        graph = _FILTER_SCRIPTS.get(script)
        cleaned_key = None
        if graph is None:
            # Same command materialized again after cleanup (retry):
            # the cached graph is promoted back to pending in
            # phase 2, not here, so a later bad reference cannot
            # strand it half-promoted.
            cleaned = _CLEANED_FILTER_SCRIPTS.get(script)
            if cleaned is not None:
                cleaned_key = script
                graph = cleaned[1]
            else:
                for candidate, (real, cached) in \
                        _CLEANED_FILTER_SCRIPTS.items():
                    if real == script:
                        placeholder = candidate
                        cleaned_key = candidate
                        graph = cached
                        break
        if graph is None and script in _MATERIALIZED_SCRIPTS:
            # Already-materialized command passed again; if its
            # file was deleted externally, recreate it from the
            # retained graph instead of handing FFmpeg a missing
            # path.
            if Path(script).is_file():
                plans.append((index, script, None, script, None))
                continue
            for candidate, mapped in \
                    _MATERIALIZED_BY_PLACEHOLDER.items():
                if mapped == script:
                    placeholder = candidate
                    graph = _FILTER_SCRIPTS.get(candidate)
                    break
        if graph is not None:
            if placeholder in planned:
                # Same placeholder twice in one command: the
                # second reference reuses whatever the first
                # materializes to, never a second file.
                plans.append((index, placeholder, None,
                              f"\0plan:{planned[placeholder]}", None))
                continue
            existing = _MATERIALIZED_BY_PLACEHOLDER.get(placeholder)
            if existing and Path(existing).is_file():
                planned[placeholder] = index
                plans.append((index, placeholder, None, existing,
                              cleaned_key))
                continue
            if not isinstance(graph, str):
                raise ValueError(
                    f"filter script graph is not text: {script}; "
                    "rebuild the command in this process")
            try:
                graph_bytes = graph.encode("utf-8")
            except UnicodeEncodeError as error:
                raise ValueError(
                    f"filter script graph is not encodable text: "
                    f"{script}") from error
            planned[placeholder] = index
            plans.append((index, placeholder, graph_bytes, None,
                          cleaned_key))
        elif Path(script).is_file():
            plans.append((index, script, None, script, None))
        else:
            raise ValueError(
                f"filter script not found: {script}; rebuild the command "
                "in this process (a copied dry-run line cannot carry a "
                "graph too large for the Windows command line)")

    # Phase 2 -- write, with rollback of everything this call did.
    snapshot = (dict(_FILTER_SCRIPTS), set(_MATERIALIZED_SCRIPTS),
                dict(_MATERIALIZED_BY_PLACEHOLDER),
                dict(_CLEANED_FILTER_SCRIPTS))
    created: list[str] = []
    try:
        for index, placeholder, graph_bytes, reuse, cleaned_key \
                in plans:
            if cleaned_key is not None:
                cleaned = _CLEANED_FILTER_SCRIPTS.pop(cleaned_key,
                                                      None)
                if cleaned is not None:
                    _FILTER_SCRIPTS[placeholder] = cleaned[1]
            if reuse is not None:
                if reuse.startswith("\0plan:"):
                    cmd[index + 1] = cmd[int(reuse[6:]) + 1]
                else:
                    cmd[index + 1] = reuse
                continue
            existing = _MATERIALIZED_BY_PLACEHOLDER.get(placeholder)
            fd, real = tempfile.mkstemp(prefix="reelforge-filter-",
                                         suffix=".txt")
            created.append(real)
            with os.fdopen(fd, "wb") as handle:
                handle.write(graph_bytes or b"")
            if existing:
                _MATERIALIZED_SCRIPTS.discard(existing)
            _MATERIALIZED_SCRIPTS.add(real)
            _MATERIALIZED_BY_PLACEHOLDER[placeholder] = real
            cmd[index + 1] = real
    except BaseException:
        # Roll back: delete files this call created and restore
        # every registry to its pre-call state, so a failed
        # materialize leaves no orphan file or half-registered
        # entry behind.
        for real in created:
            try:
                os.unlink(real)
            except OSError:
                pass
        _FILTER_SCRIPTS.clear()
        _FILTER_SCRIPTS.update(snapshot[0])
        _MATERIALIZED_SCRIPTS.clear()
        _MATERIALIZED_SCRIPTS.update(snapshot[1])
        _MATERIALIZED_BY_PLACEHOLDER.clear()
        _MATERIALIZED_BY_PLACEHOLDER.update(snapshot[2])
        _CLEANED_FILTER_SCRIPTS.clear()
        _CLEANED_FILTER_SCRIPTS.update(snapshot[3])
        raise
    return cmd


def validate_output_extension(path: str | Path, allowed: set[str],
                              *, label: str = "output") -> str:
    text = validate_windows_output_path(path, label=label)
    suffix = Path(text).suffix.lower()
    if suffix not in allowed:
        raise ValueError(
            f"{label} must end in {'/'.join(sorted(allowed))}: {text!r} "
            "(the container is chosen by extension; a mismatched one "
            "writes the wrong format or fails inside FFmpeg)")
    return text


def require_distinct_output(inputs, output, *,
                            output_label: str = "output") -> None:
    """Refuse an output path that IS one of the inputs.

    Every public FFmpeg builder renders with ``-y``: output == input
    (or output == captions/music/asset/overlay) truncates the input
    before FFmpeg reads it. The CLI already guards its own paths;
    the builders must too, since they are public API. ``inputs`` is
    an iterable of ``(label, path)`` pairs (a bare path is labelled
    "input"); None/empty entries are skipped because the builders
    validate those separately with their own named errors.

    Comparison mirrors cli._check_distinct: resolved absolute path,
    separators folded, NFC + casefold on every platform (Windows
    and default macOS filesystems are case-insensitive and macOS is
    normalization-insensitive, so "Video.mp4" == "video.mp4" there),
    plus samefile when both exist (hardlink/symlink aliases that
    resolve() alone can miss on case-sensitive filesystems).
    """
    # A bare string/Path is ONE input path: iterating it compared
    # the output against each character ("i", "n", ".", ...) and
    # waved through output == input. None / a non-iterable is a
    # caller bug and must say so, not leak "NoneType is not
    # iterable" from the loop below.
    if inputs is None or isinstance(inputs, (bytes, dict)) \
            or (not hasattr(inputs, "__iter__")
                and not isinstance(inputs, (str, Path))):
        raise ValueError(
            "inputs must be a path or an iterable of paths / "
            f"(label, path) pairs, got {type(inputs).__name__}: "
            f"{_short_repr(inputs)}")
    if isinstance(inputs, (str, Path)):
        inputs = [inputs]
    if output is None or not str(output).strip():
        return
    out_path = Path(str(output))
    # Before ANY resolve()/exists(): a symlink/junction to UNC
    # would touch SMB on Windows during the comparison itself.
    refuse_network_link(out_path, label=output_label)

    def _fold(path: Path) -> str:
        folded = os.path.normcase(
            str(path.resolve()).replace("\\", "/"))
        return unicodedata.normalize("NFC", folded).casefold()

    folded_out = _fold(out_path)
    for entry in inputs:
        if isinstance(entry, (tuple, list)) and len(entry) == 2:
            label, source = entry
        else:
            label, source = "input", entry
        if source is None or not str(source).strip():
            continue
        src_path = Path(str(source))
        refuse_network_link(src_path, label=label)
        same = _fold(src_path) == folded_out
        if not same:
            try:
                # exists() itself raises ENAMETOOLONG on overlong
                # paths (the command-length guard's territory):
                # an unstat-able path cannot be a hardlink alias
                # of an existing output either.
                same = src_path.exists() and out_path.exists() \
                    and os.path.samefile(src_path, out_path)
            except OSError:
                same = False
        if same:
            raise ValueError(
                f"{output_label} must differ from {label}: {output} "
                "(rendering with -y would overwrite the input "
                "before it is read); choose another output path")


def _check_canvas(width: int, height: int) -> None:
    for name, value in (("width", width), ("height", height)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 16 <= value <= 8192:
            raise ValueError(f"{name} must be an integer 16-8192: {value!r}")


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float
    # Set by remap_words when this word starts a kept segment that
    # follows a removed pause >0.7s: caption grouping must break
    # here even though the edited timeline closed the gap.
    break_before: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise ValueError(f"word text must be a string: {self!r}")
        if len(self.text) > 1000:
            raise ValueError(
                f"word text too long ({len(self.text)} chars, cap "
                "1000); a single word that size cannot render")
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               for v in (self.start, self.end)):
            raise ValueError(f"word timings must be numbers (not bool): {self!r}")
        finite_float(self.start, field="word start")
        finite_float(self.end, field="word end")
        if self.end < self.start:
            raise ValueError(f"word ends before it starts: {self!r}")
        if self.start < 0:
            raise ValueError(f"word starts before zero: {self!r}")
        if self.end > MAX_TIMELINE_SECONDS:
            raise ValueError(f"word timing beyond 7-day cap: {self!r}")
        if not isinstance(self.break_before, bool):
            raise ValueError(f"word break_before must be bool: {self!r}")


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    zoom: float = 1.0

    def __post_init__(self) -> None:
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               for v in (self.start, self.end, self.zoom)):
            raise ValueError(f"segment values must be numbers (not bool): {self!r}")
        finite_float(self.start, field="segment start")
        finite_float(self.end, field="segment end")
        finite_float(self.zoom, field="segment zoom")
        if self.start < 0 or self.end <= self.start:
            raise ValueError(f"segment must satisfy 0 <= start < end: {self!r}")
        if self.end > MAX_TIMELINE_SECONDS:
            raise ValueError(f"segment beyond 7-day cap: {self!r}")
        if not 1.0 <= self.zoom <= 4.0:
            raise ValueError(f"segment zoom must be within 1-4: {self!r}")

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


def _collect_words(words: object, *, field: str = "words") -> list[Word]:
    """Materialize a words argument with a type guard naming the field.

    Public APIs promising ``list[Word]`` used to leak AttributeError /
    TypeError from deep inside (``seo_pack(["oi"])`` -> ``'str' object
    has no attribute 'text'``; a generator died on ``len()``). Accept
    any iterable of Word (generators included), refuse None/str/dict/
    non-iterables and non-Word items up front, cap while collecting
    so a hostile iterable cannot stream forever.
    """
    if words is None or isinstance(words, (str, bytes, dict)) \
            or not hasattr(words, "__iter__"):
        raise TypeError(
            f"{field} must be a list/iterable of Word objects, "
            f"got {type(words).__name__}: {_short_repr(words)}")
    collected: list[Word] = []
    for index, item in enumerate(words):  # type: ignore[union-attr]
        if not isinstance(item, Word):
            raise TypeError(
                f"{field}[{index}] must be a Word object, "
                f"got {type(item).__name__}: {_short_repr(item)}")
        # Revalidate the fields, not just the type: Word is frozen,
        # but object.__setattr__ (or Word.__new__ without __init__)
        # forges instances that skip __post_init__ — nan/inf timings
        # or text=123 used to leak deep into caption/motion builders.
        text = getattr(item, "text", None)
        if not isinstance(text, str):
            raise ValueError(
                f"{field}[{index}] text must be a string, "
                f"got {type(text).__name__}: {_short_repr(text)}")
        if len(text) > 1000:
            raise ValueError(
                f"{field}[{index}] text too long ({len(text)} chars, "
                "cap 1000); a single word that size cannot render")
        _require_encodable(text, f"{field}[{index}] text")
        start = getattr(item, "start", None)
        end = getattr(item, "end", None)
        for name, value in (("start", start), ("end", end)):
            if isinstance(value, bool) \
                    or not isinstance(value, (int, float)):
                raise ValueError(
                    f"{field}[{index}] {name} must be a number "
                    f"(not bool): {_short_repr(value)}")
        start_f = finite_float(start, field=f"{field}[{index}] start")
        end_f = finite_float(end, field=f"{field}[{index}] end")
        if not 0 <= start_f <= end_f <= MAX_TIMELINE_SECONDS:
            raise ValueError(
                f"{field}[{index}] must satisfy 0 <= start <= end "
                f"<= 7d, got start={_short_repr(start)} "
                f"end={_short_repr(end)}")
        collected.append(item)
        if len(collected) > MAX_WORDS:
            raise ValueError(
                f"too many words: >{MAX_WORDS} (cap {MAX_WORDS})")
    return collected


def load_words(path: str | Path) -> list[Word]:
    """Load word timings from common transcript shapes.

    Supported inputs:
    * ``{"words": [{"word"|"text": ..., "start": ..., "end": ...}]}``
    * faster-whisper style ``{"segments": [{"words": [...]}]}``
    * a bare list of word objects
    * segment-level transcripts (``start``/``end``/``text``) as a fallback,
      split evenly across the segment so captioning still works.
    """
    text = read_bounded_text(path, label="transcript")
    try:
        # parse_constant: NaN/Infinity are not JSON; accepting them
        # only deferred the failure to dump_json (allow_nan=False)
        # with no file named. The MCP loader already rejects them.
        def _reject_constant(constant):
            raise ValueError(
                f"invalid JSON constant {constant} in transcript "
                f"{path}; fix the file and retry")
        data = json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"invalid JSON in transcript {path}: {error.msg} "
            f"(line {error.lineno}, column {error.colno}); fix the file "
            "and retry") from error
    except RecursionError as error:
        raise ValueError(f"transcript JSON is nested too deeply: {path}") from error
    except ValueError as error:
        # e.g. an integer past Python's int<->str digit cap: name
        # the file instead of leaking the bare limit message.
        if "transcript" in str(error):
            raise
        raise ValueError(
            f"invalid JSON in transcript {path}: {error}; "
            "fix the file and retry") from error
    return words_from_data(data)


def words_from_data(data: Any) -> list[Word]:
    raw: list[dict[str, Any]] = []

    def extend_capped(items: list) -> None:
        # Cumulative cap DURING expansion: checking only after every
        # segment was expanded lets a forged transcript allocate far
        # beyond MAX_WORDS before the error fires.
        if len(raw) + len(items) > MAX_WORDS:
            raise ValueError(
                f"transcript has too many words: >{MAX_WORDS} "
                f"(cap {MAX_WORDS})")
        raw.extend(items)

    if isinstance(data, list):
        extend_capped(data)
    elif isinstance(data, dict):
        if "words" in data and data["words"] is not None \
                and not isinstance(data["words"], list):
            raise ValueError(
                f"transcript words must be a list: {_short_repr(data['words'])}")
        if isinstance(data.get("words"), list) and data["words"]:
            extend_capped(data["words"])
        elif isinstance(data.get("segments"), list):
            if len(data["segments"]) > MAX_SEGMENTS:
                raise ValueError(
                    f"transcript has too many segments: "
                    f"{len(data['segments'])} (cap {MAX_SEGMENTS})")
            for seg_index, segment in enumerate(data["segments"]):
                if not isinstance(segment, dict):
                    # Consistent with words: a forged segment is an
                    # error naming it, never silently dropped speech.
                    raise ValueError(
                        f"transcript segment #{seg_index} is not an "
                        f"object: {_short_repr(segment)}")
                if "start" in segment or "end" in segment:
                    if isinstance(segment.get("start"), bool) \
                            or isinstance(segment.get("end"), bool) \
                            or "start" not in segment \
                            or "end" not in segment:
                        raise ValueError(
                            f"transcript segment #{seg_index} lacks "
                            f"numeric start/end: {_short_repr(segment)}")
                    seg_start = finite_float(
                        segment["start"],
                        field=f"transcript segment #{seg_index} start")
                    seg_end = finite_float(
                        segment["end"],
                        field=f"transcript segment #{seg_index} end")
                    if seg_end <= seg_start:
                        raise ValueError(
                            f"transcript segment #{seg_index} ends at "
                            f"or before it starts "
                            f"({seg_start}..{seg_end}): {_short_repr(segment)}")
                if "words" in segment and segment["words"] is not None \
                        and not isinstance(segment["words"], list):
                    raise ValueError(
                        f"transcript segment #{seg_index} words must "
                        f"be a list: {_short_repr(segment['words'])}")
                if isinstance(segment.get("words"), list) and segment["words"]:
                    extend_capped(segment["words"])
                elif isinstance(segment.get("words"), list) \
                        and not (isinstance(segment.get("text"), str)
                                 and strip_c0(segment["text"]).strip()):
                    raise ValueError(
                        f"transcript segment #{seg_index} has an "
                        "empty words list and no text; refusing to "
                        "drop speech silently")
                elif isinstance(segment.get("text"), str) \
                        and strip_c0(segment["text"]).strip():
                    extend_capped(_split_segment(
                        segment, budget=MAX_WORDS - len(raw)))
                else:
                    raise ValueError(
                        f"transcript segment #{seg_index} has neither "
                        "words nor text; refusing to drop speech "
                        f"silently: {_short_repr(segment)}")
    words: list[Word] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"transcript word #{index} is not an object: "
                             f"{_short_repr(item)}")
        # A whitespace-only "word" must not shadow a real "text":
        # pick the first candidate with visible content. A lone
        # combining mark ("\u0301") survives strip_c0().strip()
        # yet renders blank, so it must not shadow "text" either.
        raw_text = ""
        for candidate in (item.get("word"), item.get("text")):
            if candidate is None:
                continue
            if not isinstance(candidate, str):
                raise ValueError(
                    f"transcript word #{index} text must be a string: "
                    f"{_short_repr(candidate)}")
            if has_visible_text(candidate):
                raw_text = candidate
                break
        text = strip_c0(raw_text).strip()
        if not text:
            continue
        if "start" not in item or "end" not in item:
            raise ValueError(
                f"transcript word #{index} ({_short_repr(text)}) lacks start/end timings")
        if isinstance(item["start"], bool) or isinstance(item["end"], bool):
            raise ValueError(
                f"transcript word #{index} ({_short_repr(text)}) has boolean timings")
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError(
                f"transcript word #{index} contains unpaired surrogates"
            ) from error
        start = finite_float(
            item["start"], field=f"transcript word #{index} start")
        end = finite_float(
            item["end"], field=f"transcript word #{index} end")
        words.append(Word(text=text, start=start, end=end))
    # Stable sort by start only: words sharing a start keep the
    # transcript (spoken) order instead of reordering by end.
    words.sort(key=lambda word: word.start)
    if not words:
        raise ValueError("no word timings found in transcript")
    return words


def _split_segment(segment: dict[str, Any],
                   budget: int = MAX_WORDS) -> list[dict[str, Any]]:
    if not isinstance(segment.get("text"), str):
        raise ValueError(f"transcript segment text must be a string: {_short_repr(segment)}")
    cleaned = strip_c0(segment["text"])
    # Count tokens without materializing them: a multi-megabyte segment
    # must hit the cap before split() builds a giant list.
    count = 0
    for _match in re.finditer(r"\S+", cleaned):
        count += 1
        if count > budget:
            raise ValueError(
                f"transcript has too many words: >{MAX_WORDS} "
                f"(cap {MAX_WORDS})")
    tokens = cleaned.split()
    if isinstance(segment.get("start"), bool) or isinstance(segment.get("end"), bool):
        raise ValueError("transcript segment has boolean timings")
    if "start" not in segment or "end" not in segment:
        raise ValueError(
            f"transcript segment lacks numeric start/end: {segment!r}")
    start = finite_float(segment["start"], field="transcript segment start")
    end = finite_float(segment["end"], field="transcript segment end")
    if end <= start:
        raise ValueError(
            f"transcript segment ends at or before it starts "
            f"({start}..{end}): {segment!r}")
    if not tokens:
        return []
    step = (end - start) / len(tokens)
    return [
        {"word": token, "start": start + i * step, "end": start + (i + 1) * step}
        for i, token in enumerate(tokens)
    ]


def plan_keep_segments(
    words: Iterable[Word],
    *,
    max_gap: float = 0.45,
    padding: float = 0.08,
    min_segment: float = 0.25,
    duration: float | None = None,
) -> list[Segment]:
    """Keep speech, drop long pauses, never cut inside a word.

    A new segment starts only when the silence between two words exceeds
    ``max_gap``. ``padding`` of breathing room is kept on both sides of
    every cut so speech never sounds clipped.
    """
    # Collect with the cap DURING iteration: sorted(words) consumed a
    # hostile/endless iterable whole before the cap could fire.
    collected = _collect_words(words)
    ordered = sorted(collected, key=lambda word: word.start)
    if not ordered:
        raise ValueError("cannot plan an edit without words")
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           for v in (max_gap, padding, min_segment)):
        raise ValueError("max_gap/padding/min_segment must be numbers, not bool")
    if duration is not None and (isinstance(duration, bool)
                                  or not isinstance(duration, (int, float))):
        raise ValueError("duration must be a number, not bool")
    max_gap = finite_float(max_gap, field="max_gap")
    padding = finite_float(padding, field="padding")
    min_segment = finite_float(min_segment, field="min_segment")
    if duration is not None:
        duration = finite_float(duration, field="duration")
    if not 0 <= max_gap <= 3600 or not 0 <= padding <= 60:
        raise ValueError("max_gap must be 0-3600 and padding 0-60 (finite)")
    if not 0 < min_segment <= 60:
        raise ValueError("min_segment must be finite and within (0, 60]")
    if duration is not None and not 0 < duration <= MAX_TIMELINE_SECONDS:
        raise ValueError("duration must be finite, > 0 and within 7 days")
    if duration is not None and duration < 0.001:
        # Below the 1ms timeline resolution every segment rounds to
        # start == end and Segment() died with a cryptic invariant.
        raise ValueError(
            f"duration {duration}s is too small: pass the real source "
            "duration (at least 0.001s / 1ms), not a placeholder")

    # Overlap-aware: a long word still sounding bridges the gap to the
    # next phrase even when the immediately-previous word already ended.
    groups: list[list[Word]] = [[ordered[0]]]
    group_end = ordered[0].end
    for current in ordered[1:]:
        if current.start - group_end > max_gap:
            groups.append([current])
            group_end = current.end
        else:
            groups[-1].append(current)
            group_end = max(group_end, current.end)

    # Hard ceiling for every bound: padding/min_segment expansion
    # past the 7-day cap (a word ending at MAX_TIMELINE_SECONDS)
    # made Segment() die on its invariant instead of clamping.
    ceiling = MAX_TIMELINE_SECONDS if duration is None \
        else min(duration, MAX_TIMELINE_SECONDS)
    segments: list[Segment] = []
    for group in groups:
        if duration is not None and group[0].start >= duration:
            continue  # speech after the declared duration: never invent time
        start = max(0.0, group[0].start - padding)
        end = min(max(w.end for w in group) + padding, ceiling)
        if end - start < min_segment:
            end = min(start + min_segment, ceiling)
            # At the ceiling the expansion can only grow
            # backwards, or a zero-length word at the cap
            # collapses to start == end.
            start = min(start, max(0.0, end - min_segment))
        # Floor the start / ceil the end to the 1ms grid: plain
        # round() moved both bounds INWARD half the time, cutting
        # up to 0.5ms into the first/last word -- the exact clip
        # padding exists to prevent. The 1e-9 (of a millisecond)
        # absorbs binary float noise on exact grid values. Then
        # clamp again so ceil can never cross the ceiling.
        rounded_start = max(
            0.0, math.floor(start * 1000 + 1e-9) / 1000)
        rounded_end = min(
            ceiling, math.ceil(end * 1000 - 1e-9) / 1000)
        if segments and rounded_start <= segments[-1].end:
            segments[-1] = Segment(
                segments[-1].start,
                min(ceiling,
                    max(segments[-1].end, rounded_end)))
        else:
            if rounded_end <= rounded_start:
                raise ValueError(
                    "speech segment is shorter than the 1ms timeline "
                    f"resolution (start {start}s, end {end}s, duration "
                    f"{duration}s); check the word timings/duration")
            segments.append(Segment(rounded_start, rounded_end))
    if not segments:
        raise ValueError("no speech falls inside the declared duration")
    return segments


def build_edl(
    words: list[Word],
    *,
    source: str,
    max_gap: float = 0.45,
    padding: float = 0.08,
    duration: float | None = None,
    punch_in: bool = False,
) -> dict[str, Any]:
    """Build a JSON edit decision list (EDL) an agent can review."""
    if not isinstance(punch_in, bool):
        raise ValueError(f"punch_in must be a boolean: {punch_in!r}")
    if not isinstance(source, str):
        raise ValueError(f"EDL source must be a string: {source!r}")
    if source:
        validate_local_path(source, label="EDL source")
    # Materialize first: plan_keep_segments consumes an iterator, and
    # the source_duration max() below then died on the empty stream
    # with a cryptic "max() arg is an empty sequence".
    words = _collect_words(words)
    segments = plan_keep_segments(
        words, max_gap=max_gap, padding=padding, duration=duration
    )
    if punch_in:
        segments = [
            Segment(seg.start, seg.end, zoom=1.0 if i % 2 == 0 else 1.08)
            for i, seg in enumerate(segments)
        ]
    edited_duration = sum(segment.duration for segment in segments)
    source_duration = duration if duration is not None else max(
        max(w.end for w in words), segments[-1].end)
    return {
        "version": 1,
        "source": source,
        "source_duration": math.ceil(source_duration * 1000 - 1e-9) / 1000,
        "edited_duration": round(edited_duration, 3),
        "removed_duration": round(max(0.0, source_duration - edited_duration), 3),
        "settings": {"max_gap": max_gap, "padding": padding, "punch_in": punch_in},
        "segments": [
            {
                "index": index,
                "start": segment.start,
                "end": segment.end,
                "duration": round(segment.duration, 3),
                "zoom": segment.zoom,
            }
            for index, segment in enumerate(segments)
        ],
    }


def segments_from_edl(edl: dict[str, Any]) -> list[Segment]:
    """Validated segments in EDL order.

    A shuffled JSON array is normalized to chronological order (the
    ``index`` field is never trusted). Overlapping segments are refused:
    they would duplicate footage and make caption remapping ambiguous.
    """
    if not isinstance(edl, dict):
        raise ValueError(f"EDL must be a JSON object: {type(edl).__name__}")
    raw = edl.get("segments")
    if not raw or not isinstance(raw, list):
        raise ValueError("EDL has no segments; refusing to treat it as the whole video")
    if len(raw) > 100_000:
        raise ValueError(f"EDL has too many segments: {len(raw)} (cap 100000)")
    segments = []
    for position, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"EDL segment #{position} is not an object: {item!r}")
        try:
            values = (item["start"], item["end"], item.get("zoom", 1.0))
        except KeyError as error:
            raise ValueError(
                f"EDL segment #{position} lacks start/end: {item!r}") from error
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               for v in values):
            raise ValueError(
                f"EDL segment #{position} has non-numeric timing/zoom: {item!r}")
        # "index" is never trusted (forged indexes are renumbered by
        # callers); chronological order is the edit order.
        segment = Segment(
            finite_float(values[0],
                         field=f"EDL segment #{position} start"),
            finite_float(values[1],
                         field=f"EDL segment #{position} end"),
            zoom=finite_float(values[2],
                              field=f"EDL segment #{position} zoom"))
        if round(segment.end, 3) <= round(segment.start, 3):
            # Sub-millisecond segment: trim=start=end in the graph,
            # an empty concat input that fails inside FFmpeg.
            raise ValueError(
                f"EDL segment #{position} is shorter than 1ms "
                f"({segment.start}-{segment.end}s); remove or widen it")
        segments.append(segment)
    segments.sort(key=lambda segment: (segment.start, segment.end))
    for previous, current in zip(segments, segments[1:]):
        if current.start < previous.end:
            raise ValueError(
                f"EDL segments overlap ({previous.start}-{previous.end}s "
                f"and {current.start}-{current.end}s); overlapping cuts "
                "duplicate footage")
    return segments


def _revalidate_segment(segment: object, index: int) -> Segment:
    """A Segment forged via object.__setattr__ bypasses __post_init__:
    NaN/inf/negative/str bounds mapped silently wrong. Re-run the
    constructor checks on the live values."""
    if not isinstance(segment, Segment):
        raise ValueError(
            f"segments[{index}] must be a Segment: "
            f"{_short_repr(segment)}")
    # Segment.__new__(Segment) has no attributes at all: getattr
    # with a default turns the raw AttributeError into the named
    # ValueError the forged-Word path already raises.
    Segment(getattr(segment, "start", None),
            getattr(segment, "end", None),
            getattr(segment, "zoom", None))
    return segment


def remap_time(time: float, segments: list[Segment]) -> float | None:
    """Map a source-timeline timestamp onto the edited timeline.

    Returns ``None`` when the timestamp falls inside a removed pause.
    """
    if isinstance(time, bool) or not isinstance(time, (int, float)):
        raise ValueError(f"time must be a finite number: {time!r}")
    time = finite_float(time, field="time")
    if segments is None or isinstance(segments, (str, bytes, dict)) \
            or not hasattr(segments, "__iter__"):
        raise ValueError(f"segments must be a list of Segment: {segments!r}")
    # Same discipline as remap_words: cap while collecting, sort
    # chronologically (out-of-order input mapped 0.5s to 1.5s),
    # refuse overlaps instead of first-match ambiguity.
    collected: list[Segment] = []
    for _i, segment in enumerate(segments):
        collected.append(_revalidate_segment(segment, _i))
        if len(collected) > MAX_SEGMENTS:
            raise ValueError(
                f"too many segments: >{MAX_SEGMENTS} "
                f"(cap {MAX_SEGMENTS})")
    ordered = sorted(collected, key=lambda seg: (seg.start, seg.end))
    for previous, current in zip(ordered, ordered[1:]):
        if current.start < previous.end:
            raise ValueError(
                f"segments overlap ({previous.start}-{previous.end}s "
                f"and {current.start}-{current.end}s); overlapping "
                "cuts make remapping ambiguous")
    offset = 0.0
    for segment in ordered:
        if segment.start <= time <= segment.end:
            return offset + (time - segment.start)
        offset += segment.duration
    return None


def remap_words(words: Iterable[Word], segments: list[Segment]) -> list[Word]:
    """Move word timings onto the edited timeline, dropping cut words.

    Bisect over segment ends with prefix offsets: O((words+segments)
    log segments), never the old words x segments scan (200k words
    against a many-cut EDL was quadratic). Segments are taken in
    chronological order, as segments_from_edl returns them.
    Overlapping segments are refused (as segments_from_edl refuses
    them): they make ends non-monotonic, the mapping ambiguous, and
    the old first-overlap fallback scan quadratic."""
    words = _collect_words(words)
    if segments is None or isinstance(segments, (str, bytes, dict)) \
            or not hasattr(segments, "__iter__"):
        raise ValueError(f"segments must be a list of Segment: {segments!r}")
    collected_segments: list[Segment] = []
    for _i, segment in enumerate(segments):
        collected_segments.append(_revalidate_segment(segment, _i))
        if len(collected_segments) > MAX_SEGMENTS:
            raise ValueError(
                f"too many segments: >{MAX_SEGMENTS} "
                f"(cap {MAX_SEGMENTS})")
    ordered = sorted(collected_segments,
                     key=lambda seg: (seg.start, seg.end))
    for previous, current in zip(ordered, ordered[1:]):
        if current.start < previous.end:
            raise ValueError(
                f"segments overlap ({previous.start}-{previous.end}s "
                f"and {current.start}-{current.end}s); overlapping "
                "cuts make caption remapping ambiguous")
    ends = [seg.end for seg in ordered]
    starts = [seg.start for seg in ordered]
    offsets: list[float] = []
    running = 0.0
    for seg in ordered:
        offsets.append(running)
        running += seg.duration
    remapped: list[Word] = []
    count = 0
    prev_segment: int | None = None
    for word in words:
        count += 1
        if count > MAX_WORDS:
            raise ValueError(
                f"too many words: >{MAX_WORDS} (cap {MAX_WORDS})")
        if word.end == word.start:
            # Zero-duration word (Whisper emits them): the piece
            # scan below needs end > start, so it vanished silently
            # even inside kept footage. Keep it as a 10ms piece
            # [t, t+0.01] clamped inside its segment (shifted back
            # at the segment end, whole segment when it is shorter
            # than 10ms); outside every segment it is cut, as before.
            index = bisect.bisect_right(starts, word.start) - 1
            if index >= 0 and word.start <= ordered[index].end:
                segment = ordered[index]
                if segment.duration <= 0.01:
                    piece = (offsets[index],
                             offsets[index] + segment.duration)
                else:
                    local = min(word.start - segment.start,
                                segment.duration - 0.01)
                    piece = (offsets[index] + local,
                             offsets[index] + local + 0.01)
                _brk = prev_segment is not None and index > prev_segment and \
                    ordered[index].start - ordered[prev_segment].end > 0.7
                remapped.append(Word(word.text, round(piece[0], 3),
                                     round(piece[1], 3), _brk))
                prev_segment = index
            continue
        # Clamp at segment edges: a word that starts in kept footage
        # and ends inside a removed pause is still heard (partly), so
        # it keeps its caption clipped to the segment instead of
        # vanishing; same for a word starting inside the pause.
        # A word crossing into the NEXT kept segment (adjacent cuts
        # [0,5],[5,10], or across a removed pause) keeps every piece:
        # pieces are contiguous on the edited timeline (the pause is
        # gone), so they fuse into one caption instead of truncating
        # at the first segment's end.
        first = bisect.bisect_right(ends, word.start)
        last = bisect.bisect_left(starts, word.end) - 1
        if last < first or first >= len(ordered):
            continue
        pieces: list[tuple[float, float]] = []
        if last - first > 16:
            # A word spanning thousands of segments: the fused piece
            # is first-piece-start .. last-piece-end by construction;
            # iterating every segment per word would be quadratic.
            head, tail = ordered[first], ordered[last]
            pieces.append((
                offsets[first] + max(0.0, word.start - head.start),
                offsets[last] + min(tail.duration,
                                    word.end - tail.start)))
        else:
            for index in range(first, last + 1):
                segment = ordered[index]
                if word.end <= segment.start or word.start >= segment.end:
                    continue
                offset = offsets[index]
                start = offset + max(0.0, word.start - segment.start)
                end = offset + min(segment.duration,
                                   word.end - segment.start)
                if end <= start:
                    continue
                if pieces and start <= pieces[-1][1] + 1e-9:
                    pieces[-1] = (pieces[-1][0],
                                  max(pieces[-1][1], end))
                else:
                    pieces.append((start, end))
        _emitted = False
        for start, end in pieces:
            if end > start:
                _brk = (not _emitted and prev_segment is not None
                        and first > prev_segment and ordered[first].start
                        - ordered[prev_segment].end > 0.7)
                remapped.append(Word(word.text, round(start, 3),
                                     round(end, 3), _brk))
                _emitted = True
        if _emitted:
            prev_segment = last
    return remapped

def group_words(
    words: Iterable[Word],
    *,
    max_words: int = 5,
    max_chars: int = 34,
    max_duration: float = 2.4,
) -> list[list[Word]]:
    """Group words into short, readable caption cards."""
    if isinstance(max_words, bool) or not isinstance(max_words, int) \
            or not 1 <= max_words <= 100:
        raise ValueError(f"max_words must be an integer 1-100: {max_words!r}")
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) \
            or not 1 <= max_chars <= 1000:
        raise ValueError(f"max_chars must be an integer 1-1000: {max_chars!r}")
    if isinstance(max_duration, bool) \
            or not isinstance(max_duration, (int, float)):
        raise ValueError(f"max_duration must be finite within (0, 60]: {max_duration!r}")
    max_duration = finite_float(max_duration, field="max_duration")
    if not 0 < max_duration <= 60:
        raise ValueError(f"max_duration must be finite within (0, 60]: {max_duration!r}")
    # Chronological order is a precondition of caption grouping:
    # out-of-order words used to fuse into one backwards card.
    collected = _collect_words(words)
    collected.sort(key=lambda word: word.start)
    groups: list[list[Word]] = []
    current: list[Word] = []
    for word in collected:
        candidate = current + [word]
        text = " ".join(item.text for item in candidate)
        too_long = (
            len(candidate) > max_words
            or len(text) > max_chars
            or max(w.end for w in candidate) - candidate[0].start > max_duration
        )
        sentence_break = bool(current) and current[-1].text.endswith((".", "!", "?", "…"))
        # A long pause is a segment boundary: grouping across it
        # showed the next phrase's words during the removed pause
        # (render audit 2026-12-20).
        pause_break = bool(current) and (word.break_before or word.start - max(w.end for w in current) > 0.7)
        if current and (too_long or sentence_break or pause_break):
            groups.append(current)
            current = [word]
        else:
            current = candidate
    if current:
        groups.append(current)
    return groups


def _check_seconds(seconds: float) -> float:
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise ValueError(f"timestamp must be a finite number: {seconds!r}")
    value = finite_float(seconds, field="timestamp")
    if not 0 <= value <= 7 * 24 * 3600:
        raise ValueError(
            f"timestamp must be within 0-7d: {seconds!r}")
    return value


def _format_srt_ms(milliseconds: int) -> str:
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def srt_timestamp(seconds: float) -> str:
    return _format_srt_ms(int(round(_check_seconds(seconds) * 1000)))


def _srt_time_range(start: float, end: float) -> tuple[str, str]:
    """Formatted (start, end) with end strictly after start.

    Round-half-even can collapse a real interval onto one tick
    (0.0155-0.0165s both round to 16ms; ASS 0.015-0.020s both to
    2cs): a cue whose formatted end equals its start never renders.
    Bump the formatted end by one tick instead of emitting an
    invisible cue."""
    start_ms = int(round(_check_seconds(start) * 1000))
    end_ms = int(round(_check_seconds(end) * 1000))
    if end_ms <= start_ms:
        end_ms = start_ms + 1
    return _format_srt_ms(start_ms), _format_srt_ms(end_ms)


def _format_ass_cs(centiseconds: int) -> str:
    hours, centiseconds = divmod(centiseconds, 360_000)
    minutes, centiseconds = divmod(centiseconds, 6_000)
    secs, centiseconds = divmod(centiseconds, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"


def ass_timestamp(seconds: float) -> str:
    return _format_ass_cs(int(round(_check_seconds(seconds) * 100)))


def _ass_time_range(start: float, end: float) -> tuple[str, str]:
    """Formatted (start, end) with end at least 1cs after start;
    see _srt_time_range for the round-half-even collapse."""
    start_cs = int(round(_check_seconds(start) * 100))
    end_cs = int(round(_check_seconds(end) * 100))
    if end_cs <= start_cs:
        end_cs = start_cs + 1
    return _format_ass_cs(start_cs), _format_ass_cs(end_cs)


def _require_encodable(text: str, label: str = "text") -> str:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{label} must be encodable text: {error}")
    return text


def _escape_srt(text: str) -> str:
    # SRT players (YouTube included) interpret <b>/<font> markup: a
    # transcript must not smuggle formatting into the caption file.
    cleaned = re.sub(r"[\r\n\t]+", " ", strip_c0(_require_encodable(text, "caption text")))
    # Also neutralise ASS override blocks ({\an8} repositions the
    # caption in SRT players that honour them) and ASS text escapes
    # (\N/\n/\h): a literal backslash from the transcript becomes
    # U+29F5, which renders as a backslash-like glyph but can never
    # start a formatting sequence. (The old replace("\\", "\\")
    # was a no-op.)
    return (cleaned.replace("\\", "\u29f5").replace("{", "\\{")
            .replace("}", "\\}").replace("&", "&amp;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def to_srt(words: Iterable[Word], **grouping: Any) -> str:
    groups = group_words(words, **grouping)
    if not groups or any(
            not any(has_visible_text(word.text) for word in group)
            for group in groups):
        # An empty/invisible-only word group emitted a blank cue
        # with a success exit; a caption nobody can read is a
        # broken transcript, not a caption.
        raise ValueError(
            "cannot build SRT captions without visible words; the "
            "transcript is empty, no words survive the EDL, or a "
            "word group has no visible text")
    blocks = []
    for index, group in enumerate(groups, start=1):
        start = group[0].start
        end = max(max(w.end for w in group), start + 0.001)
        if index < len(groups):
            # Overlapping Whisper timings: clamp like ASS so cues
            # never stack on screen at once.
            end = min(end, max(groups[index][0].start, start + 0.001))
        start_text, end_text = _srt_time_range(start, end)
        blocks.append(
            f"{index}\n{start_text} --> {end_text}\n"
            + " ".join(_escape_srt(word.text) for word in group)
        )
    return "\n\n".join(blocks) + "\n"


_ASS_STYLES = {
    # name: (primary, highlight, outline, back, fontsize, bold, alignment, margin_v, border_style)
    # margin_v 460-520 at 1920 tall: above the bottom-22% platform UI zone
    # (422px), offsets between styles preserved.
    "cinematic-gold": ("&H00FFFFFF", "&H0000D7FF", "&H00000000", "&HAA000000", 64, -1, 2, 520, 1),
    "clean-white": ("&H00FFFFFF", "&H0000FFFF", "&H00000000", "&H66000000", 58, -1, 2, 480, 1),
    "bold-yellow": ("&H0000FFFF", "&H00FFFFFF", "&H00000000", "&HAA000000", 66, -1, 2, 500, 1),
    "neon-cyan": ("&H00FFFFFF", "&H00FFFF00", "&H00000000", "&HAA000000", 62, -1, 2, 510, 1),
    "minimal-mono": ("&H00FFFFFF", "&H00FFFFFF", "&H00000000", "&H44000000", 48, 0, 2, 460, 1),
    "karaoke-box": ("&H00FFFFFF", "&H00000000", "&H0000D7FF", "&H0000D7FF", 60, -1, 2, 510, 3),
}

CAPTION_STYLES = sorted(_ASS_STYLES)


def _validate_font(font: str) -> str:
    if isinstance(font, str) and len(font) > 128:
        raise ValueError(f"font name too long ({len(font)} chars, cap 128)")
    if not isinstance(font, str) or not re.fullmatch(r"[\w .\-]+", font or "") \
            or not any(ch.isalnum() for ch in font):
        raise ValueError(
            f"invalid font name {font!r}: use letters, digits, spaces, "
            "dots or hyphens only (no commas or line breaks)")
    return font


def _escape_ass(text: str) -> str:
    # A literal backslash from the transcript must never start an
    # ASS sequence: backslash-N/n/h are line-break/hard-space formatting
    # in libass and doubling the backslash does not reliably stop
    # that. U+29F5 renders backslash-like but is inert. Braces are
    # escaped after, so a transcript backslash-brace stays literal
    # too; only real CR/LF becomes the intended line break.
    return (
        strip_c0(_require_encodable(text, 'caption text')).replace("\t", " ")
        .replace("\\", "\u29f5")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\r\n", "\\N")
        .replace("\r", "\\N")
        .replace("\n", "\\N")
    )


_WIDE_GLYPHS = {"m": 0.89, "w": 0.78, "@": 0.98, "%": 0.89,
                "&": 0.72, "\u2014": 1.0, "\u2026": 0.89,
                # Symbols/ligatures/fractions the 0.62/0.78 defaults
                # under-measured (Arial/DejaVu advances): ™ is a full
                # em, ©/® ~0.74-0.8, Æ/Œ ligatures ~1.0 (the
                # isupper 0.78 branch shrank them), vulgar fractions
                # ~0.83, stars/dingbats a full em.
                "\u2122": 1.0, "\u00a9": 0.8, "\u00ae": 0.8,
                "\u00c6": 1.0, "\u0152": 1.0,
                "\u00e6": 0.92, "\u0153": 0.95,
                "\u00bc": 0.9, "\u00bd": 0.9, "\u00be": 0.9,
                "\u2153": 0.9, "\u2154": 0.9, "\u215b": 0.9,
                "\u2605": 1.0, "\u2606": 1.0}


def _text_units(text: str, factor: float = 0.62) -> float:
    """Rendered width of text in em units (per-glyph model).

    len() * 0.62 under-measures CJK/fullwidth glyphs (1.0em),
    capitals (0.78em) and W/M (1.11/1.0em) and over-measures
    combining marks (0) and spaces (0.32em): a 14-glyph CJK cover
    title modeled 955px but rendered ~1540px, off both edges.
    ``factor`` scales the whole model for narrower fonts."""
    scale = factor / 0.62
    total = 0.0
    for ch in text:
        if unicodedata.combining(ch):
            width = 0.0
        elif ch == "W":
            width = 1.11
        elif ch == "M":
            width = 1.0
        elif ch in _WIDE_GLYPHS:
            # m/w/@/%/&/em-dash are far wider than the 0.62 default
            # (Arial Bold m=0.889em, @=0.975em; DejaVu wider still):
            # a title of m's modeled inside the canvas and rendered
            # off both edges.
            width = _WIDE_GLYPHS[ch]
        elif ch == " ":
            width = 0.32
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            width = 1.0
        elif unicodedata.category(ch)[0] == "S":
            # Remaining symbols (currency, math, arrows, dingbats)
            # render near a full em in caption fonts; the 0.62
            # default let symbol-heavy lines overflow. Over-
            # measuring a narrow $ only shrinks type a little.
            width = 1.0
        elif ch.isupper():
            width = 0.78
        else:
            width = 0.62
        total += width
    return total * scale


def _fit_fs(text: str, base: int, avail_px: float,
            factor: float = 0.62) -> int:
    """Font size that keeps one unwrapped line inside avail_px
    (WrapStyle 2 never wraps; a capped-but-long line at full size
    renders off the canvas edge). Floor 18: below that text is
    unreadable, so callers wrap instead of shrinking further."""
    units = max(_text_units(text, factor), factor)
    return max(18, min(base, int(avail_px / units)))



def _grapheme_clusters(text: str) -> list[str]:
    """Split into user-perceived characters for hard-breaking.

    A per-codepoint split could strand a combining mark at the
    start of the next chunk (rendering on a dotted circle), cut
    an emoji ZWJ sequence in half, drop a variation selector
    onto the next line, or split a regional-indicator flag pair
    into two letter symbols. Never break before a combining
    mark / variation selector / emoji modifier / tag char /
    ZWJ, never break after a ZWJ, and keep regional indicators
    paired (break only before the 1st, 3rd, 5th... of a run).
    """
    clusters: list[str] = []
    for char in text:
        code = ord(char)
        if not clusters:
            clusters.append(char)
            continue
        previous = clusters[-1]
        join = (
            unicodedata.category(char)[0] == "M"
            or unicodedata.combining(char) != 0
            or char in "\u200c\u200d"          # ZWNJ / ZWJ
            or previous.endswith("\u200d")     # after ZWJ
            or 0xFE00 <= code <= 0xFE0F        # variation selectors
            or 0xE0100 <= code <= 0xE01EF      # VS supplement
            or 0x1F3FB <= code <= 0x1F3FF      # emoji skin tones
            or 0xE0020 <= code <= 0xE007F      # tag characters
        )
        if not join and 0x1F1E6 <= code <= 0x1F1FF:
            # Regional indicator: join only to complete a pair --
            # an odd trailing run in the current cluster means
            # this one is its second half.
            trailing = 0
            for tail in reversed(previous):
                if 0x1F1E6 <= ord(tail) <= 0x1F1FF:
                    trailing += 1
                else:
                    break
            join = trailing % 2 == 1
        if join:
            clusters[-1] = previous + char
        else:
            clusters.append(char)
    return clusters


def _caption_event_text(group: list[Word], active_index: int | None, *,
                        primary: str, accent: str, size: int,
                        width: int, height: int = 1920) -> str:
    """One caption event's text, shrunk/wrapped to stay on canvas.

    WrapStyle 2 never wraps and the style font is fixed, so a single
    long word (40 chars at fs64 on a 1080 canvas) rendered off both
    edges. Shrink this event with a font-size tag first; when even the readable
    floor (18) cannot fit the line, wrap between words and hard-break
    a word longer than a whole line."""
    # Internal newlines in a transcript token became literal \N
    # lines the height cap never counted (100 breaks = a wall):
    # collapse all internal whitespace before measuring.
    texts = [" ".join(word.text.split()).upper() for word in group]
    plain = " ".join(texts)
    avail = max(1, width - 140)  # style MarginL/MarginR are 70 each
    fs = _fit_fs(plain, size, avail)
    # Legibility floor: a multi-word card that only fits one line
    # below 48px (the QA floor) wraps to two lines at 48 instead
    # of shrinking -- the uniform shrink dragged a whole file to
    # 39px because one 32-char card was allowed by grouping.
    # 48px floor is at 1080 wide; scale it with the canvas.
    _floor = (min(size, max(18, round(48 * width / 1080)))
              if size >= 48 else 18)
    if _text_units(plain) * fs <= avail and fs >= _floor:
        parts = []
        for position, text in enumerate(texts):
            escaped = _escape_ass(text)
            if position == active_index:
                parts.append(f"{{\\c{accent}}}{escaped}{{\\c{primary}}}")
            else:
                parts.append(escaped)
        prefix = f"{{\\fs{fs}}}" if fs < size else ""
        return prefix + " ".join(parts)
    # Wrap by rendered units, not chars: CJK/capital glyphs are
    # wider than the 0.62em average the char capacity assumed.
    capacity = max(0.62, avail / _floor)
    lines: list[str] = []
    line, line_units = "", 0.0
    for position, text in enumerate(texts):
        # Hard-break by grapheme cluster, never by codepoint: a
        # chunk boundary before a combining mark / ZWJ / variation
        # selector, or inside a regional-indicator pair, renders
        # as broken glyphs on both lines. A single cluster wider
        # than the line stays whole (it cannot be split at all).
        chunks, chunk, chunk_units = [], "", 0.0
        for cluster in _grapheme_clusters(text):
            cluster_units = _text_units(cluster)
            if chunk and chunk_units + cluster_units > capacity:
                chunks.append(chunk)
                chunk, chunk_units = "", 0.0
            chunk += cluster
            chunk_units += cluster_units
        chunks.append(chunk)
        for chunk_index, chunk in enumerate(chunks):
            separator = "" if chunk_index or not line else " "
            added = _text_units(separator + chunk)
            if line and line_units + added > capacity:
                lines.append(line)
                line, line_units, separator = "", 0.0, ""
                added = _text_units(chunk)
            escaped = _escape_ass(chunk)
            if position == active_index:
                escaped = f"{{\\c{accent}}}{escaped}{{\\c{primary}}}"
            line += separator + escaped
            line_units += added
    if line or not lines:
        lines.append(line)
    # Line cap by canvas height, like kinetic/title: a 1000-char
    # token hard-broke into 16 fs18 lines climbing over the face,
    # and 500 chars on 320x240 made 42. A caption block anchored
    # above the bottom safe zone gets at most ~1 line per 320px of
    # height (6 at 1920, floor 4 so small canvases keep normal
    # 2-4 line cards); beyond that the transcript token is not a
    # caption, so refuse naming the longest word.
    max_lines = max(4, height // 320)
    if len(lines) > max_lines:
        longest = max(texts, key=len)
        raise ValueError(
            f"caption wraps to {len(lines)} lines on a "
            f"{width}x{height} canvas (max {max_lines} fit above "
            f"the bottom safe zone); longest word "
            f"{longest[:60]!r} ({len(longest)} chars) — shorten "
            "or split it instead of rendering a wall of text "
            "over the picture")
    return f"{{\\fs{_floor}}}" + "\\N".join(lines)

def to_ass(
    words: Iterable[Word],
    *,
    width: int = 1080,
    height: int = 1920,
    style: str = "cinematic-gold",
    font: str = "Arial",
    highlight: bool = True,
    **grouping: Any,
) -> str:
    """Render word-highlighted ASS captions sized for the target canvas."""
    if not isinstance(highlight, bool):
        raise ValueError(f"highlight must be a boolean: {highlight!r}")
    _check_canvas(width, height)
    if width < 320 or height < 240:
        raise ValueError(
            f"to_ass needs a canvas of at least 320x240 (got "
            f"{width}x{height}); caption margins/type would render "
            "off-canvas — use a larger canvas/preset")
    if not isinstance(style, str) or style not in _ASS_STYLES:
        raise ValueError(f"unknown caption style {style!r}; choose from {sorted(_ASS_STYLES)}")
    font = _validate_font(font)
    primary, accent, outline, back, size, bold, alignment, margin_v, border = _ASS_STYLES[style]
    # Scale the vertical margin with the canvas so safe zones hold on 16:9 too.
    margin_v = int(margin_v * height / 1920)
    header = f"""[Script Info]
Title: ReelForge captions
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ReelForge,{font},{size},{primary},{accent},{outline},{back},{bold},0,0,0,100,100,0,0,{border},4,1,{alignment},70,70,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    groups = group_words(words, **grouping)
    if not groups or any(
            not any(has_visible_text(word.text) for word in group)
            for group in groups):
        raise ValueError(
            "cannot build ASS captions without visible words; the "
            "transcript is empty, no words survive the EDL, or a "
            "word group has no visible text")
    # Groups that START at the same instant (Whisper duplicate
    # timestamps split by max_words/max_chars/sentence breaks):
    # the same-instant dedupe below kept only the LAST group's
    # event, so every earlier group's words vanished from the
    # captions. Merge consecutive same-start groups into one card
    # so all their words render (highlight still steps per word;
    # only the final highlight state of the merged card shows).
    merged: list[list[Word]] = []
    for group in groups:
        if merged and round(group[0].start, 3) == \
                round(merged[-1][0].start, 3):
            merged[-1] = merged[-1] + group
        else:
            merged.append(list(group))
    groups = merged
    # Uniform font size for the whole file: per-event shrink made
    # short chunks visibly grow mid-video (render audit). The
    # smallest fit across groups wins; wrap-path groups (fit
    # below the 18 floor) keep their wrapped fs18 rendering.
    _fits = [_fit_fs(" ".join(" ".join(w.text.split()).upper()
                              for w in group), size,
                     max(1, width - 140)) for group in groups]
    _uniform = min([size] + [f for f in _fits if f >= 18])
    if size >= 48:
        # Cards below the floor wrap (see _caption_event_text);
        # the style size itself must not sink under it.
        _uniform = max(_uniform,
                       min(size, max(18, round(48 * width / 1080))))
    if _uniform < size:
        # Anchor on the Style line: a font literally named like
        # the style size (font="64") made a bare ",{size}," replace
        # hit the Fontname field instead of Fontsize.
        header = header.replace(
            f"Style: ReelForge,{font},{size},",
            f"Style: ReelForge,{font},{_uniform},", 1)
        size = _uniform
    raw: list[tuple[float, float, str]] = []
    for group in groups:
        if highlight:
            for index, active in enumerate(group):
                end = max(active.end, active.start + 0.01)
                text = _caption_event_text(
                    group, index, primary=primary, accent=accent,
                    size=size, width=width, height=height)
                raw.append((active.start, end, text))
        else:
            text = _caption_event_text(
                group, None, primary=primary, accent=accent,
                size=size, width=width, height=height)
            end = max(max(w.end for w in group), group[0].start + 0.01)
            raw.append((group[0].start, end, text))
    events = []
    for i, (start, end, text) in enumerate(raw):
        if i + 1 < len(raw) and raw[i + 1][0] == start:
            # Same-instant words: only the last highlight state is
            # ever visible; identical stacked events displace text.
            continue
        # Global clamp: overlapping timings (common from Whisper)
        # produced simultaneous Dialogue events on one layer, and
        # libass stacks/displaces them out of the safe zone. The
        # old clamp only looked inside the group, so a long word
        # forming its own group stayed up over the next groups.
        if i + 1 < len(raw):
            nxt = raw[i + 1][0]
            end = min(end, max(nxt, start + 0.01))
        start_text, end_text = _ass_time_range(start, end)
        events.append(
            "Dialogue: 0,"
            f"{start_text},{end_text},"
            f"ReelForge,,0,0,0,,{text}")
    return header + "\n".join(events) + "\n"


def slugify(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"slugify value must be a string: {value!r}")
    folded = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")
    # Cap the length: a slug names projects/files, and an uncapped
    # one (a whole transcript line slugified) blows the 255-unit
    # filename limit once a suffix/extension is appended. 64
    # keeps it a name, not a paragraph; never end on a hyphen.
    slug = slug[:64].rstrip("-")
    return slug or "video-project"

def _replace_with_retry(src: str | Path, dst: str | Path) -> None:
    """os.replace that survives a transient Windows file lock.

    On Windows a just-rendered target held open by an antivirus
    scan, the search indexer or a preview pane makes os.replace
    raise PermissionError; without a retry the finished render
    was discarded as if the render itself had failed. Retry only
    that case (win32 + PermissionError) with backoff 0.1s -> 2s;
    anything else, and a lock that outlasts the retries, raises
    at once / with a clear message naming the locked file.
    """
    delay = 0.1
    while True:
        try:
            os.replace(src, dst)
            return
        except PermissionError as error:
            if sys.platform != "win32":
                raise
            if delay > 2.0:
                raise PermissionError(
                    f"could not replace {dst}: the file is locked "
                    "(open in a player/preview, antivirus or indexer "
                    "scan); close whatever holds it and re-run -- "
                    "the previous file was left untouched") from error
            time.sleep(delay)
            delay *= 2


def atomic_write_text(content: str, path: str | Path) -> Path:
    """Encode first, write to a sibling temp, os.replace: a surrogate or
    crash mid-write can never truncate the previous good file."""
    import os
    import tempfile
    if not isinstance(content, str):
        raise ValueError(
            f"content to write must be a string: {_short_repr(content)}")
    _require_encodable(content, "content to write")
    data = content.encode("utf-8")  # raises before touching the target
    validate_windows_output_path(path, label="output")
    # Same cwd-link gap as read_bounded_text: refuse a relative
    # output whose cwd chain leads to a UNC share before writing.
    refuse_network_link(path, label="output")
    # Text/JSON/ASS/HTML outputs follow the same rule as media
    # outputs: never write through a symlinked/junction ancestor
    # (the file would land outside the folder the user named).
    # symlinked_components keeps the /tmp,/var,/etc system-link
    # exemption every legitimate temp output needs.
    _linked = symlinked_components(path)
    if _linked:
        raise ValueError(
            f"output is a symlink (or under one): {_linked[0]}; "
            "pass a real file path (not the link)")
    target = Path(path)
    # A parent (or ancestor) that is a regular file made mkdir
    # leak a bare FileExistsError/NotADirectoryError naming the
    # wrong path; say which component blocks the output.
    for ancestor in (target.parent, *target.parent.parents):
        if os.path.lexists(ancestor):
            if not ancestor.is_dir():
                raise ValueError(
                    f"output parent {ancestor} exists and is not "
                    f"a directory; cannot write {target} under it "
                    "-- choose another output path")
            break
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except (FileExistsError, NotADirectoryError) as error:
        raise ValueError(
            f"output parent {target.parent} is not a usable "
            f"directory; cannot write {target} under it "
            "-- choose another output path") from error
    try:
        existing = target.lstat()
    except OSError:
        existing = None
    if existing is not None and not stat.S_ISREG(existing.st_mode):
        # os.replace would silently destroy a FIFO/device/socket
        # or the symlink itself; refuse by name like init/approval.
        raise ValueError(
            f"output {target} exists and is not a regular file "
            "(symlink/FIFO/device/directory); remove it first "
            "instead of replacing it silently")
    # mkstemp creates 0600: preserve the previous file's mode (or a sane
    # 0644 for new files) instead of silently tightening permissions.
    try:
        # 0o777 only: never propagate setuid/setgid/sticky bits.
        mode = target.stat().st_mode & 0o777
    except OSError:
        # New file: respect the umask (a fixed 0644 exposed private
        # transcripts under umask 077).
        # Reading the umask requires setting it; hold a lock so a
        # concurrent thread in this process cannot create a file
        # under the momentary umask 0.
        with _UMASK_LOCK:
            current_umask = os.umask(0)
            os.umask(current_umask)
        mode = 0o666 & ~current_umask
    # Short fixed prefix: target.name can be near the 255-byte filename
    # limit, and prefixing it makes mkstemp fail with ENAMETOOLONG.
    fd, tmp = tempfile.mkstemp(dir=str(target.parent),
                               prefix=".rf-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())  # durable before the rename
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass  # Windows ACLs: mode bits are best-effort there
        _replace_with_retry(tmp, target)
        try:  # make the rename itself durable (POSIX; no-op on Windows)
            dir_fd = os.open(str(target.parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return target


def dump_json(data: Any, path: str | Path) -> Path:
    return atomic_write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        path)


def word_to_dict(word: Word) -> dict[str, Any]:
    return asdict(word)


FILLER_WORDS = {
    "né", "tipo", "ah", "eh", "ãh", "hum", "então", "assim",
    "um", "uh", "like", "you know", "actually", "basically",
}


def analyze_transcript(words: list[Word], *, max_gap: float = 0.45) -> dict[str, Any]:
    """Editorial analytics an agent can act on before cutting anything."""
    words = _collect_words(words)
    if not words:
        raise ValueError("cannot analyze an empty transcript")
    if isinstance(max_gap, bool) or not isinstance(max_gap, (int, float)):
        raise ValueError("max_gap must be a number, not bool")
    # Span, not absolute end: a transcript excerpt starting at
    # t=100s reported duration=101s, a near-zero words/minute
    # and an empty hook (no word starts before 3s absolute).
    # The base is the earliest start; duration is the span.
    base = min(word.start for word in words)
    end = max(word.end for word in words)
    duration = end - base
    if duration <= 0:
        raise ValueError(
            "transcript has no positive duration (word timings are all "
            "0-0); re-transcribe with real word timestamps")
    if duration < 0.001:
        # Same 1ms floor plan_keep_segments enforces on the absolute
        # duration: a sub-ms span at t=100 slipped past it (absolute
        # end is large) and reported an edited duration hundreds of
        # times the span from min_segment expansion.
        raise ValueError(
            f"transcript span {duration}s is too small (below the "
            "0.001s / 1ms timeline resolution); re-transcribe with "
            "real word timestamps")
    max_gap = finite_float(max_gap, field="max_gap")
    if not 0 <= max_gap <= 3600:
        raise ValueError("max_gap must be finite and within 0-3600")
    ordered = sorted(words, key=lambda w: w.start)
    # Union of speech intervals: overlapping words must not double-count
    # speaking time or invent a pause inside a still-sounding word.
    speaking = 0.0
    union_start = union_end = None
    for word in ordered:
        if union_end is None or word.start > union_end:
            if union_end is not None:
                speaking += union_end - union_start
            union_start, union_end = word.start, word.end
        else:
            union_end = max(union_end, word.end)
    if union_end is not None:
        speaking += union_end - union_start
    pauses = []
    running_end, running_word = ordered[0].end, ordered[0]
    for current in ordered[1:]:
        if current.start - running_end > max_gap:
            pauses.append({
                "after": running_word.text,
                "start": round(running_end, 3),
                "end": round(current.start, 3),
                "duration": round(current.start - running_end, 3),
            })
        if current.end > running_end:
            running_end, running_word = current.end, current
    fillers: dict[str, int] = {}
    # "(tipo)" / '"tipo"' are the same filler; strip wrapping
    # punctuation, and match two-word fillers ("you know") as
    # bigrams -- a single token can never equal the phrase.
    _strip_chars = ".,!?…()[]{}<>\"'«»“”‘’;:\u2014-"
    # Ordered tokens: filler bigrams ("you know") in input order
    # missed the phrase (or invented one) on an unsorted
    # transcript, exactly like the hook below.
    tokens = [word.text.lower().strip(_strip_chars) for word in ordered]
    for token in tokens:
        if token in FILLER_WORDS:
            fillers[token] = fillers.get(token, 0) + 1
    for first, second in zip(tokens, tokens[1:]):
        phrase = f"{first} {second}"
        if phrase in FILLER_WORDS:
            fillers[phrase] = fillers.get(phrase, 0) + 1
    # plan_keep_segments takes an absolute source duration, so it
    # gets the absolute end, not the span.
    segments = plan_keep_segments(words, max_gap=max_gap, duration=end)
    # Hook is a preview, not a transcript dump: forged/dense timings
    # (thousands of words starting <3s, each up to 1000 chars) made
    # an unbounded string that QA/JSON then echoed whole. Cap at
    # ~30 words / 500 chars with an explicit truncation marker.
    # First 3s from the base, not from t=0 absolute.
    _hook_words = [w.text for w in ordered if w.start < base + 3.0]
    hook = " ".join(_hook_words[:30])
    if len(_hook_words) > 30 or len(hook) > 500:
        hook = hook[:500].rstrip() + " …[truncated]"
    return {
        "words": len(words),
        "duration": round(duration, 3),
        "speaking_time": round(speaking, 3),
        "words_per_minute": round(len(words) / duration * 60, 1) if duration else 0,
        # ordered, not input order: an unsorted transcript must not
        # scramble the hook the QA check reads.
        "hook_first_3s": hook,
        "pauses_over_threshold": len(pauses),
        "longest_pauses": sorted(pauses, key=lambda p: -p["duration"])[:5],
        "filler_words": fillers,
        # Clamp to the transcript span [base, end]: padding before
        # the first word (an excerpt starting at t=100) counted
        # edited time outside the span, so the estimate exceeded
        # the reported duration.
        "estimated_edited_duration": round(
            sum(max(0.0, min(segment.end, end)
                    - max(segment.start, base))
                for segment in segments), 3
        ),
    }


def _wrap_ass_lines(text: str, *, max_chars: int, max_lines: int,
                    label: str, base_fs: int | None = None,
                    avail_px: float | None = None) -> str:
    """Word-wrap one ASS text field (WrapStyle 2 never wraps, so a
    long multi-word line would render off both canvas edges).

    With ``base_fs``/``avail_px``, each line also shrinks via a
    per-line ``\\fs`` tag: the char cap alone does not fit the canvas
    (38 chars at fs44 models 1036px > 960px usable on 1080 wide)."""
    lines, current = [], ""
    for word in strip_c0(text).split():
        if len(current) + len(word) + 1 > max_chars and current:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        raise ValueError(
            f"{label} wraps to {len(lines)} lines (max {max_lines} "
            "fit the canvas); shorten it instead of rendering "
            "off-canvas text")
    rendered = []
    for line in lines:
        prefix = ""
        if base_fs is not None and avail_px is not None:
            if _text_units(line) * 18 > avail_px:
                raise ValueError(
                    f"{label} line too wide for the canvas even at "
                    f"the readable floor (fs18): {line[:60]!r}; "
                    "shorten it or use a wider canvas")
            fs = _fit_fs(line, base_fs, avail_px)
            if fs < base_fs:
                prefix = f"{{\\fs{fs}}}"
        rendered.append(prefix + _escape_ass(line))
    return "\\N".join(rendered)


def to_title_ass(
    title: str,
    *,
    subtitle: str = "",
    brand: str = "",
    duration: float = 3.0,
    width: int = 1080,
    height: int = 1920,
    font: str = "Arial",
) -> str:
    """Title card + optional lower-third brand, outside platform safe zones."""
    require_visible_text(title, "title text")
    if not isinstance(subtitle, str) or not isinstance(brand, str):
        raise ValueError("title subtitle/brand must be strings")
    if len(title) > 200 or len(subtitle) > 200 or len(brand) > 80:
        raise ValueError(
            "title/subtitle/brand too long (caps 200/200/80 chars)")
    font = _validate_font(font)
    _check_canvas(width, height)
    if width < 320 or height < 480:
        raise ValueError(
            f"to_title_ass needs a canvas of at least 320x480 "
            f"(got {width}x{height}); title margins/type would "
            "render off-canvas — use a larger canvas/preset")
    if isinstance(duration, bool) or not isinstance(duration, (int, float)):
        raise ValueError("title duration must be finite and within (0, 3600]")
    duration = finite_float(duration, field="title duration")
    if not 0 < duration <= 3600:
        raise ValueError("title duration must be finite and within (0, 3600]")
    duration = max(duration, 0.01)  # ASS centisecond floor
    title_y = int(height * 0.16)
    # Wrap long titles so they never overflow the canvas.
    words, lines_wrapped, current = title.upper().split(), [], ""
    if any(len(word) > 20 for word in words):
        raise ValueError(
            "title has a word longer than 20 chars that cannot wrap "
            "inside the canvas; shorten it")
    if any(len(word) > 32 for word in subtitle.split()) \
            or any(len(word) > 32 for word in brand.split()):
        raise ValueError(
            "subtitle/brand has a word longer than 32 chars that "
            "cannot wrap inside the canvas; shorten it")
    for word in words:
        if len(current) + len(word) + 1 > 20 and current:
            lines_wrapped.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines_wrapped.append(current)
    if len(lines_wrapped) > 6:
        raise ValueError(
            f"title wraps to {len(lines_wrapped)} lines (max 6 fit the "
            "canvas); shorten it instead of rendering off-canvas text")
    # Per-line shrink: a full 20-char line at the style fs84 models
    # 20*0.62*84 = 1042px, wider than the 960px the 60px margins
    # leave on a 1080 canvas (WrapStyle 2 never wraps it back).
    # Scale type with canvas height like the cover does: fixed
    # fs84/44/36 on a 1080-tall youtube canvas stacked a 6-line
    # title + 4-line subtitle over the brand and into the bottom
    # safe zone.
    _hs = min(1.0, height / 1920)
    base_title_fs = max(24, round(84 * _hs))
    subtitle_fs = max(16, round(44 * _hs))
    brand_fs = max(14, round(36 * _hs))
    title_fs = [_fit_fs(line, base_title_fs, width - 120)
                for line in lines_wrapped]
    for _line in lines_wrapped:
        if _text_units(_line) * 18 > width - 120:
            # _fit_fs floors at fs18: a 20xW line on 320 wide still
            # modelled 400px over the 200px usable -- refuse like
            # cover/subtitle/brand already do.
            raise ValueError(
                f"title line {_line[:60]!r} cannot fit a "
                f"{width}x{height} canvas even at the fs18 floor; "
                "shorten it or use a wider preset")
    title_text = "\\N".join(
        (f"{{\\fs{fs}}}" if fs < base_title_fs else "")
        + _escape_ass(line)
        for line, fs in zip(lines_wrapped, title_fs))
    # Subtitle sits BELOW the whole title block: a fixed +120 offset
    # overlapped titles wrapping to 2-6 lines. Sum each line's height
    # (fs x 1.2 line spacing) plus a gap.
    subtitle_y = title_y + sum(math.ceil(fs * 1.2) for fs in title_fs) + 24
    # Refuse a block that cannot fit above the brand/safe zone
    # instead of rendering overlapped text.
    # Invisible-only subtitle/brand (e.g. U+200B) used to emit an
    # empty Dialogue and reserve layout lines for nothing: treat
    # them as absent, event and block math alike.
    subtitle_visible = has_visible_text(subtitle)
    brand_visible = has_visible_text(brand)
    _sub_lines = 0
    if subtitle_visible:
        _cur = ""
        for _w in subtitle.split():
            if _cur and len(_cur) + 1 + len(_w) > 38:
                _sub_lines += 1
                _cur = _w
            else:
                _cur = f"{_cur} {_w}".strip()
        _sub_lines += 1 if _cur else 0
    _block_bottom = subtitle_y + _sub_lines * math.ceil(subtitle_fs * 1.2)
    # The brand wraps to up to 2 lines (44 chars, bottom-anchored):
    # reserving one line let a 2-line brand climb into the
    # subtitle block. Count its real wrapped lines.
    _brand_lines = 0
    if brand_visible:
        _cur = ""
        for _w in brand.upper().split():
            if _cur and len(_cur) + 1 + len(_w) > 44:
                _brand_lines += 1
                _cur = _w
            else:
                _cur = f"{_cur} {_w}".strip()
        _brand_lines += 1 if _cur else 0
        _brand_lines = min(_brand_lines, 2)
    _brand_top = height - max(int(height * 0.22) + 1,
                              int(430 * height / 1920)) \
        - _brand_lines * math.ceil(brand_fs * 1.2)
    # Require a real gap, not a 5px model fit: glyph metrics vary
    # by font/platform and a near-touch renders as overlap.
    if _block_bottom > _brand_top - 12:
        raise ValueError(
            f"title/subtitle block ends at {_block_bottom}px on a "
            f"{width}x{height} canvas, overlapping the brand/safe "
            f"zone starting at {_brand_top}px; shorten the title "
            "or subtitle for this preset")
    # Brand sits above the bottom-22% platform UI zone (MarginV
    # >= 423 at 1920 tall) but below the caption block (MarginV
    # 520, 64px type): at 460 the caption shadow/box touched the
    # brand line in a real render; 430 keeps a clear gap both ways.
    brand_margin_v = max(int(height * 0.22) + 1, int(430 * height / 1920))
    _title_start, _title_end = _ass_time_range(0, duration)
    lines = [
        "[Script Info]",
        "Title: ReelForge title",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Title,{font},{base_title_fs},&H0000D7FF,&H00FFFFFF,&H00000000,&HAA000000,"
        f"-1,0,0,0,100,100,0,0,1,5,2,8,60,60,{title_y},1",
        f"Style: Subtitle,{font},{subtitle_fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&HAA000000,"
        f"-1,0,0,0,100,100,0,0,1,3,1,8,60,60,{subtitle_y},1",
        f"Style: Brand,{font},{brand_fs},&H0000D7FF,&H00FFFFFF,&H00000000,&H88000000,"
        f"-1,0,0,0,100,100,0,0,1,2,1,2,60,60,{brand_margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 0,{_title_start},{_title_end},Title,,0,0,0,,"
        + title_text,
    ]
    if subtitle_visible:
        lines.append(
            f"Dialogue: 0,{_title_start},{_title_end},"
            "Subtitle,,0,0,0,," + _wrap_ass_lines(
                subtitle, max_chars=38, max_lines=4,
                label="title subtitle", base_fs=subtitle_fs,
                avail_px=width - 120)
        )
    if brand_visible:
        lines.append(
            f"Dialogue: 0,{_title_start},{_title_end},"
            "Brand,,0,0,0,," + _wrap_ass_lines(
                brand.upper(), max_chars=44, max_lines=2,
                label="title brand", base_fs=brand_fs,
                avail_px=width - 120)
        )
    return "\n".join(lines) + "\n"
