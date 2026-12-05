"""用数字人项目选定的参考声音运行现有 Fish Audio 客户端。"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("script", type=Path, help="UTF-8 口播文案")
parser.add_argument("output", type=Path, help="新的 MP3 路径")
parser.add_argument("--project", type=Path, default=Path.home() / "Documents/ChatGPT/数字人")
parser.add_argument("--check", action="store_true", help="仅检查输入及本机配置")
args = parser.parse_args()
project = args.project.resolve()
client = project.parent / "New project"
reference = project / "玉林小屋-克隆音参考.json"
profile = json.loads(reference.read_text(encoding="utf-8"))
source = client / "fish-instant.py"
text = args.script.read_text(encoding="utf-8").strip()
if not source.is_file() or not Path(profile["path"]).is_file() or not profile["text"].strip():
    parser.error("请检查 Fish 客户端、参考录音及其逐字稿")
if not text or args.output.exists():
    parser.error("请提供非空文案和新的输出路径")
if not os.getenv("FISH_API_KEY") and not (client / ".env").is_file():
    parser.error("本机缺少 Fish Audio 凭据配置")
if args.check:
    print("本地配音配置检查通过")
    sys.exit(0)
with TemporaryDirectory() as folder:
    work = Path(folder)
    shutil.copyfile(source, work / source.name)
    shutil.copyfile(reference, work / ".fish-reference.json")
    if not os.getenv("FISH_API_KEY"):
        (work / ".env").symlink_to(client / ".env")
    subprocess.run([sys.executable, str(work / source.name), text, str(args.output.resolve())], check=True)
