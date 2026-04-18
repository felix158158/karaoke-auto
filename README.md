# karaoke-auto 🎤

Génère une vidéo karaoké à partir de n'importe quel lien YouTube.  
Fonctionne entièrement en local — aucun serveur, aucun compte, gratuit.

## Ce que ça fait

1. Télécharge l'audio depuis YouTube (yt-dlp)
2. Sépare la voix de l'instrumental (Demucs)
3. Récupère les paroles synchronisées (sous-titres YouTube ou Whisper en fallback)
4. Génère une vidéo MP4 karaoké avec paroles incrustées (ffmpeg)

## Prérequis

- Python 3.9+
- ffmpeg installé sur le système

### Installer ffmpeg

**macOS :**
```bash
brew install ffmpeg
```

**Ubuntu/Debian :**
```bash
sudo apt install ffmpeg
```

**Windows :**  
Télécharger sur https://ffmpeg.org/download.html et ajouter au PATH.

## Installation

```bash
git clone https://github.com/TON_PSEUDO/karaoke-auto.git
cd karaoke-auto
pip install -r requirements.txt
```

⚠️ La première fois, ça télécharge les modèles Demucs (~300 Mo) et Whisper (~150 Mo). C'est normal.

## Utilisation

```bash
python karaoke.py "https://www.youtube.com/watch?v=..."
```

La vidéo karaoké est générée dans le dossier `output/`.

## Notes

- La séparation vocale prend 2 à 5 minutes selon ta machine
- Si YouTube fournit des sous-titres automatiques, ils sont utilisés (plus rapide)
- Sinon, Whisper transcrit l'audio localement
- GPU recommandé pour Demucs et Whisper (mais ça marche sans)

## Stack

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — téléchargement YouTube
- [Demucs](https://github.com/facebookresearch/demucs) — séparation source audio (Meta)
- [Whisper](https://github.com/openai/whisper) — transcription audio (OpenAI)
- [ffmpeg](https://ffmpeg.org/) — rendu vidéo

## Licence

MIT
