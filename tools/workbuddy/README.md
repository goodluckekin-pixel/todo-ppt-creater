# 土豆 PPT 创作 · WorkBuddy 版

@USAGE@

## 运行包

市场上传包只包含入口。完整 PPT Master、EditPPT 以及图度适配脚本在同版本的 `todo-ppt-creater-runtime-@VERSION@.zip` 中。将运行包解压到本机，保留其中的 `todo-ppt-creater` 目录。

默认查找用户目录下的 `.todo-ppt/runtime/todo-ppt-creater`。也可用环境变量 `TODO_PPT_RUNTIME_ROOT` 或 `python scripts/workbuddy_runtime.py --runtime <运行包目录>` 指定运行目录。开发者可指向包含完整源码的同版本项目目录。

在运行包目录按其 README 安装 Python 依赖，按需安装 EditPPT 和 FFmpeg。打开 WorkBuddy 对话后让技能制作或修改 PPT。市场包通过 WorkBuddy 更新，更新后请配套使用同版本运行包。
