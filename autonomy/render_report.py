#!/usr/bin/env python3
"""Report on the finished video (27 Dec 2026). Read-only: it never changes the video and a fault here never stops a run.
Tools: MediaInfo (full technical report), FFmpeg blackdetect and freezedetect (music part only, the end screen may be still),
PySceneDetect (cuts, and shots so short that they look like a flash or a ghost frame).
By hand: python autonomy/render_report.py video.mp4 --music-seconds 147.5"""
import json
import os
import re
import shutil
import subprocess
import tempfile

FLASH_S = 0.2          # a shot shorter than this is listed
BLACK_S = 1.5          # black longer than this is a warning
FREEZE_S = 3           # a picture that stands still longer than this is a warning
GAP_S = 0.5            # picture shorter than the sound by more than this is a warning


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=1800, check=True)


def seconds(path, stream):
    out = run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "stream=duration", "-of", "csv=p=0", path]).stdout.strip()
    return float(out.split()[0]) if out and out != "N/A" else 0.0


def short_shots(proxy):
    from scenedetect import ContentDetector, detect
    scenes = detect(proxy, ContentDetector(min_scene_len=1))
    return len(scenes), [round(a.get_seconds(), 2) for a, b in scenes if b.get_seconds() - a.get_seconds() < FLASH_S]


def outside_effects(times, effects):
    """A transition effect's flash is meant: drop 'very short shots' that lie on a cut that carries an effect."""
    try:
        with open(effects) as f:
            cuts = [c["at_s"] for c in json.load(f)["cuts"]]
    except (OSError, TypeError, ValueError, KeyError):
        return times
    return [t for t in times if all(abs(t - c) > 1.0 for c in cuts)]


def check(video, music_s, outdir, effects=None):
    """Returns {'summary': one line, 'warnings': [...], ...} and writes render_report.json (and mediainfo.txt) to outdir."""
    os.makedirs(outdir, exist_ok=True)
    rep = {"warnings": []}
    if shutil.which("mediainfo"):
        with open(os.path.join(outdir, "mediainfo.txt"), "w") as f:
            f.write(run(["mediainfo", video]).stdout)
    picture, sound = seconds(video, "v:0"), seconds(video, "a:0")
    rep.update(picture_s=round(picture, 2), sound_s=round(sound, 2))
    if sound - picture > GAP_S:
        rep["warnings"].append(f"the picture is {sound - picture:.1f} s shorter than the sound")
    with tempfile.TemporaryDirectory() as td:
        proxy = os.path.join(td, "proxy.mp4")
        log = run(["ffmpeg", "-hide_banner", "-nostats", "-y", "-t", f"{music_s:.2f}", "-i", video, "-an", "-vf",
                   f"scale=320:-2,blackdetect=d={BLACK_S}:pix_th=0.08,freezedetect=n=-60dB:d={FREEZE_S}",
                   "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", proxy]).stderr
        for start, length in re.findall(r"black_start:([\d.]+).*?black_duration:([\d.]+)", log):
            rep["warnings"].append(f"black picture for {float(length):.1f} s at {float(start):.1f} s")
        for start in re.findall(r"freeze_start: ([\d.]+)", log):
            rep["warnings"].append(f"picture stands still for over {FREEZE_S} s at {float(start):.1f} s")
        try:
            rep["shots"], rep["very_short_shots_at"] = short_shots(proxy)
            rep["very_short_shots_at"] = outside_effects(rep["very_short_shots_at"], effects)
        except Exception as e:                               # noqa: BLE001 - the tool is optional
            rep["shots"], rep["very_short_shots_at"] = None, []
            rep["cut_check"] = f"not run: {type(e).__name__}: {e}"[:160]
    brief = f"picture {rep['picture_s']} s, sound {rep['sound_s']} s"
    if rep["shots"] is not None:
        flashes = rep["very_short_shots_at"]
        brief += f", {rep['shots']} cuts seen, very short shots: " + (f"{len(flashes)} (at {', '.join(map(str, flashes[:8]))} s)" if flashes else "none")
    rep["summary"] = brief + "; " + ("problems: " + "; ".join(rep["warnings"]) if rep["warnings"] else "no black or frozen picture")
    with open(os.path.join(outdir, "render_report.json"), "w") as f:
        json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Read-only report on a rendered video")
    ap.add_argument("video")
    ap.add_argument("--music-seconds", type=float, default=0)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    print(json.dumps(check(a.video, a.music_seconds or seconds(a.video, "v:0"), a.out), indent=1))
