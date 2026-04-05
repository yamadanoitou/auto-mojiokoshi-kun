"""
Auto 文字起こしくん - 字幕生成スクリプト
動画/音声ファイルから日本語SRT字幕を自動生成する

使い方:
    python generate_subtitles.py video.mp4
    python generate_subtitles.py video.mp4 -o output.srt
    python generate_subtitles.py video.mp4 --model medium   # 軽量モデルで高速処理
    python generate_subtitles.py audio.wav --lang en         # 英語の文字起こし

対応形式: mp4, mov, mkv, mp3, wav, m4a など（ffmpegが対応する形式すべて）

必要なもの:
    pip install faster-whisper
    CUDA対応GPU推奨（CPUでも動作可能）
"""

import argparse
import sys
from pathlib import Path

from faster_whisper import WhisperModel


def format_timestamp(seconds: float) -> str:
    """秒数をSRT形式のタイムスタンプに変換"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def generate_srt(
    input_path: str,
    model_size: str = "large-v3",
    output_path: str | None = None,
    language: str = "ja",
    device: str = "auto",
) -> Path:
    """動画/音声ファイルからSRT字幕ファイルを生成"""
    input_file = Path(input_path)
    if not input_file.exists():
        print(f"エラー: ファイルが見つかりません: {input_file}")
        sys.exit(1)

    # 出力パスの決定（指定がなければ入力ファイルと同じ場所に .srt で出力）
    if output_path:
        srt_path = Path(output_path)
    else:
        srt_path = input_file.with_suffix(".srt")

    # デバイス自動判定
    if device == "auto":
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"

    compute_type = "float16" if device == "cuda" else "int8"

    print(f"モデル読み込み中: {model_size}（初回はダウンロードに数分かかります）")
    print(f"デバイス: {device} / 計算精度: {compute_type}")
    model = WhisperModel(model_size, device=device, compute_type=compute_type)

    print(f"文字起こし中: {input_file.name}")
    segments, info = model.transcribe(
        str(input_file),
        language=language,
        vad_filter=True,
        vad_parameters=dict(
            min_silence_duration_ms=500,
        ),
    )

    print(f"検出言語: {info.language}（確信度: {info.language_probability:.1%}）")

    # SRTファイル書き出し
    srt_lines = []
    for i, segment in enumerate(segments, start=1):
        start = format_timestamp(segment.start)
        end = format_timestamp(segment.end)
        text = segment.text.strip()
        srt_lines.append(f"{i}\n{start} --> {end}\n{text}\n")
        print(f"  [{start}] {text}")

    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    print(f"\n完了: {srt_path}")
    print(f"セグメント数: {len(srt_lines)}")
    return srt_path


def main():
    parser = argparse.ArgumentParser(
        description="Auto 文字起こしくん - 動画/音声ファイルからSRT字幕を自動生成"
    )
    parser.add_argument("input", help="動画または音声ファイルのパス")
    parser.add_argument(
        "--output", "-o",
        help="出力SRTファイルのパス（省略時は入力ファイルと同じ場所に .srt で出力）",
    )
    parser.add_argument(
        "--model", default="large-v3",
        help="Whisperモデルサイズ (tiny/base/small/medium/large-v3)。デフォルト: large-v3",
    )
    parser.add_argument(
        "--lang", default="ja",
        help="文字起こし言語コード。デフォルト: ja（日本語）",
    )
    parser.add_argument(
        "--device", default="auto", choices=["auto", "cuda", "cpu"],
        help="実行デバイス。デフォルト: auto（GPU自動検出）",
    )
    args = parser.parse_args()

    generate_srt(
        args.input,
        model_size=args.model,
        output_path=args.output,
        language=args.lang,
        device=args.device,
    )


if __name__ == "__main__":
    main()
