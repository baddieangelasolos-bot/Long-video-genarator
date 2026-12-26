#!/usr/bin/env python3
"""End screen (23 Dec 2026): adds the player's end screen clip AFTER the finished, music-timed video.
The Drive folder 'End screen' (next to 'resources') has one subfolder per player: Ronaldo, Neymar, Messi, Lamine Yamal and
'Default or other player'. The video's player (identify stage) picks the subfolder; its newest video clip is downloaded,
converted to the video's own format (1920x1080, template fps, same encoder settings, AAC 44.1 kHz stereo; silent audio if the
clip has none) and joined to the end of the final video without touching it (stream copy). The music keeps its own length: the
end screen is outside the music time, so the final file is longer than the music by the clip's length.
Never raises for a missing end screen: apply() returns a short text (skipped, why) or the result; real errors raise."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
VID_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".mpg", ".mpeg")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def pick_folder(player: str, folders: dict) -> tuple[str | None, str]:
    """(folder name, reason). A player folder matches when a name part (3+ letters) of the folder is a name part of the
    player ('Lamine Yamal' matches 'Yamal' and 'Lamine Yamal'); the folder with most matching parts wins. Otherwise the
    folder whose name holds 'default'. (None, reason) when nothing fits."""
    ptoks = set(norm(player).split())
    best, score = None, 0
    default = None
    for name in folders:
        toks = [t for t in norm(name).split() if len(t) >= 3]
        if "default" in toks:
            default = name
            continue
        hit = len([t for t in toks if t in ptoks])
        if hit > score:
            best, score = name, hit
    if best:
        return best, f"player '{player}' matches folder '{best}'"
    if default:
        return default, f"player '{player}' has no folder of its own, using '{default}'"
    return None, f"no folder for player '{player}' and no 'Default or other player' folder"


def pick_clip(files: list) -> dict | None:
    vids = [f for f in files or [] if int(f.get("size") or 0) > 0
            and (str(f.get("mime", "")).startswith("video/") or str(f.get("name", "")).lower().endswith(VID_EXT))]
    return max(vids, key=lambda f: f.get("modified", 0)) if vids else None


def run(cmd: list[str], what: str) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{what} failed: {r.stderr.strip()[-400:]}")
    return r.stdout


def probe(path: str) -> dict:
    j = json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path], "ffprobe"))
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    if not v:
        raise RuntimeError(f"{os.path.basename(path)} has no video stream")
    n, d = v["r_frame_rate"].split("/")
    return {"w": int(v["width"]), "h": int(v["height"]), "fps": float(n) / float(d or 1), "audio": a is not None,
            "dur": float(j["format"]["duration"])}


def video_stream(path: str) -> dict:
    """Time base (ticks per second), length and frame count of the VIDEO stream alone (the file length also counts the audio)."""
    j = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=time_base,duration,nb_read_packets", "-of", "json", path], "ffprobe"))
    v = j["streams"][0]
    return {"timescale": int(v["time_base"].split("/")[1]), "dur": float(v["duration"]), "frames": int(v["nb_read_packets"])}


def encode_clip(clip: str, out: str, spec: dict, timescale: int) -> None:
    """The clip in the exact format of the final video (fits inside the frame, nothing is cropped). `timescale` is the final
    video's video time base: a stream-copy join does not convert time bases, and the renderer's files use 1/90000 (from its
    MPEG-TS segments) while ffmpeg's default for MP4 is 1/15360. With the default, every end screen frame got a timestamp a few
    microseconds after the one before: the sound played but the picture never showed (runs of 24 and 25 Dec 2026)."""
    W, H, fps = spec["canvas"]["width"], spec["canvas"]["height"], int(spec["fps"])
    v, a = spec["video"], spec["audio"]
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,"
          f"setsar=1,fps={fps},format={v['pix_fmt']}")
    has_audio = probe(clip)["audio"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", clip]
    if not has_audio:
        cmd += ["-f", "lavfi", "-i", f"anullsrc=r={a['sample_rate']}:cl={'stereo' if a['channels'] == 2 else 'mono'}"]
    cmd += ["-map", "0:v:0", "-map", "0:a:0" if has_audio else "1:a:0", "-vf", vf,
            "-c:v", v["codec"], "-preset", v["preset"], "-crf", str(v["crf"]), "-profile:v", v["profile"], "-pix_fmt", v["pix_fmt"],
            "-r", str(fps), "-g", str(fps * 2), "-keyint_min", str(fps), "-sc_threshold", "0",
            "-video_track_timescale", str(timescale),
            "-c:a", a["codec"], "-b:a", a["bitrate"], "-ar", str(a["sample_rate"]), "-ac", str(a["channels"]), "-shortest",
            "-movflags", spec["movflags"], out]
    run(cmd, "converting the end screen")


def append_clip(final: str, clip: str, spec: dict, workdir: str) -> dict:
    """Join `clip` after `final` (in place). Returns {'music_video_s', 'end_screen_s', 'total_s'}."""
    wd = Path(workdir)
    wd.mkdir(parents=True, exist_ok=True)
    before, before_v = probe(final), video_stream(final)
    enc, joined, listing = str(wd / "end_screen_fmt.mp4"), str(wd / "with_end_screen.mp4"), wd / "end_screen_concat.txt"
    encode_clip(clip, enc, spec, before_v["timescale"])
    add, add_v = probe(enc), video_stream(enc)
    listing.write_text(f"file '{Path(final).resolve().as_posix()}'\nfile '{Path(enc).resolve().as_posix()}'\n", encoding="utf-8")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-c", "copy", "-movflags", spec["movflags"], joined], "joining the end screen")
    after, after_v = probe(joined), video_stream(joined)
    want = before["dur"] + add["dur"]
    if (after["w"], after["h"]) != (before["w"], before["h"]) or abs(after["fps"] - before["fps"]) > 0.01 \
            or abs(after["dur"] - want) > 0.35 or not after["audio"] \
            or abs(after_v["dur"] - (before_v["dur"] + add_v["dur"])) > 0.1 or after_v["frames"] != before_v["frames"] + add_v["frames"]:
        raise RuntimeError(f"end screen join check failed: {after} picture {after_v} vs video {before} {before_v} + clip {add_v}")
    os.replace(joined, final)
    return {"music_video_s": round(before["dur"], 2), "end_screen_s": round(add["dur"], 2), "total_s": round(after["dur"], 2)}


def download(f: dict, dest: str, tries: int = 4) -> None:
    import gdown
    size = int(f["size"])
    for a in range(1, tries + 1):
        if os.path.exists(dest):
            os.remove(dest)
        try:
            gdown.download(id=f["id"], output=dest, quiet=True, resume=False)
        except Exception as e:  # noqa: BLE001
            print(f"[end_screen] download attempt {a}: {type(e).__name__} {str(e)[:140]}", flush=True)
        if os.path.exists(dest) and os.path.getsize(dest) == size:
            return
        time.sleep(10 * a)
    raise RuntimeError(f"could not download the end screen '{f.get('name')}' ({size} bytes). Run shareResourceFolders once in Apps Script "
                       "so the End screen folder is viewable by link.")


def apply(final: str, player: str, template: str, workdir: str, listing: dict | None = None) -> str:
    """Add the end screen to `final`. Returns a one-line report; 'skipped: ...' when no end screen is set up."""
    if listing is None:
        import drive_export as DE
        r = DE.call("list_sources")
        if "endscreen" not in r:
            return "skipped: Apps Script has no end screen support yet (run the workflow 'Deploy to Google Apps Script' so apps-script/Code.gs reaches the project)"
        listing = r["endscreen"]
    if not listing:
        return "skipped: no 'End screen' folder found next to 'resources' in Drive"
    folder, why = pick_folder(player, listing)
    if not folder:
        return "skipped: " + why
    clip = pick_clip(listing[folder])
    if not clip:
        return f"skipped: folder '{folder}' has no video clip ({why})"
    spec = json.load(open(template))["render_spec"]
    dest = os.path.join(workdir, "end_screen_src" + (os.path.splitext(clip["name"])[1].lower() or ".mp4"))
    os.makedirs(workdir, exist_ok=True)
    download(clip, dest)
    res = append_clip(final, dest, spec, workdir)
    return (f"added '{clip['name']}' from folder '{folder}' ({why}): music video {res['music_video_s']} s + end screen "
            f"{res['end_screen_s']} s = {res['total_s']} s")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Add the end screen to a finished video.")
    ap.add_argument("--video", required=True)
    ap.add_argument("--player", default="")
    ap.add_argument("--template", required=True)
    ap.add_argument("--work", default="/tmp/end_screen")
    ap.add_argument("--listing-json", help="use this end screen listing instead of asking Apps Script")
    a = ap.parse_args()
    print(apply(a.video, a.player, a.template, a.work, json.load(open(a.listing_json)) if a.listing_json else None))
