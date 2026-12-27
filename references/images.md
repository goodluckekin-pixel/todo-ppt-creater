# 图片与可编辑重建

## 插画与版式

用 [图度服务](todo-service.md) 生成独立图片，放在 PPT Master 项目的 `images/`。把标题、正文、标注、已知数据和图形保留为 SVG 中的独立对象，交给 PPT Master 转成 DrawingML。需要从整图提取图标时可使用 PPT Master 本地切片或 EditPPT 本地拆片。

## 从设计图拆分

主 PPT 仍走 PPT Master 的当前路线。使用 [EditPPT](../extensions/image-to-editable-ppt/SKILL.md) 作为整图分析和对象级重建子流程。输入可以是用户提供的图片，也可以是项目中用图度生成的整页设计稿。先复核设计稿与实际文案，再准备重建工作区。

```text
editppt prepare <设计图.png> --job-dir <项目>/analysis/editppt/<版位> --image-backend todo-studio
editppt run next <重建目录>
```

遵循 EditPPT 的 claim → manifest → build → validate → record → finalize 顺序。普通演示文稿中的个别设计页可以各自开单页任务。输入本身是多页文件时沿用 EditPPT 的多页工作区和派工能力。页内新生成的图度素材用下面的命令登记，用户原图以源文件或派生文件记录。

```text
editppt image import <重建目录>/pages/page_001 --job-id <素材ID> --source-image <图度产物.png> --dest assets/<素材名>.png --role asset_sheet --backend todo-studio
```

`todo-studio` 模式的素材生成走 `todo_image.py`。页工作者沿用本地裁切、拆片、透明资产处理与文本测量。涉及源图精确编辑的任务留给已经确认可用的图度能力。对无法重建的对象记录具体原因，保留可接受的独立透明图片或请用户决定视觉保真与可编辑性的取舍。

先用 EditPPT 验证原生对象和预览。将可用的独立图像拷到主工程 `images/`，按重建清单中的文本、尺寸、图形和堆叠顺序在目标 `svg_output/` 页组装。也可用 PPT Master 的 `pptx_to_svg.py <重建产物.pptx> -o <项目>/analysis/editppt/<版位>/imported` 获取起稿。把需要的图和图层路径整理进主工程，并按主画布及设计规范调整；检查公式、图表和文字是否仍为原生对象。最后由 PPT Master 导出整套演示文稿并复核渲染。保留重建工作区便于逐页修改。
