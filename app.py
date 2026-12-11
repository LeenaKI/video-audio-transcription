"""Local Streamlit video/audio converter and speech-to-text application."""
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import streamlit as st
from faster_whisper import WhisperModel

st.set_page_config(page_title="Video to Text", page_icon="🎙️", layout="centered")


def run_ffmpeg(*args):
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *map(str, args)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=1800,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace").strip()
                           or "FFmpeg could not process this file.")
    return result.stdout


def convert_video(data, suffix):
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / ("input" + suffix)
        source.write_bytes(data)
        mp3 = Path(temp) / "audio.mp3"
        mpeg = Path(temp) / "audio.mpeg"
        common = ["-y", "-i", source, "-map", "0:a:0", "-vn", "-sn", "-dn"]
        run_ffmpeg(*common, "-c:a", "libmp3lame", "-b:a", "192k", "-f", "mp3", mp3)
        run_ffmpeg(*common, "-c:a", "mp2", "-ar", "48000", "-b:a", "192k", "-f", "mpeg", mpeg)
        return {"MP3": mp3.read_bytes(), "MPEG": mpeg.read_bytes()}


def create_audio_preview(data, suffix):
    """Normalize browser-incompatible audio formats to playable MP3."""
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / ("input" + suffix)
        source.write_bytes(data)
        return run_ffmpeg("-i", source, "-map", "0:a:0", "-vn", "-sn", "-dn",
                          "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", "pipe:1")


def decode_audio(data, suffix):
    # Feed Whisper a NumPy waveform, never a filename or PyAV container.
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / ("input" + suffix)
        source.write_bytes(data)
        raw = run_ffmpeg("-i", source, "-map", "0:a:0", "-vn", "-sn", "-dn",
                         "-ac", "1", "-ar", "16000", "-c:a", "pcm_f32le",
                         "-f", "f32le", "pipe:1")
    wave = np.frombuffer(raw, dtype="<f4").astype(np.float32, copy=True)
    if wave.size == 0:
        raise ValueError("The file contains no decodable audio.")
    return wave


@st.cache_resource
def get_model():
    return WhisperModel("base", device="cpu", compute_type="int8")


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def safe_suffix(filename, allowed, fallback):
    suffix = Path(filename).suffix.lower()
    return suffix if suffix.lstrip(".") in allowed else fallback


VIDEO_TYPES = ["mp4", "mov", "mkv", "avi", "webm", "mpeg", "mpg", "m4v", "wmv"]
AUDIO_TYPES = ["mp3", "mpeg", "mpg", "mp2", "wav", "m4a", "aac", "flac", "ogg", "opus", "webm", "wma"]

st.title("🎙️ Video to Text")
st.caption("Convert videos to audio, then transcribe speech in its original language.")
if not shutil.which("ffmpeg"):
    st.error("FFmpeg is missing. On Ubuntu, install it with: sudo apt install ffmpeg")
    st.stop()

video_tab, audio_tab = st.tabs(["🎬 Video to Audio", "📝 Audio to Text"])

with video_tab:
    st.header("Video to audio")
    video = st.file_uploader("Choose a video", type=VIDEO_TYPES, key="video")
    converted = None
    if video:
        video_data = video.getvalue()
        video_key = fingerprint(video_data)
        if st.session_state.get("video_key") != video_key:
            st.session_state.pop("converted", None)
            st.session_state.video_key = video_key
        if st.button("Convert to MP3 and MPEG", type="primary"):
            st.session_state.pop("converted", None)
            try:
                with st.spinner("Extracting audio in both formats…"):
                    st.session_state.converted = convert_video(
                        video_data, safe_suffix(video.name, VIDEO_TYPES, ".mp4"))
            except Exception as exc:
                st.error(f"Conversion failed: {exc}")
        converted = st.session_state.get("converted")
        if converted:
            stem = Path(video.name).stem
            st.success("Both audio files are ready.")
            st.audio(converted["MP3"], format="audio/mpeg")
            left, right = st.columns(2)
            left.download_button("Download MP3", converted["MP3"], stem + ".mp3", "audio/mpeg")
            right.download_button("Download MPEG", converted["MPEG"], stem + ".mpeg", "video/mpeg")
            st.caption("MPEG contains MP2 audio in an MPEG program stream, with no video track.")
    else:
        st.session_state.pop("converted", None)
        st.session_state.pop("video_key", None)

