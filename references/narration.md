# 图度旁白

本页处理 PPT 幻灯片本身的逐页旁白。PPT Master 的 [Generate Audio 阶段](../core/ppt-master/workflows/stages/generate-audio.md) 仍负责触发条件、逐页备注、嵌入和后处理。在 Todo 主技能下，合成 PPT 旁白时用本页替换上游的音色查询和合成命令。录音导入沿用原路径。[视频槽](video-slots.md)内的配音、字幕和声音由 Todo Video Editor 在视频项目内处理。

1. 完成所有逐页备注。创作、改版和原生 PPTX 局部编辑按各自路由生成备注，脚本按 PPT Master 的页面顺序及文件名读取它们。
2. 沿用 [图度账户与费用确认](todo-service.md)。从模型目录找 `tts` 模型，从音色目录查当前可用的 `voiceId`，按备注语言和受众选择音色。按现有创作模式处理设置确认。
3. 获得授权后合成。需要字幕交付或按旁白触发动画时加 `--require-subtitles`。

```text
python scripts/todo_image.py models
python scripts/todo_image.py login
python scripts/todo_narration.py voices
python scripts/todo_narration.py generate <项目> --model <实际TTS模型ID> --voice <实际voiceId> --approved
```

两个命令均接受前置的 `--service <service.py>` 或环境变量 `TODO_SERVICE_SCRIPT`。首次合成需要 FFmpeg 和 FFprobe。产物是 `audio/<页面名>.mp3`、可对齐时的逐页 `.srt` 及上游格式的 `audio/manifest.json`。同项目中相同文案、音色和模型复用缓存。失败后用原参数重试，已缓存的页面不会再次提交。

检查生成结果的 `audio_pages` 和 `subtitle_pages`。音频齐全就可继续嵌入。字幕与动画同步需要对应页面完整的真实时间戳。若时间戳缺失或无法与讲稿对齐，保留音频缓存并报告相应页。严格字幕模式会在发布前停止，普通旁白模式可继续导出音频。原生动画、计时和字幕合并沿用上游命令。
