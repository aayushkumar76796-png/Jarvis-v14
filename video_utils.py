"""🎬 Video Studio (free): trim, merge, speed, subtitles (auto or .srt), music, 1080p export - FFmpeg does all the work.
FFmpeg comes from the server (packages.txt) or from the imageio-ffmpeg package. MoviePy is not needed (it only wraps FFmpeg).
Online servers are small: keep clips short (a few minutes). A brand-new video from a text prompt needs a paid video API (Veo / Runway / Replicate)."""
import os
import re
import shutil
import subprocess
import tempfile

import streamlit as st

V1080 = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart"]


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _run(args, cwd=None, timeout=1200):
    ff = ffmpeg()
    if not ff:
        raise RuntimeError("FFmpeg is not installed. Add `ffmpeg` to packages.txt (Streamlit) or run: sudo apt install ffmpeg")
    p = subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError((p.stderr or "ffmpeg failed").strip().splitlines()[-1][:200])
    return True


def _info(path):
    p = subprocess.run([ffmpeg() or "ffmpeg", "-hide_banner", "-i", path], capture_output=True, text=True)
    t = p.stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", t)
    return {"seconds": int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0, "audio": "Audio:" in t, "video": "Video:" in t}


def has_filter(name):
    p = subprocess.run([ffmpeg() or "ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return bool(re.search(rf"\b{name}\b", p.stdout))


def _ts(v):
    return f"{float(v):.3f}"


def trim(src, dst, start, end, hd=False):
    _run(["-ss", _ts(start), "-to", _ts(end), "-i", src] + (["-vf", V1080] if hd else []) + ENC + [dst])


def export_1080(src, dst):
    _run(["-i", src, "-vf", V1080, *ENC, dst])


def speed(src, dst, factor):
    f = max(0.25, min(8.0, float(factor)))
    chain, x = [], f
    while x > 2.0:
        chain.append("atempo=2.0"); x /= 2.0
    while x < 0.5:
        chain.append("atempo=0.5"); x /= 0.5
    chain.append(f"atempo={x:.4f}")
    if _info(src)["audio"]:
        _run(["-i", src, "-filter_complex", f"[0:v]setpts=PTS/{f:.4f}[v];[0:a]{','.join(chain)}[a]", "-map", "[v]", "-map", "[a]", *ENC, dst])
    else:
        _run(["-i", src, "-vf", f"setpts=PTS/{f:.4f}", *ENC, dst])


def merge(srcs, dst):
    """Joins clips of any size / format: each is normalised to 1080p, 30 fps, stereo audio (silence is added when a clip has none)."""
    tmp = tempfile.mkdtemp()
    parts = []
    for i, s in enumerate(srcs):
        p = os.path.join(tmp, f"p{i}.mp4")
        if _info(s)["audio"]:
            _run(["-i", s, "-vf", V1080, *ENC, p])
        else:
            _run(["-i", s, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest", "-vf", V1080, *ENC, p])
        parts.append(p)
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    _run(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dst])
    shutil.rmtree(tmp, ignore_errors=True)


def add_music(src, music, dst, volume=0.25, replace=False):
    if replace or not _info(src)["audio"]:
        _run(["-i", src, "-i", music, "-map", "0:v", "-map", "1:a", "-shortest", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", dst])
    else:
        _run(["-i", src, "-stream_loop", "-1", "-i", music, "-filter_complex", f"[1:a]volume={float(volume):.2f}[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=2[a]",
              "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", dst])


def srt_from_segments(segs):
    def t(x):
        h, r = divmod(float(x), 3600); m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", ",")
    return "".join(f"{i}\n{t(s['start'])} --> {t(s['end'])}\n{str(s['text']).strip()}\n\n" for i, s in enumerate(segs, 1) if str(s.get("text", "")).strip())


def transcribe(client, src):
    """Speech -> subtitle segments with Whisper (Groq). Audio is shrunk first so long videos fit the upload limit."""
    tmp = os.path.join(tempfile.mkdtemp(), "a.mp3")
    _run(["-i", src, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", tmp])
    with open(tmp, "rb") as f:
        r = client.audio.transcriptions.create(model="whisper-large-v3-turbo", file=("a.mp3", f.read()), response_format="verbose_json")
    segs = getattr(r, "segments", None) or (r.get("segments") if isinstance(r, dict) else [])
    return [{"start": s["start"] if isinstance(s, dict) else s.start, "end": s["end"] if isinstance(s, dict) else s.end, "text": s["text"] if isinstance(s, dict) else s.text} for s in segs]


def burn_subtitles(src, srt_text, dst, size=22):
    if not has_filter("subtitles"):
        raise RuntimeError("This FFmpeg has no subtitle engine. Add `ffmpeg` to packages.txt (Streamlit) or install FFmpeg with libass.")
    tmp = tempfile.mkdtemp()
    open(os.path.join(tmp, "s.srt"), "w", encoding="utf-8").write(srt_text)
    shutil.copy(src, os.path.join(tmp, "in.mp4"))
    _run(["-i", "in.mp4", "-vf", f"subtitles=s.srt:force_style='FontSize={int(size)},Outline=2,Shadow=0,MarginV=40'", *ENC, os.path.abspath(dst)], cwd=tmp)
    shutil.rmtree(tmp, ignore_errors=True)


# ----------------------------------------------------------------- page
def _up(file, d, name=None):
    p = os.path.join(d, name or re.sub(r"[^\w.\-]", "_", file.name))
    open(p, "wb").write(file.getvalue())
    return p


def _show(path, label):
    data = open(path, "rb").read()
    st.video(data)
    st.download_button(f"⬇️ Download {label} ({len(data) // 1048576 or 1} MB)", data, f"jarvis_{label}.mp4", "video/mp4", key=f"vdl_{label}_{len(data)}", use_container_width=True)


def render_video_page(client=None):
    st.subheader("🎬 Video Studio")
    if not ffmpeg():
        st.error("FFmpeg is not installed on this server. Streamlit: add a file `packages.txt` containing the word `ffmpeg` and reboot. Oracle: `sudo apt install ffmpeg`.")
        return
    st.caption("Free, runs on this server. Keep clips short (a few minutes) - online servers are small. 1080p export = 1920×1080, 30 fps.")
    d = tempfile.mkdtemp()
    t_trim, t_merge, t_speed, t_sub, t_music, t_hd = st.tabs(["✂️ Trim", "🔗 Merge", "⏩ Speed", "💬 Subtitles", "🎵 Music", "📤 1080p"])
    with t_trim:
        f = st.file_uploader("Video", type=["mp4", "mov", "mkv", "webm", "avi"], key="vt_f")
        if f:
            p = _up(f, d); sec = _info(p)["seconds"] or 60.0
            a, b = st.slider("Keep from … to (seconds)", 0.0, float(sec), (0.0, float(sec)), 0.5, key="vt_r")
            if st.button("✂️ Trim", key="vt_go", type="primary"):
                with st.spinner("Trimming…"):
                    try:
                        trim(p, os.path.join(d, "o.mp4"), a, b, st.checkbox("Also export 1080p", key="vt_hd"))
                        _show(os.path.join(d, "o.mp4"), "trimmed")
                    except Exception as e:
                        st.error(str(e))
    with t_merge:
        fs = st.file_uploader("Pick 2 or more clips (in the order you want)", type=["mp4", "mov", "mkv", "webm", "avi"], accept_multiple_files=True, key="vm_f")
        if fs and len(fs) >= 2 and st.button("🔗 Merge", key="vm_go", type="primary"):
            with st.spinner("Merging (each clip is converted to 1080p)…"):
                try:
                    merge([_up(x, d, f"{i}_{x.name}") for i, x in enumerate(fs)], os.path.join(d, "m.mp4"))
                    _show(os.path.join(d, "m.mp4"), "merged")
                except Exception as e:
                    st.error(str(e))
    with t_speed:
        f = st.file_uploader("Video", type=["mp4", "mov", "mkv", "webm", "avi"], key="vs_f")
        fac = st.select_slider("Speed", [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 8.0], value=2.0, key="vs_x")
        if f and st.button("⏩ Change speed", key="vs_go", type="primary"):
            with st.spinner("Working…"):
                try:
                    speed(_up(f, d), os.path.join(d, "s.mp4"), fac)
                    _show(os.path.join(d, "s.mp4"), f"{fac}x")
                except Exception as e:
                    st.error(str(e))
    with t_sub:
        f = st.file_uploader("Video", type=["mp4", "mov", "mkv", "webm", "avi"], key="vb_f")
        srt = st.file_uploader("Optional: your own .srt subtitle file", type=["srt"], key="vb_s")
        size = st.slider("Text size", 14, 40, 22, key="vb_z")
        if f and st.button("💬 Add subtitles", key="vb_go", type="primary"):
            with st.spinner("Listening and writing subtitles…" if not srt else "Burning subtitles…"):
                try:
                    p = _up(f, d)
                    text = srt.getvalue().decode("utf-8", "ignore") if srt else srt_from_segments(transcribe(client, p))
                    if not text.strip():
                        raise RuntimeError("No speech found to subtitle.")
                    burn_subtitles(p, text, os.path.join(d, "sub.mp4"), size)
                    _show(os.path.join(d, "sub.mp4"), "subtitled")
                    st.download_button("⬇️ Download the .srt", text.encode("utf-8"), "subtitles.srt", "text/plain", key="vb_srt")
                except Exception as e:
                    st.error(str(e))
    with t_music:
        f = st.file_uploader("Video", type=["mp4", "mov", "mkv", "webm", "avi"], key="vu_f")
        m = st.file_uploader("Music (mp3 / wav / m4a - use music you have the right to use)", type=["mp3", "wav", "m4a", "aac", "ogg"], key="vu_m")
        vol = st.slider("Music volume (under the original sound)", 0.05, 1.0, 0.25, 0.05, key="vu_v")
        rep = st.checkbox("Replace the original sound with the music", key="vu_r")
        if f and m and st.button("🎵 Add music", key="vu_go", type="primary"):
            with st.spinner("Mixing…"):
                try:
                    add_music(_up(f, d), _up(m, d), os.path.join(d, "mu.mp4"), vol, rep)
                    _show(os.path.join(d, "mu.mp4"), "with_music")
                except Exception as e:
                    st.error(str(e))
    with t_hd:
        f = st.file_uploader("Video", type=["mp4", "mov", "mkv", "webm", "avi"], key="vh_f")
        if f and st.button("📤 Export 1080p", key="vh_go", type="primary"):
            with st.spinner("Exporting…"):
                try:
                    export_1080(_up(f, d), os.path.join(d, "hd.mp4"))
                    _show(os.path.join(d, "hd.mp4"), "1080p")
                except Exception as e:
                    st.error(str(e))
