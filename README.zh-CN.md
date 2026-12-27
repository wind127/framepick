[English](README.md) · 简体中文

# 拾镜 · Framepick

面对几小时的拍摄素材，创作者只要写下中文分镜，拾镜就会用本地 AI 逐行搜索视频片段，拼成可以逐镜修改的粗剪。

[![左侧是五句中文分镜，中间是选中的地球画面，下方是 15 秒时间线。点击观看实际导出的短片。](docs/editor.png)](docs/first-cut.mp4)

[快速开始](#快速开始) · [看 15 秒成片](docs/first-cut.mp4) · [示例影像来源](demo/sources.md)

## 快速开始

```text
请按 https://github.com/wind127/framepick/blob/main/README.zh-CN.md 的快速开始在本机运行拾镜，验证 http://127.0.0.1:7854/api/state 的演示项目中有 8 条视频和 5 个分镜，返回编辑器地址。
```

需要 Windows、64 位 Python 3.10–3.12、Git 和支持 H.264 的浏览器，例如 Edge。首次安装需要联网下载含 FFmpeg 的 Python 依赖和约 382 MB 的模型文件。建议预留 2 GB 安装空间，素材另计。无需密钥、付费账户或独立显卡。

在 PowerShell 中运行下面的命令。如果没有 Git，可直接[下载 ZIP](https://github.com/wind127/framepick/archive/refs/heads/main.zip)，解压后双击 **Start.cmd**。

```powershell
git clone https://github.com/wind127/framepick.git
cd framepick
python -B -X utf8 launch.py
```

索引完成后打开[本地编辑器](http://127.0.0.1:7854/)。也可双击 **Start.cmd** 启动并打开浏览器。首次进入会看到《离开地球》，8 条 NASA 素材已组成 5 镜、15 秒的短片。按空格播放。选中第 02 镜，点「编辑」，输入「金黄色的太阳耀斑」并保存。画面应换成太阳，按 Ctrl+Z 可以撤销。

## 用自己的素材剪一条片

1. 点「导入素材」并选「新建项目并导入」，将自己的视频和演示分开。也可以把文件拖进编辑器。首次建索引使用本机 CPU。
2. 每行写一个画面。每镜默认 3 秒，行末加 `@秒数` 可指定时长。在演示项目里可以直接试这三句。

```text
绿色极光 @3
穿白色宇航服的宇航员 @2.5
金黄色的太阳耀斑 @4
```

3. 点「按脚本选镜」，拖动分镜可排序。选中某一镜，点候选画面即可单独替换。点「调整剪点」修改入点和时长。扬声器开关同时控制预览和导出声音。
4. 点「导出 MP4」，完成后可保存视频，也可另存附有原文件名、入点和出点的 JSON 剪辑清单。清单用于后续精剪对照，当前版本无法用它恢复项目。

## 范围和数据存放

- 每个项目最多 60 条视频，单文件上限 1 GB、30 分钟。支持常见编码的 MP4、MOV、M4V、MKV、WebM 和 AVI。最多 40 镜，每镜 0.5–60 秒，实际时长受原片长度限制。
- [SigLIP 2](https://arxiv.org/abs/2502.14786) 比较文字和采样画面，邻近帧和选段重叠程度也影响排名。快动作、小物体容易漏掉。模型不会判断某场景是否一定存在，也不会按对白选片或生成新画面。
- 预览和导出都使用本机 H.264 副本。成片为 24 帧/秒、AAC 音轨，可选 1280×720、720×1280 或 720×720，比例不符时加黑边保留完整构图。原视频保持不变。交互连播在切镜时可能短暂停顿。
- 服务只监听本机回环地址，面向单人可信电脑。文件只送到本机服务，完成安装后可离线使用。项目和时间线保存在浏览器站点数据中，请沿用同一浏览器配置、主机名和端口。清除站点数据会丢失编辑记录。
- 默认在 `.framepick/data/` 存放模型、视频副本、缩略图、特征索引和导出的 MP4。移出项目会保留本机索引。可在启动前设置 `$env:FRAMEPICK_RUNTIME = 'D:\VideoTools\FramepickData'` 指定磁盘，也可在仅本机使用的 `.runtime-root` 中记录目录。手动启动后可在启动终端按 Ctrl+C 停止服务。
- 安装中断后重跑原命令即可。[量化 ONNX 模型](https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX) 固定了版本，并逐个核对 SHA-256。只安装不启动可用 `python -B -X utf8 launch.py --prepare`。端口被占用时可加 `--port 7855`。

演示使用 [NASA 原始影像](demo/sources.md)，选镜与剪辑由拾镜完成。NASA 未审核或认可这段剪辑，也不对结果的准确性负责。[独立测试素材](docs/blind-sources.md)来自美国国家公园管理局。

[验收记录与独立素材盲测](docs/verification.zh-CN.md) · [产品调研与竞品对照](docs/research.zh-CN.md)
