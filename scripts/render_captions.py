"""将飞影词级时间戳对齐到原稿，在源视频原始画幅内渲染字幕。"""
import argparse
import difflib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

parser = argparse.ArgumentParser(description=__doc__)
for name in ("video", "script", "transcription", "output"):
    parser.add_argument(name, type=Path)
args = parser.parse_args()
output = args.output.resolve()
if output.exists():
    parser.error("输出文件已存在，请使用新的 MP4 路径")

def binary(name):
    return shutil.which(name) or str(Path("/Applications/LibTV.app/Contents/Resources/media-runtime/bin") / name)

def normalize(s):
    return "".join(c.lower() for c in s if c.isalnum())

def stamp(ms):
    cs = round(ms / 10)
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"

video = args.video.resolve()
streams = json.loads(subprocess.check_output([binary("ffprobe"), "-v", "error", "-show_streams", "-of", "json", str(video)]))["streams"]
track = next(s for s in streams if s["codec_type"] == "video")
width, height = track["width"], track["height"]
words = json.loads(args.transcription.read_text(encoding="utf-8"))["words"]
lines = [s.strip() for s in args.script.read_text(encoding="utf-8").splitlines() if s.strip()]
chars, times = [], []
for word in words:
    chunk = normalize(word["word"])
    chars.extend(chunk)
    times.extend([word["start_msec"]] * len(chunk))
target = "".join(map(normalize, lines))
matcher = difflib.SequenceMatcher(None, target, "".join(chars), autojunk=False)
if not target or matcher.ratio() < 0.75:
    parser.error("转写和原稿差异较大，请核对配音及转写文件")
matched = {}
for a, b, size in matcher.get_matching_blocks():
    for i in range(size):
        matched[a+i] = times[b+i]
starts = []
offset = 0
for line in lines:
    end = offset + len(normalize(line))
    start = next((matched[i] for i in range(offset, end) if i in matched), None)
    if start is None or (starts and start <= starts[-1]):
        parser.error(f"请核对该行的词级时间戳：{line}")
    starts.append(start)
    offset = end
ends = starts[1:] + [max(w["end_msec"] for w in words) + 300]
font = max(1, round(min(width * 0.048, height * 0.067)))
header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Narration,Hiragino Sans GB,{font},&H00FFFFFF,&H00FFFFFF,&H00151515,&H80000000,-1,0,0,0,100,100,0,0,1,{max(1,font/19):.1f},0,2,12,12,{round(height*0.105)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with TemporaryDirectory(dir=output.parent) as folder:
    work = Path(folder)
    with (work / "captions.ass").open("w", encoding="utf-8") as f:
        f.write(header)
        for start, end, line in zip(starts, ends, lines):
            safe = line.replace("{", r"\{").replace("}", r"\}")
            f.write(f"Dialogue: 0,{stamp(start)},{stamp(end)},Narration,,0,0,0,,{safe}\n")
    movie = work / "captioned.mp4"
    ffmpeg = [binary("ffmpeg"), "-v", "error", "-xerror"]
    subprocess.run(ffmpeg + ["-i", str(video), "-map", "0:v:0", "-map", "0:a:0", "-vf", "ass=captions.ass", "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(movie)], cwd=work, check=True)
    subprocess.run(ffmpeg + ["-i", str(movie), "-f", "null", "-"], check=True)
    os.link(movie, output)
print(output)
