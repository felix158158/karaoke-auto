#!/usr/bin/env python3
"""
karaoke-auto — génère une vidéo karaoké à partir d'un lien YouTube
Usage : python karaoke.py "https://youtube.com/watch?v=..."
"""

import sys
import os
import subprocess
import shutil
import json
import re
import tempfile
from pathlib import Path


def check_dependencies():
    missing = []
    for tool in ["yt-dlp", "ffmpeg"]:
        if not shutil.which(tool):
            missing.append(tool)
    try:
        import demucs  # noqa
    except ImportError:
        missing.append("demucs (pip install demucs)")
    if missing:
        print("❌ Dépendances manquantes :")
        for m in missing:
            print(f"   - {m}")
        print("\nInstalle-les avec : pip install -r requirements.txt")
        sys.exit(1)


def sanitize_filename(name):
    return re.sub(r'[\\/*?:"<>|]', "_", name).strip()


def download_audio_and_info(url, workdir):
    print("⬇️  Téléchargement de l'audio YouTube...")
    info_file = workdir / "info.json"
    audio_file = workdir / "original.%(ext)s"

    subprocess.run([
        "yt-dlp",
        "--extract-audio",
        "--audio-format", "wav",
        "--audio-quality", "0",
        "--write-info-json",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs", "fr,en,fr-FR,en-US",
        "--sub-format", "vtt",
        "--convert-subs", "vtt",
        "-o", str(audio_file),
        "--output-na-placeholder", "",
        url
    ], check=True)

    # Renommer le fichier audio produit
    wav_files = list(workdir.glob("original.wav"))
    if not wav_files:
        raise FileNotFoundError("Le téléchargement audio a échoué.")
    audio_path = wav_files[0]

    # Lire les métadonnées
    info_files = list(workdir.glob("*.info.json"))
    title = "karaoke"
    if info_files:
        with open(info_files[0], encoding="utf-8") as f:
            info = json.load(f)
        title = sanitize_filename(info.get("title", "karaoke"))

    return audio_path, title


def separate_vocals(audio_path, workdir):
    print("🎵 Séparation voix / instrumental (Demucs, ~2-5 min)...")
    subprocess.run([
        "python", "-m", "demucs",
        "--two-stems", "vocals",
        "--out", str(workdir / "demucs_out"),
        str(audio_path)
    ], check=True)

    # Demucs place les fichiers dans demucs_out/htdemucs/original/
    stems_dir = workdir / "demucs_out" / "htdemucs" / "original"
    no_vocals = stems_dir / "no_vocals.wav"
    if not no_vocals.exists():
        raise FileNotFoundError(f"Fichier instrumental introuvable : {no_vocals}")
    return no_vocals


def find_subtitles(workdir):
    """Cherche les sous-titres téléchargés par yt-dlp."""
    for ext in ["fr.vtt", "en.vtt", "fr-FR.vtt", "en-US.vtt"]:
        matches = list(workdir.glob(f"*.{ext}"))
        if matches:
            print(f"📝 Sous-titres trouvés : {matches[0].name}")
            return matches[0]
    return None


def transcribe_with_whisper(audio_path, workdir):
    """Fallback : transcription locale avec Whisper si pas de sous-titres dispo."""
    print("🎤 Pas de sous-titres YouTube — transcription Whisper en cours...")
    try:
        import whisper
        model = whisper.load_model("base")
        result = model.transcribe(str(audio_path), word_timestamps=True)

        # Générer un fichier VTT basique
        vtt_path = workdir / "whisper.vtt"
        with open(vtt_path, "w", encoding="utf-8") as f:
            f.write("WEBVTT\n\n")
            for seg in result["segments"]:
                start = format_vtt_time(seg["start"])
                end = format_vtt_time(seg["end"])
                f.write(f"{start} --> {end}\n{seg['text'].strip()}\n\n")
        return vtt_path
    except ImportError:
        print("⚠️  Whisper non installé — vidéo sans paroles (instrumental uniquement)")
        return None


