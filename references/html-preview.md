# 链接式 HTML 视频预览

## 何时使用

当逐页讲解以「SVG 页面 + 逐页旁白 MP3 + 旁白同步动画 + 字幕」构成、用户希望点击 PPT 就能观看带声音的讲解，但不需要把视频作为 MP4 嵌入幻灯片时，使用本路线。它不依赖 FFmpeg、ffprobe、Node、Chromium 或 PowerPoint，只使用 Python 标准库和浏览器原生 SVG / `<audio>` / CSS 动画能力。

需要把讲解视频真正写进 PPTX 文件时，仍走[视频槽](video-slots.md)：那条链路需要 Todo Video Editor 渲染 H.264 MP4，并由 `video_slots.py` 用 ffprobe 校验。两条路线互斥，按用户目标选择。

## 前置素材

PPT Master 动画讲解流程的产物即可直接复用：

- `svg_output/*.svg`：页面视觉，按导出顺序排列
- `audio/<stem>.mp3` 与 `audio/<stem>.srt`：页级旁白与字幕
- `narration_animations.json`：旁白同步动画（优先），或 `animations.json` 规范动画

每页 MP3 时长由纯标准库解析 MPEG-1/2/2.5 Layer III 帧头得到，不调用 ffprobe。

## 生成单文件 HTML 预览

```text
python scripts/html_preview.py <项目目录>
```

默认输出 `<项目目录>/exports/<项目名>_html_preview.html`。SVG 内联、MP3 以 base64 data URI 内嵌、SRT 与动画时序打包进同一个 HTML，可离线打开或转发。播放器提供播放/暂停、逐页跳转、进度条拖动、倍速、字幕开关，动画按旁白时间轴确定性求值，支持任意回看。

可选参数：

- `-o <路径>`：指定 HTML 输出位置
- `--no-embed-audio`：改为引用 `../audio/*.mp3`，减小 HTML 体积（需连带音频目录）

## 注入 PPT 可点击链接

```text
python scripts/html_preview.py <项目目录> \
  --link-pptx <基础.pptx> --slide all --label "▶ 播放动画解说"
```

会在指定页（默认第 1 页，`all` 表示每页）右下角插入名为 `todo-html-preview-link` 的圆角按钮，添加指向同目录 HTML 的相对路径外部超链接。输出默认与 HTML 同目录、名为 `<项目名>_link.pptx`；也可用 `--pptx-out` 指定位置，脚本会按目标目录自动计算相对路径。把 PPTX 与 HTML 放在同一目录一起交付即可。

## 交付说明与边界

- 用 PowerPoint / WPS 打开 PPTX，进入放映模式点击按钮即可在浏览器打开 HTML 预览；部分本地文档预览面板会拦截外部超链接，需说明这一点。
- 交付物是「PPTX + 单文件 HTML」，不是 MP4，也不会写入 PPTX 媒体轨。
- 复杂 WebGL、3D 或物理模拟镜头不属于本路线，仍需 OpenFilm 等完整视频工程。
