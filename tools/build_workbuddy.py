"""Build the WorkBuddy market package and its matching local runtime archive."""

import argparse
import json
import os
from pathlib import Path
import re
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "tools/workbuddy"
NAME = "todo-ppt-creater"
MARKET_SIZE = 3_000_000
MARKET_FILE_LIMIT = 500
RUNTIME_FILES = ("SKILL.md", "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "version.json")
RUNTIME_DIRS = ("core/ppt-master", "extensions/image-to-editable-ppt", "scripts", "references")
OMIT = {".git", ".env", ".todo-ppt", ".venv", "__pycache__", "node_modules", ".DS_Store", ".pytest_cache"}
USAGE = """## 使用条件与授权说明（使用前必读）

- **服务提供方**为图度 Todo Studio（https://api.chutuhao.com）。PPT Master 和 EditPPT 负责本地创作与导出。
- **用途**为按用户指令生成当前演示文稿所需的图片和旁白。视频制作按需交给 Todo Video Editor。
- **授权方式**为用户在浏览器中完成设备授权。沿用本机 Todo 账户凭据，安装包不含凭据。启动检查不会发起设备授权。
- **费用与额度**按图度账户及所选云服务计算。云端生成费用先由用户确认。本地排版和导出可离线使用。
- **主要限制**为市场入口需配套同版本本地运行包和 Python 3.10+。图片重建和音视频功能另需相应的本地依赖。
"""


def add_file(archive, relative, data):
    member = ZipInfo(f"{NAME}/{relative}")
    member.external_attr = 0o100644 << 16
    archive.writestr(member, data, compress_type=ZIP_DEFLATED, compresslevel=6)


def runtime_sources():
    for name in RUNTIME_FILES:
        yield ROOT / name
    for entry in RUNTIME_DIRS:
        for directory, folders, files in os.walk(ROOT / entry):
            parent = Path(directory)
            folders[:] = sorted(folder for folder in folders if folder not in OMIT
                                and not (parent / folder).is_symlink())
            for name in sorted(files):
                file = parent / name
                if (name in OMIT or (name.startswith(".env.") and name != ".env.example")
                        or file.suffix in {".pyc", ".pyo"} or file.is_symlink()):
                    continue
                yield file


def write_market(path, version):
    with ZipFile(path, "w") as archive:
        for name in ("SKILL.md", "README.md"):
            template = (TEMPLATES / name).read_text(encoding="utf-8")
            content = template.replace("@VERSION@", version).replace("@USAGE@", USAGE)
            add_file(archive, name, content.encode("utf-8"))
        add_file(archive, "scripts/workbuddy_runtime.py", (TEMPLATES / "workbuddy_runtime.py").read_bytes())
        add_file(archive, "version.json", (json.dumps({"version": version}) + "\n").encode("utf-8"))
        add_file(archive, "THIRD_PARTY_NOTICES.md",
                 ("# 第三方声明\n\n"
                  "完整运行包包含 PPT Master 和 Image to Editable PPT 的许可证及署名。"
                  "请在安装运行包后查阅其 THIRD_PARTY_NOTICES.md。\n").encode("utf-8"))


def write_runtime(path):
    with ZipFile(path, "w") as archive:
        for source in runtime_sources():
            relative = source.relative_to(ROOT).as_posix()
            add_file(archive, relative, source.read_bytes())


def verify_market(path, version):
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if path.stat().st_size >= MARKET_SIZE or sum(entry.file_size for entry in entries) > MARKET_SIZE:
            raise ValueError("Market package exceeds the WorkBuddy size limit.")
        if len(entries) > MARKET_FILE_LIMIT or any(len(entry.filename.split("/")) > 3 for entry in entries):
            raise ValueError("Market package exceeds WorkBuddy file count or path depth limits.")
        if archive.testzip():
            raise ValueError("Invalid market ZIP.")
        skill = archive.read(f"{NAME}/SKILL.md").decode("utf-8")
        header = skill.split("---", 2)[1]
        required = ("name", "version", "display_name", "display_name_en", "author",
                    "description", "description_zh", "description_en")
        if any(not re.search(rf"^{key}: +\S", header, re.MULTILINE) for key in required):
            raise ValueError("Missing WorkBuddy skill metadata.")
        if f'version: "{version}"' not in header:
            raise ValueError("WorkBuddy skill version does not match version.json.")
        for name in ("SKILL.md", "README.md"):
            if "## 使用条件与授权说明（使用前必读）" not in archive.read(f"{NAME}/{name}").decode("utf-8"):
                raise ValueError(f"Missing usage notice in {name}.")


def verify_runtime(path):
    with ZipFile(path) as archive:
        required = ("SKILL.md", "core/ppt-master/SKILL.md", "core/ppt-master/LICENSE",
                    "extensions/image-to-editable-ppt/cli/pyproject.toml",
                    "extensions/image-to-editable-ppt/LICENSE", "scripts/todo_preflight.py")
        if any(f"{NAME}/{name}" not in archive.namelist() for name in required) or archive.testzip():
            raise ValueError("Runtime ZIP is incomplete or invalid.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "dist")
    args = parser.parse_args()
    version = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        parser.error("version.json must contain a major.minor.patch version.")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    market_name = f"{NAME}-workbuddy-{version}.zip"
    runtime_name = f"{NAME}-runtime-{version}.zip"
    with tempfile.TemporaryDirectory(prefix=".workbuddy-build-", dir=output) as folder:
        staging = Path(folder)
        market = staging / market_name
        runtime = staging / runtime_name
        write_market(market, version)
        verify_market(market, version)
        write_runtime(runtime)
        verify_runtime(runtime)
        for archive in (runtime, market):
            final = output / archive.name
            os.replace(archive, final)
            print(f"{final}: {final.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
