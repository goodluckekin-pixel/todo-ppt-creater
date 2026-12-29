# Todo PPT Creator

`todo-ppt-creater` 是在 PPT Master 上增加图度生图、图片可编辑重建和按需视频槽的创作技能，支持教学课件、汇报、模板及已有 PPTX 改版。

可以直接输入「帮我做一个小学五年级的太阳系八大行星教学 PPT，6 页」。[Creative Director](references/creative-director.md) 根据简短需求判断内容深度、视觉和动画，并把决策带入 PPT Master 原生工作流。普通创作沿用 Quick Mode，需要规划确认或指定其他交付方式时遵守原生路由。

## 使用

在当前工作区让 Codex 读取 [SKILL.md](SKILL.md)，或将此目录作为完整技能安装到支持目录型技能的宿主，再调用 `$todo-ppt-creater`。项目使用 Python 3.10+。Windows 上可以用 `uv python find` 定位解释器。

```powershell
python -m venv .venv
$pptPython = (Resolve-Path .venv/Scripts/python.exe).Path
& $pptPython -m pip install -r core/ppt-master/requirements.txt
& $pptPython core/ppt-master/scripts/attribution_guard.py
```

按需安装图片重建运行时，并让同一个会话能调用该目录中的 `editppt.exe`。

```powershell
& $pptPython -m pip install ./extensions/image-to-editable-ppt/cli
& .venv/Scripts/editppt.exe --help
```

图度云服务复用 [Todo Video Editor](https://github.com/goodluckekin-pixel/todo-video-editor) 提供的图度账户适配。可通过 `TODO_SERVICE_SCRIPT` 指定该项目或安装后技能的 `scripts/service.py`。只有需要新视频时，才由当前宿主调用视频创作技能。现有 MP4 可直接导入。视频导入依赖 FFmpeg 和 FFprobe。

## WorkBuddy 打包

在项目源码目录执行。

```text
npm run build:workbuddy
```

也可运行 `python tools/build_workbuddy.py`。命令在 `dist/` 输出两份同版本 ZIP。需要其他输出目录时可用 `npm run build:workbuddy -- <目录>`。

- `todo-ppt-creater-workbuddy-<版本>.zip` 是 WorkBuddy 市场上传包，包含入口、运行包定位和使用说明。
- `todo-ppt-creater-runtime-<版本>.zip` 是本地完整运行包，包含 PPT Master、EditPPT 和图度脚本。解压到用户目录下的 `.todo-ppt/runtime/`，或将 `TODO_PPT_RUNTIME_ROOT` 指向解压得到的 `todo-ppt-creater` 目录。可直接指向同版本源码目录进行开发。

市场通过 WorkBuddy 管理更新。配套运行包与市场包版本一致后再使用。

## 入口与边界

- [启动检查](references/preflight.md)说明版本清单、24 小时自动检查和图度登录校验。
- [图片重建](references/images.md)介绍从 GPT Image 设计稿到 PPT Master 原生页面的衔接。
- [视频槽](references/video-slots.md)说明如何在 PPT 交付后征询关键页的视频增强需求，以及怎样回填并交付含视频版。
- [链接式 HTML 视频预览](references/html-preview.md)说明如何把逐页 SVG、旁白、动画和字幕打包成零 FFmpeg 依赖的单文件 HTML，并在 PPT 中放可点击链接。
- [图度服务](references/todo-service.md)说明登录、模型发现、收费流程和重试行为。现有接口使用共享 Studio Gateway 授权。独立 PPT 产品授权和可查询的预扣报价仍需服务端提供。
- [图度旁白](references/narration.md)和[能力路由](references/capabilities.md)说明何时优先用图度能力，以及如何回到 PPT Master 的原创作流程。
- [授权与第三方声明](THIRD_PARTY_NOTICES.md)记录本项目 MIT 许可，以及上游、内置图标/音效、Python 依赖与图度云服务的授权条款。

运行本地回归测试可用 `python -m unittest discover -s tests -v`。测试生图流程使用替身服务，不会调用网关或产生费用。
