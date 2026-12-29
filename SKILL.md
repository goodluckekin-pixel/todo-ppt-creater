---
name: todo-ppt-creater
description: 从一句话、文档、图片或已有 PPT 理解创作需求，使用 PPT Master 策划、制作、改版和重建可编辑 PPTX、课件和模板。支持原生动画、图度生图、图片拆层、逐页旁白和按需视频嵌入。
---

# Todo PPT Creator

从本文件定位技能根目录。每个会话首次实际创作前运行 `python <技能根目录>/scripts/todo_preflight.py`，按[启动检查](references/preflight.md)处理更新提示、登录状态以及 Python 依赖、EditPPT CLI、FFmpeg 的环境检查结果。市场入口已完成启动检查时，沿用其结果。计划使用图度云服务时再用 `--cloud` 确认服务端授权。

读 [PPT Master](core/ppt-master/SKILL.md)，按其顺序运行署名检查、选择路由并加载对应的工作流。读 [Creative Director 高质量创作规范](references/creative-director.md)，在原生阶段执行需求理解、内容与视觉策划、可编辑性、动画与交互、备注、扩展能力和交付检查。PPT Master 负责项目初始化、内容策划、页面 SVG、备注、模板、原生动画、质量检查、预览和主 PPTX 导出。

## 扩展能力

- 需要插画时先考虑独立素材加原生排版。复杂视觉确实需要拆分时，读 [图片与可编辑重建](references/images.md)。整张图仅用于允许保留位图的摄影、艺术页或背景。
- 普通创作先交付完整 PPTX，**不默认生成视频**。视频候选来自两处——主流程获取主题后自行分析的节点，以及 [Creative Director](references/creative-director.md#视频增强候选与确认门禁)中 PPT Master 原生阶段判断需要视频解说补充的点——汇总后主动询问用户是否需要生成和内嵌；两处都只提建议，未经确认不预留占位、不生成 MP4。用户确认或点名某页后走[视频槽](references/video-slots.md)；进入制作前**画面风格必须由用户在候选中选定，不得照搬 PPT 版式做成「会动的 PPT」**，分镜与音色一并交用户确认。请求已明确要求内嵌视频时，按约定交付处理。已有 MP4 可以检查后导入。
- 需要为 PPT 幻灯片本身合成逐页旁白时，读 [图度旁白](references/narration.md)。按原流程生成完整逐页备注，由图度合成，再进入 PPT Master 的嵌入、同步和导出流程。视频槽内的配音由 Todo Video Editor 制作。用户提供的逐页录音直接沿用原流程。
- 逐页旁白与旁白同步动画已完成、用户希望点击 PPT 观看带声音的讲解但不要求 MP4 内嵌时，读 [链接式 HTML 视频预览](references/html-preview.md)。生成单文件 HTML 并在 PPT 中注入可点击链接，不需 FFmpeg、Node 或 PowerPoint；需要真正嵌入视频文件时仍走视频槽。

按 [能力路由](references/capabilities.md) 选择素材能力。已有图度接入的操作优先使用图度，再将产物交回上游步骤。外部替代服务按用户已授权的范围使用。正式提交收费任务前确认服务端可核实的价格和用户预算。静态创作和本地导出可离线继续。保留已完成任务及工作区，可从具体页面或素材继续。

交付前运行选定路由的检查，并复核版式、文字可编辑性及扩展素材。交付最终 PPTX、项目目录和预览（有渲染器时优先逐页 PNG）。为幻灯片制作的视频必须写入最终 PPTX 文件，视频交付仅提供含视频版 PPTX 链接。说明已内嵌和待补充的页，打开桌面播放器验证播放时记录应用和结果。按用户要求导出整套演示为 MP4 时，仍走原生视频交付流程。
