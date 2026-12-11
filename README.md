# Video to Text
Convert videos to MP3 and audio-only MPEG, or transcribe uploaded audio to TXT.
No programming needed after installation.

## One-time setup
Recommended: Ubuntu 24.04 LTS with Python 3.12 (Python 3.10–3.12 recommended).
Open Terminal in this extracted folder (right-click the folder and choose Open in Terminal).
Run each line:

```bash
sudo apt update
sudo apt install -y ffmpeg python3 python3-venv
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Start the app
From the project folder:

```bash
. .venv/bin/activate
python -m streamlit run app.py --server.address 127.0.0.1
```

Open http://localhost:8501 in your browser. Leave Terminal running while using the app.
To stop it, press Ctrl+C. To start again, repeat only the two start commands.

## Using the application
1. Open the **Video to Audio** tab and upload a video.
2. Click Convert to MP3 and MPEG. Preview the MP3 and download either or both.
3. Switch to the **Audio to Text** tab and choose an uploaded audio file or the converted MP3/MPEG.
4. Use the audio player to listen, pause, or seek while editing. Click Transcribe audio. Review and edit the transcript, click Save edits, and download the UTF-8 TXT.
   The first transcription downloads the base model; subsequent runs reuse it.
   An internet connection is needed for installation and the initial model download.

Audio is MP3 or MP2 in an audio-only MPEG program stream (not raw MP2).
Transcription is local, uses CPU int8 Faster-Whisper base with VAD, and
automatically detects and preserves the spoken language rather than translating.
FFmpeg decodes to mono 16 kHz float32 directly, bypassing Whisper's PyAV audio decoder
and the metadata_errors failure. PyAV remains a library dependency of Faster-Whisper.

## Troubleshooting
- FFmpeg missing: run `sudo apt install ffmpeg`.
- No audio stream: choose a video containing audio.
- Model download error: check your internet connection and retry.
- Upload over 200 MB: Streamlit's default limit is 200 MB per file. For larger files,
  append `--server.maxUploadSize 500` to the run command. Large files also use more RAM.
- Slow transcription: CPU performance varies with recording length and hardware.
- If localhost:8501 is occupied, append `--server.port 8502` and open the new port.

The app stores current uploads and results in browser-session memory on the local server.
Temporary disk files are automatically deleted after each operation. Download your
results before closing the session; the app is not a permanent media archive.
