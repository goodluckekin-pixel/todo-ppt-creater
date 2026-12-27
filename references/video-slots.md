# 视频槽

## 何时使用

需要连续过程动画、操作录屏、产品演示、故事片段或一段完整微课时，使用视频槽。静态知识结构和数据留在可编辑页面，教师控制的逐步揭示用 PPT 原生动画。整套幻灯片按备注录制和导出 MP4 时，使用 PPT Master 的逐页旁白与整套演示文稿导出流程。

## 谁负责视频

确定需要新视频后，PPT 主流程先准备视频槽和简报，随即将完整制作任务交给 [Todo Video Editor](https://github.com/goodluckekin-pixel/todo-video-editor)。宿主支持技能调用时直接调用。也可在同一会话加载该技能入口并完整执行其流程，或者交付简报给已安装该技能的宿主。选择延后时保留占位。

Todo Video Editor 可以从主题出发制作完整视频。它负责脚本、分镜、镜头与动效、素材生成、音色选择、正式配音、字词时间戳、字幕、音轨与剪辑、预览修订和 MP4 渲染。把是否配音、字幕、受众、口播语言、声线偏好、已有授权素材和预算写进简报。需要的正式配音和其他视频素材由 Todo Video Editor 在视频项目内统一生成和同步。费用与制作确认沿用它自己的流程。

已有 MP4 可在预览检查后直接绑定。PPT 幻灯片的逐页旁白仍由 PPT 主流程按需生成。

## 规划和创作

在 PPT Master 项目根目录写 `video_slots.json`。每个槽使用唯一 ID。使用幻灯片在最终导出包里的顺序，第一页为 1。时长、分辨率、内容说明和声音要求供视频创作使用。位置与叠放顺序由 PPT Master 页面里的占位形状决定。

```json
{
  "version": 1,
  "slots": [
    {
      "id": "water-cycle",
      "slide": 3,
      "topic": "自然界中的水循环",
      "purpose": "展示蒸发、凝结、降水和径流的连续变化",
      "duration_seconds": 20,
      "aspect_ratio": "16:9",
      "resolution": "1920x1080",
      "style": "与课件配色一致的简洁教学插画",
      "audio": {"voiceover": true, "language": "zh-CN", "music": false, "sound_effects": false},
      "captions": true,
      "playback": "click",
      "status": "pending"
    }
  ]
}
```

在页面 SVG 的顶层放一个比例匹配的 `rect` 或静态 `image`，用 `id="todo-video-water-cycle"` 或 `data-pptx-shape-name="todo-video-water-cycle"` 固定对象名。避免给它加动画、旋转或连接线，标题和知识点放在独立对象中。先按主流程通过质量检查并保存基础 PPTX。

```text
python scripts/video_slots.py brief <项目> water-cycle
```

简报明确要求交付可嵌入的最终 MP4。Todo Video Editor 先完成原生预览，核对画面、节奏、字幕、声音及声画同步。发现问题就在视频工程内修正后复查。预览通过后按其导出流程渲染 H.264 MP4，有音轨时用 AAC，并回传本地文件及可选海报。只有通过预览并拿到最终 MP4，PPT 主流程才绑定视频槽。

## 绑定和交付

```text
python scripts/video_slots.py bind <项目> water-cycle <视频.mp4> --poster <海报.png>
python scripts/video_slots.py embed <项目> <基础.pptx> <项目>/exports/<最终.pptx>
```

`bind` 检查 H.264、AAC（有声音时）和比例，缺海报时从第一帧生成。项目内按内容存放 MP4 和海报，槽进入 `ready`。重新绑定可加 `--replace`。为保持清单一致，同一项目的绑定命令顺序执行。

`embed` 始终读取 PPT Master 的基础导出，替换相应位置的占位对象并将视频写进 PPTX。使用单独文件发布，可用 `--replace` 更新既有成品。其余待制作的槽沿用占位。当前的嵌入行为是点击播放。更新主工程后重新导出基础 PPTX，再运行 `embed`。

最终检查海报、位置、阅读顺序和播放。可用桌面 PowerPoint 或 WPS 时，在放映模式点击播放并检查声音及离线播放。包完整性检查通过只能确认文件内的结构和素材。
