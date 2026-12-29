# 视频槽

## 何时使用

普通创作先交付可独立使用的 PPTX。按 [Creative Director](creative-director.md) 评估后，只有原生动画或低成本方案难以充分表达的关键点才值得提议视频。交付时说明页码、要讲的内容、视频能补足的变化和预计时长，请用户选择是否生成并嵌入。未确认的建议留在交付说明里。用户已明确要求内嵌视频时，按约定规划与交付。

静态知识结构和数据留在可编辑页面，教师控制的逐步揭示用 PPT 原生动画。整套幻灯片按备注录制和导出 MP4 时，使用 PPT Master 的逐页旁白与整套演示文稿导出流程。

## 谁负责视频

用户已明确要求或确认制作新视频后，PPT 主流程先准备视频槽和简报，再将完整制作任务交给 [Todo Video Editor](https://github.com/goodluckekin-pixel/todo-video-editor)。宿主支持技能调用时直接调用。也可在同一会话加载该技能入口并完整执行其流程，或者交付简报给已安装该技能的宿主。已约定的视频若延期，可在修订工程中保留占位。

Todo Video Editor 可以从主题出发制作完整视频。它负责脚本、分镜、镜头与动效、素材生成、音色选择、正式配音、字词时间戳、字幕、音轨与剪辑、预览修订和 MP4 渲染。把是否配音、字幕、受众、口播语言、声线偏好、已有授权素材和预算写进简报。需要的正式配音和其他视频素材由 Todo Video Editor 在视频项目内统一生成和同步。费用与制作确认沿用它自己的流程。

已有 MP4 可在预览检查后直接绑定。PPT 幻灯片的逐页旁白仍由 PPT 主流程按需生成。

## 规划和创作

交付后补视频时，回到原项目按所选 PPT Master 路由进行修订。仅调整获确认的页面，为槽位留出空间，保留主要文字、图形及原生动画的可编辑性，并复核受影响的跨页配对和交互目标。遵守原始路由的可修改范围。原请求要求保持既有页面外观时，先明确视频所需的版面调整并取得用户同意，再按允许该修改的原生路由执行。对修订版重新走原生质检与导出，保留初次交付的 PPTX。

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

`embed` 始终读取 PPT Master 的基础导出，替换相应位置的占位对象，把 MP4 本体写入最终 PPTX 包并建立幻灯片内部媒体关系。用新的 PPTX 文件发布含视频版，可用 `--replace` 更新既有成品。其余待制作的槽沿用占位。当前的嵌入行为是点击播放。更新主工程后重新导出基础 PPTX，再运行 `embed`。

交付前从最终 PPTX 回读，确认各视频槽指向包内实际存在的 MP4，检查海报、位置、阅读顺序和原生动画结构。可用桌面 PowerPoint 或 WPS 时，在放映模式点击播放并检查声音及离线播放。视频交付只给含视频版 PPTX 的链接，随文说明内嵌页和实际播放检查结果。中间 MP4 留在项目素材目录供后续重建。嵌入失败时继续修复，仍无法嵌入时将该槽标为待补充并交代原因。
