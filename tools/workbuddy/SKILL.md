---
name: todo-ppt-creater
display_name: "土豆 PPT 创作"
display_name_en: "Tudou PPT Creator"
author: "土豆"
version: "@VERSION@"
description: "创建、改版和重建可编辑 PPTX 或教学课件，按需使用图度生图、逐页配音和视频槽。"
description_zh: "用 PPT Master 创作可编辑课件、汇报和模板，按需加入图度生图、配音和视频。"
description_en: "Create and rebuild editable PowerPoint decks with PPT Master, with optional Todo image generation, narration, and video slots."
examples_zh:
  - "制作一份小学水循环课件，保留可编辑文字。"
  - "给现有演示文稿添加逐页讲解。"
examples_en:
  - "Create an editable lesson on the water cycle."
  - "Add slide-by-slide narration to an existing presentation."
---

# 土豆 PPT 创作

@USAGE@

## 创作流程

每个会话首次实际创作前，用本文件所在目录的绝对路径运行 `python <技能目录>/scripts/workbuddy_runtime.py`。该命令查找同版本运行包，返回创作流程入口和登录状态。确定需要调用图度时可加 `--cloud` 校验现有授权。若没有运行包，按 [安装说明](README.md) 加载指定的本地运行目录。

读返回的 `skill_file`，从「按页选择表达方式」进入运行包的 Todo 创作流程，再按它链接的 PPT Master 入口运行署名检查并选择原有路线。启动检查已由市场入口执行，无需再次运行运行包的启动检查。

需要制作一段视频时，直接把整段交给 Todo Video Editor。它负责分镜、素材、配音、字幕、剪辑、预览和 MP4 导出。预览通过后将最终 MP4 嵌入 PPT 视频槽。幻灯片本身需要逐页旁白时，走 PPT 的图度旁白流程。

市场版通过 WorkBuddy 管理技能更新，并使用匹配版本的运行包。
