"""
Auto 文字起こしくん - 無音カットスクリプト
動画ファイルから無音部分を自動検出してカットする

使い方:
    python cut_silence.py input.mp4
    python cut_silence.py input.mp4 -o output.mp4
    python cut_silence.py input.mp4 --threshold 1.0          # 無音判定を1秒に変更
    python cut_silence.py input.mp4 --opening opening.mp4    # オープニング動画を先頭に結合
    python cut_silence.py input.mp4 --noise -30              # ノイズ閾値を変更

必要なもの:
    ffmpeg（パスが通っていること）
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def find_ffmpeg() -> tuple[str, str]:
    """ffmpeg/ffprobeのパスを検出"""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        print("エラー: ffmpegが見つかりません。インストールしてPATHを通してください。")
        print("  Windows: winget install Gyan.FFmpeg")
        print("  macOS:   brew install ffmpeg")
        print("  Linux:   sudo apt install ffmpeg")
        sys.exit(1)
    return ffmpeg, ffprobe


def detect_silence(
    input_path: Path, threshold_sec: float, noise_db: int, ffmpeg: str, ffprobe: str
) -> tuple[list[dict], float]:
    """ffmpegで無音区間を検出して返す"""
    cmd = [
        ffprobe, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json", str(input_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    total_duration = float(json.loads(result.stdout)["format"]["duration"])

    cmd = [
        ffmpeg, "-i", str(input_path),
        "-af", f"silencedetect=noise={noise_db}dB:d={threshold_sec}",
        "-f", "null", "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)

    silences = []
    current = {}
    for line in result.stderr.split("\n"):
        if "silence_start:" in line:
            start = float(line.split("silence_start:")[1].strip().split()[0])
            current = {"start": start}
        elif "silence_end:" in line:
            parts = line.split("silence_end:")[1].strip().split()
            end = float(parts[0])
            current["end"] = end
            silences.append(current)
            current = {}

    # 最後が無音のまま終わるケース
    if current and "start" in current and "end" not in current:
        current["end"] = total_duration
        silences.append(current)

    return silences, total_duration


def build_voice_segments(
    silences: list[dict], total_duration: float, padding: float = 0.05
) -> list[dict]:
    """無音区間の逆（=発話区間）を計算する"""
    segments = []
    prev_end = 0.0

    for s in silences:
        if s["start"] > prev_end:
            start = max(0, prev_end - padding)
            end = min(total_duration, s["start"] + padding)
            segments.append({"start": start, "end": end})
        prev_end = s["end"]

    # 最後の無音以降
    if prev_end < total_duration:
        start = max(0, prev_end - padding)
        segments.append({"start": start, "end": total_duration})

    return segments


def cut_and_concat(
    input_path: Path, segments: list[dict], output_path: Path, ffmpeg: str
) -> bool:
    """発話区間だけを切り出して結合"""
    if not segments:
        print("  発話区間が見つかりませんでした")
        return False

    filter_parts = []
    concat_inputs = []

    for i, seg in enumerate(segments):
        start = seg["start"]
        end = seg["end"]
        filter_parts.append(
            f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS[v{i}];"
            f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS[a{i}];"
        )
        concat_inputs.append(f"[v{i}][a{i}]")

    filter_complex = "".join(filter_parts)
    filter_complex += "".join(concat_inputs) + f"concat=n={len(segments)}:v=1:a=1[outv][outa]"

    cmd = [
        ffmpeg, "-y", "-i", str(input_path),
        "-filter_complex", filter_complex,
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        str(output_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return True


def prepend_opening(
    opening_path: Path, main_path: Path, final_path: Path, ffmpeg: str
):
    """オープニング動画を先頭に結合"""
    list_file = main_path.parent / "_concat_list.txt"
    list_file.write_text(
        f"file '{opening_path}'\nfile '{main_path}'\n",
        encoding="utf-8",
    )

    cmd = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(final_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    finally:
        list_file.unlink(missing_ok=True)


def process_file(
    input_path: Path,
    output_path: Path,
    threshold: float,
    noise_db: int,
    opening_path: Path | None,
    ffmpeg: str,
    ffprobe: str,
):
    """1ファイルを処理する"""
    print(f"\n{'='*50}")
    print(f"処理中: {input_path.name}")
    print(f"{'='*50}")

    # 無音検出
    print(f"  無音検出中（閾値: {threshold}秒 / ノイズ: {noise_db}dB）...")
    silences, total_duration = detect_silence(
        input_path, threshold, noise_db, ffmpeg, ffprobe
    )
    print(f"  無音区間: {len(silences)}箇所")

    # 発話区間の計算
    segments = build_voice_segments(silences, total_duration)
    print(f"  発話区間: {len(segments)}箇所")

    # カット前後の尺を表示
    voice_duration = sum(s["end"] - s["start"] for s in segments)
    cut_ratio = (1 - voice_duration / total_duration) * 100 if total_duration > 0 else 0
    print(f"  元の尺: {total_duration:.1f}秒 → カット後: {voice_duration:.1f}秒（{cut_ratio:.0f}%カット）")

    # 無音カット実行
    if opening_path:
        # オープニング結合がある場合は中間ファイルを作る
        cut_output = output_path.with_stem(output_path.stem + "_tmp")
    else:
        cut_output = output_path

    print("  無音カット中...")
    if not cut_and_concat(input_path, segments, cut_output, ffmpeg):
        return

    # オープニング結合
    if opening_path:
        print(f"  オープニング結合中: {opening_path.name}")
        prepend_opening(opening_path, cut_output, output_path, ffmpeg)
        cut_output.unlink()
        print(f"  完了: {output_path}")
    else:
        print(f"  完了: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Auto 文字起こしくん - 動画の無音カット＋オープニング結合"
    )
    parser.add_argument("input", help="動画ファイルのパス")
    parser.add_argument(
        "--output", "-o",
        help="出力ファイルのパス（省略時は <入力ファイル名>_cut.mp4）",
    )
    parser.add_argument(
        "--threshold", "-t", type=float, default=0.8,
        help="無音判定の閾値（秒）。デフォルト: 0.8",
    )
    parser.add_argument(
        "--noise", "-n", type=int, default=-35,
        help="無音判定のノイズ閾値（dB）。デフォルト: -35",
    )
    parser.add_argument(
        "--opening",
        help="先頭に結合するオープニング動画のパス",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"エラー: ファイルが見つかりません: {input_path}")
        sys.exit(1)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = input_path.with_stem(input_path.stem + "_cut").with_suffix(".mp4")

    opening_path = Path(args.opening) if args.opening else None
    if opening_path and not opening_path.exists():
        print(f"エラー: オープニング動画が見つかりません: {opening_path}")
        sys.exit(1)

    ffmpeg, ffprobe = find_ffmpeg()

    process_file(
        input_path, output_path, args.threshold, args.noise, opening_path,
        ffmpeg, ffprobe,
    )


if __name__ == "__main__":
    main()
