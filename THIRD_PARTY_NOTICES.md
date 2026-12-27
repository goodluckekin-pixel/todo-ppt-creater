# 授权与第三方声明

## 本项目

- 名称：Todo PPT Creator（`todo-ppt-creater` / WorkBuddy 展示名「土豆 PPT 创作」）
- 版权：Copyright (c) 2026 Todo
- 许可：[MIT License](LICENSE)
- 说明：本许可仅覆盖本项目的原创代码、脚本与文档，不覆盖以下上游项目、内置素材、Python 依赖及云端服务。

## 上游技能

- [PPT Master](https://github.com/hugohe3/ppt-master) 8.3.0，Copyright (c) 2025–2026 Hugo He，MIT。完整发行目录位于 `core/ppt-master`，保留原 [MIT 许可证](core/ppt-master/LICENSE)及署名材料。
- [Image to Editable PPT](https://github.com/ningzimu/image-to-editable-ppt-skill)，Copyright (c) 2026 ningzimu，MIT。技能位于 `extensions/image-to-editable-ppt`，保留原 [MIT 许可证](extensions/image-to-editable-ppt/LICENSE)。Todo 扩展增加了图度素材来源及其导入校验。
- [Todo Video Editor](https://github.com/goodluckekin-pixel/todo-video-editor)，Copyright (c) 2026 todo / 图度。本项目不内嵌其代码，通过已安装或本地技能调用其图度服务适配与视频创作工作流；其自身许可以该仓库为准。

## PPT Master 内置资源的独立许可

上游 MIT 许可不替代下列素材各自的许可、署名与商标条款，完整清单见对应声明文件：

- **图标库**（`core/ppt-master/templates/icons/`）：CHUNK Icons（Noah Jacobus，CC BY 4.0）、Tabler Icons（Paweł Kuna，MIT）、Phosphor Icons（MIT）、Simple Icons（CC0 1.0，但单个品牌标志可能另有许可与商标限制）。详见 [图标第三方声明](core/ppt-master/templates/icons/THIRD_PARTY_NOTICES.md)。
- **音效**（`core/ppt-master/templates/sounds/`）：Kenney Interface Sounds / UI Audio（Kenney，CC0 1.0）、BigSoundBank 选定音效（Joseph Sardin，CC0 1.0）。详见 [音效第三方声明](core/ppt-master/templates/sounds/THIRD_PARTY_NOTICES.md)。
- **DrawingML 预设几何数据**（`core/ppt-master/scripts/pptx_shapes/data/`）：Apache POI 5.4.1 的 `presetShapeDefinitions.xml`（Apache License 2.0）与 Open XML SDK 的 `ShapeTypeValues` 枚举列表（MIT）。详见 [数据来源声明](core/ppt-master/scripts/pptx_shapes/data/NOTICE.md)，许可证文本见同目录 `LICENSE-APACHE-2.0.txt`、`LICENSE-OPEN-XML-SDK-MIT.txt`。

## 依赖、素材与服务

- `core/ppt-master/requirements.txt` 中的 Python 依赖分别适用各自许可证。其中 **PyMuPDF 采用 AGPL-3.0（或商业许可）**，仅在需要 PDF 转换与 `--pdf` 交付检查时安装；再分发含该依赖的捆绑包前应核对 AGPL 条款。
- 模板引用的字体、示例图片及用户自行导入的素材，分别适用各自权利人的条款；本项目的 MIT 许可不授予第三方商标或品牌标志使用权。
- 图度 Todo Studio（`https://api.chutuhao.com`）为可选云端服务：图片生成与逐页旁白由用户在浏览器完成设备授权，费用与额度按图度账户结算并在提交收费任务前由用户确认；安装包不含账户凭据。静态创作与本地导出可离线完成，无需云端授权。使用条件与授权说明同时随 WorkBuddy 市场包提供。
