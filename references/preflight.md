# 启动检查

每个会话首次实际创作时运行一次。只读查看说明时可跳过。命令输出 JSON，分别报告更新和登录状态。

```text
python scripts/todo_preflight.py
python scripts/todo_preflight.py --cloud
```

## 版本

本地版本在 [version.json](../version.json)。发布后可在文件中增加 `release_manifest`，指向本技能独立的 HTTPS 发布清单。清单至少含 `{"version":"0.2.0"}`。当前仓库尚未配置正式地址。临时配置可用环境变量 `TODO_PPT_RELEASE_MANIFEST`，或命令行 `--release-manifest` 指定 HTTPS 地址或本地文件。Video Editor 使用自己的版本来源。

首次使用时检查。后续使用如果距最近一次尝试不足 24 小时，复用同一技能目录下的 `.todo-ppt/update.json`，网络失败同样按 24 小时节流。可通过 `TODO_PPT_RUNTIME` 更换缓存目录。达到 24 小时后，在下一次使用时自动检查。

`update.status=available` 且 `cached=false` 时提示本地和发布版本。其他情况继续创作。自动检查只读清单；正式安装更新在用户确认后走该版本的发布渠道。

## 登录

普通检查读取共享账户的本地凭证状态，只输出状态。准备调用生图或 TTS 等云端能力时，用 `--cloud` 向图度验证现有 Studio 凭证。已有账号和设备授权流程由 [图度服务](todo-service.md) 复用。

| 状态 | 处理 |
|---|---|
| `verified` | 图度接受当前凭证，继续云端流程 |
| `credentials_present` | 本地有凭证，云端操作前用 `--cloud` 验证 |
| `not_signed_in`、`authorization_rejected`、`refresh_needed` | 需要云端能力时运行 `python scripts/todo_image.py login`；它会先尝试复用已有授权 |
| `desktop_only` | 本地只有桌面端密封凭证，脚本使用设备登录 |
| `unverified` | 本次未能验证服务端；保留现有登录状态，可继续本地创作 |
| `adapter_missing`、`adapter_unavailable` | 云端能力依赖共享服务适配，按 [图度服务](todo-service.md) 设置其路径 |

预检不会自动打开登录页。静态课件、本地排版和导出可直接继续。