def format_vtt_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def vtt_to_ass(vtt_path, output_path):
    """Convertit VTT en ASS (format sous-titre avec style karaoké)."""
    with open(vtt_path, encoding="utf-8") as f:
        content = f.read()

    lines = content.splitlines()
    ass_events = []

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if "-->" in line:
            times = line.split("-->")
            start = vtt_to_ass_time(times[0].strip().split()[0])
            end = vtt_to_ass_time(times[1].strip().split()[0])
            i += 1
            text_lines = []
            while i < len(lines) and lines[i].strip():
                text = re.sub(r"<[^>]+>", "", lines[i].strip())  # retire les tags HTML
                if text and not text.startswith("NOTE"):
                    text_lines.append(text)
                i += 1
            if text_lines:
                text = " ".join(text_lines)
                ass_events.append(f"Dialogue: 0,{start},{end},Karaoke,,0,0,0,,{text}")
        i += 1

    ass_header = """\
[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,Arial,52,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,30,30,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(ass_header)
        f.write("\n".join(ass_events))


def vtt_to_ass_time(vtt_time):
    """00:01:23.456 → 0:01:23.46"""
    parts = vtt_time.replace(",", ".").split(":")
    if len(parts) == 3:
        h, m, s = parts
    else:
        h, m, s = "0", parts[0], parts[1]
    s_parts = s.split(".")
    sec = s_parts[0]
    cs = s_parts[1][:2] if len(s_parts) > 1 else "00"
    return f"{int(h)}:{m}:{sec}.{cs}"


def render_karaoke_video(instrumental_path, subtitles_path, output_path, title):
    print("🎬 Génération de la vidéo karaoké...")

    # Fond noir avec titre
    filter_complex = (
        "color=c=black:s=1280x720:r=25[bg];"
        f"[bg]drawtext=text='{title}':fontsize=28:fontcolor=gray:"
        "x=(w-text_w)/2:y=40:font=Arial[v]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(instrumental_path),
        "-filter_complex", filter_complex,
        "-map", "[v]",
        "-map", "0:a",
        "-shortest",
    ]

    if subtitles_path:
        # Incruste les sous-titres ASS directement dans la vidéo
        cmd = [
            "ffmpeg", "-y",
            "-i", str(instrumental_path),
            "-filter_complex",
            f"color=c=black:s=1280x720:r=25[bg];"
            f"[bg]ass={subtitles_path}[v]",
            "-map", "[v]",
            "-map", "0:a",
            "-shortest",
            "-c:v", "libx264",
            "-c:a", "aac",
            "-b:a", "192k",
            str(output_path)
        ]
    else:
        cmd += [
            "-c:v", "libx264",
            "-c:a", "aac",
            "-b:a", "192k",
            str(output_path)
        ]

    subprocess.run(cmd, check=True)


def main():
    if len(sys.argv) < 2:
        print("Usage : python karaoke.py \"<url_youtube>\"")
        sys.exit(1)

    url = sys.argv[1]
    check_dependencies()

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="karaoke_") as tmpdir:
        workdir = Path(tmpdir)

        # 1. Téléchargement
        audio_path, title = download_audio_and_info(url, workdir)
        print(f"✅ Titre : {title}")

        # 2. Séparation vocale
        instrumental = separate_vocals(audio_path, workdir)

        # 3. Sous-titres
        subs_vtt = find_subtitles(workdir)
        if not subs_vtt:
            subs_vtt = transcribe_with_whisper(audio_path, workdir)

        subs_ass = None
        if subs_vtt:
            subs_ass = workdir / "karaoke.ass"
            vtt_to_ass(subs_vtt, subs_ass)

        # 4. Rendu final
        output_file = output_dir / f"{title}-karaoke.mp4"
        render_karaoke_video(instrumental, subs_ass, output_file, title)

    print(f"\n🎤 Karaoké prêt : {output_file}")


if __name__ == "__main__":
    main()
