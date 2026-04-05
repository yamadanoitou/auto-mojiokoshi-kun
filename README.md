# Auto 文字起こしくん

動画/音声ファイルの文字起こし＆無音カットを自動化するCLIツール集。

YouTubeの動画制作で毎回やる「文字起こし」と「無音カット」を自動化したくて作った。

## できること

### 1. 文字起こし（SRT字幕生成）

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) を使って動画/音声ファイルから SRT 字幕ファイルを自動生成する。

```bash
python generate_subtitles.py video.mp4
python generate_subtitles.py video.mp4 -o subtitles.srt
python generate_subtitles.py video.mp4 --model medium   # 軽量モデルで高速処理
python generate_subtitles.py audio.wav --lang en         # 英語の文字起こし
```

| オプション | 説明 | デフォルト |
|-----------|------|-----------|
| `--output`, `-o` | 出力SRTファイルのパス | 入力ファイルと同じ場所に `.srt` |
| `--model` | Whisperモデルサイズ (`tiny`/`base`/`small`/`medium`/`large-v3`) | `large-v3` |
| `--lang` | 文字起こし言語コード | `ja` |
| `--device` | 実行デバイス (`auto`/`cuda`/`cpu`) | `auto` |

### 2. 無音カット

ffmpeg で動画の無音部分を自動検出してカット。オープニング動画の結合もできる。

```bash
python cut_silence.py input.mp4
python cut_silence.py input.mp4 -o output.mp4
python cut_silence.py input.mp4 --threshold 1.0          # 無音判定を1秒に変更
python cut_silence.py input.mp4 --opening opening.mp4    # オープニング動画を先頭に結合
```

| オプション | 説明 | デフォルト |
|-----------|------|-----------|
| `--output`, `-o` | 出力ファイルのパス | `<入力ファイル名>_cut.mp4` |
| `--threshold`, `-t` | 無音判定の閾値（秒） | `0.8` |
| `--noise`, `-n` | ノイズ閾値（dB） | `-35` |
| `--opening` | 先頭に結合するオープニング動画のパス | なし |

## セットアップ

### 必要なもの

- Python 3.10+
- ffmpeg（無音カットで使用）
- CUDA対応GPU（推奨。CPUでも動作するが遅い）

### インストール

```bash
git clone https://github.com/yamadanoitou/auto-mojiokoshi-kun.git
cd auto-mojiokoshi-kun
pip install -r requirements.txt
```

ffmpeg のインストール:
```bash
# Windows
winget install Gyan.FFmpeg

# macOS
brew install ffmpeg

# Linux
sudo apt install ffmpeg
```

## 対応フォーマット

mp4, mov, mkv, avi, webm, wav, mp3, m4a, aac, flac など（ffmpegが対応する形式すべて）

## License

MIT
