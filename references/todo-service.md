# 图度服务

`scripts/todo_image.py` 复用 Todo Video Editor 的服务命令和设备授权。通过 `TODO_SERVICE_SCRIPT` 或 `--service` 指定 `service.py`。未指定时会检查同级 Todo Video Editor 源码和常用用户技能目录。无需把账户凭证复制进 PPT 项目。

```text
python scripts/todo_image.py models
python scripts/todo_image.py login
python scripts/todo_image.py generate <project> --model <服务端实际 GPT Image ID> --ratio 16:9 --prompt-file <prompt.md> --out images/cover.png --approved
```

`models` 读取服务端目录，按操作选择实际下发的模型 ID。登录沿用设备授权页和服务脚本的凭证续期。对于需收费的生图和[旁白](narration.md)，先提供已核实的单价、数量和预算，由用户授权后才传 `--approved`。已知服务接口未提供此技能可调用的 PPT 专用授权、预扣报价或余额接口，价格或余额不可核实时保留素材任务并继续本地页面。Gateway 后端负责实际授权、计费及失败处理。

输出必须处于项目下的 `images/`，并使用独立文件名。请求参数写入同名 `.todo.json`，同一输出绑定同一请求。重复调用会复用已有 PNG。生成失败时以同样参数恢复，服务适配器按模型和业务输入向网关提交相同幂等请求。换模型、提示词或比例需重新确认。日志中如已返回 job ID，先用该 ID 排查。项目侧无需保存密钥。

原始设计图、重绘图或图像组件可以用图度生成并作为后续工作流输入。需要基于原图精确编辑或上传时，只有模型和网关确认支持相关操作才走该操作。现有本地桥接只提供文本生图，允许使用已提供的单独素材或本地可编辑重绘。