with audio_tab:
    st.header("Audio to text")
    options = ["Upload audio"]
    if converted:
        options.extend(["Use converted MP3", "Use converted MPEG"])
    source = st.radio("Audio source", options, horizontal=True)
    data = None
    if source == "Upload audio":
        uploaded = st.file_uploader("Choose an audio file", type=AUDIO_TYPES, key="audio")
        if uploaded:
            data = uploaded.getvalue()
            filename = uploaded.name
    else:
        fmt = source.split()[-1]
        data = converted[fmt]
        filename = Path(video.name).stem + "." + fmt.lower()

    st.caption("Faster-Whisper base · CPU int8 · automatic language detection · VAD enabled")
    if data is not None:
        key = fingerprint(data)
        if st.session_state.get("transcript_key") != key:
            st.session_state.pop("transcript", None)
            st.session_state.pop("edited_transcript", None)
            st.session_state.pop("transcript_editor", None)
            st.session_state.transcript_key = key
        # Keep a browser-compatible player visible while editing the transcript.
        st.markdown("**Listen to audio**")
        try:
            if source.startswith("Use converted"):
                # Both converted files contain the same audio; MP3 plays in browsers.
                preview = converted["MP3"]
            elif Path(filename).suffix.lower() == ".mp3":
                preview = data
            else:
                if st.session_state.get("preview_key") != key:
                    st.session_state.pop("audio_preview", None)
                    st.session_state.pop("preview_key", None)
                    with st.spinner("Preparing audio playback…"):
                        st.session_state.audio_preview = create_audio_preview(
                            data, safe_suffix(filename, AUDIO_TYPES, ".audio"))
                    st.session_state.preview_key = key
                preview = st.session_state.audio_preview
            st.audio(preview, format="audio/mpeg")
            st.caption("Play, pause or seek through the audio while editing the transcript.")
        except Exception as exc:
            st.warning(f"Audio preview could not be prepared: {exc}. You can still try transcription.")

        if st.button("Transcribe audio", type="primary"):
            st.session_state.pop("transcript", None)
            st.session_state.pop("edited_transcript", None)
            st.session_state.pop("transcript_editor", None)
            try:
                with st.spinner("Preparing audio and model (first run downloads the model)…"):
                    waveform = decode_audio(data, safe_suffix(filename, AUDIO_TYPES, ".audio"))
                    model = get_model()
                with st.spinner("Transcribing speech…"):
                    segments, info = model.transcribe(
                        waveform, language=None, task="transcribe", vad_filter=True)
                    transcript = "\n".join(s.text.strip() for s in segments if s.text.strip())
                    st.session_state.transcript = (transcript, info.language)
                    st.session_state["edited_transcript"] = transcript
                    st.session_state["transcript_editor"] = transcript
            except Exception as exc:
                st.error(f"Transcription failed: {exc}")
                st.info("Check that the audio plays and that internet access is available for the first model download.")
        result = st.session_state.get("transcript")
        if result is not None:
            transcript, language = result
            st.success(f"Transcription complete · detected language: {language}")
            if transcript:
                st.caption("Edit punctuation, spelling, spacing or any text below. Save your edits before downloading.")
                with st.form("transcript_edit_form"):
                    edited = st.text_area("Edit transcript", height=300, key="transcript_editor")
                    if st.form_submit_button("Save edits"):
                        st.session_state["edited_transcript"] = edited
                        st.success("Edits saved.")
                st.download_button("Download TXT", st.session_state["edited_transcript"].encode("utf-8"),
                                   Path(filename).stem + ".txt", "text/plain; charset=utf-8")
            else:
                st.warning("No speech was detected. Try a clearer recording.")
    else:
        st.session_state.pop("transcript", None)
        st.session_state.pop("edited_transcript", None)
        st.session_state.pop("transcript_editor", None)
        st.session_state.pop("transcript_key", None)
        st.session_state.pop("preview_key", None)
        st.session_state.pop("audio_preview", None)
        st.info("Upload audio or convert a video first.")

st.divider()
st.caption("Files are processed locally on this machine. Temporary media files are removed after processing.")
