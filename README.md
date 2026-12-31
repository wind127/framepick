English · [简体中文](README.zh-CN.md)

# Framepick · 拾镜

For creators sorting through hours of footage, Framepick uses local AI video search to find a shot for each storyboard line and assemble an editable rough cut.

[![Five Chinese shot descriptions, the selected Earth shot and a 15-second timeline. Click to open the exported MP4.](docs/editor.png)](docs/first-cut.mp4)

[Quick start](#quick-start) · [Watch the 15 s edit](docs/first-cut.mp4) · [NASA footage credits](demo/sources.md)

## Quick start

```text
Follow the Quick start at https://github.com/wind127/framepick#quick-start locally, check /api/state on the port printed by the launcher for eight demo videos and five shots, and return the editor URL on that same port.
```

Use Windows with 64-bit Python 3.10–3.12, Git and an H.264 browser such as Edge. The first launch downloads Python packages including FFmpeg and about 382 MB of model files from Hugging Face. Allow 2 GB for setup plus storage for your footage. No API key, paid account or GPU is required.

Run these commands in PowerShell. Without Git, [download the ZIP](https://github.com/wind127/framepick/archive/refs/heads/main.zip), extract it and double-click **Start.cmd** in the extracted folder.

```powershell
git clone https://github.com/wind127/framepick.git
cd framepick
python -B -X utf8 launch.py
```

**After indexing**, open [the editor](http://127.0.0.1:7854/) and [the demo state](http://127.0.0.1:7854/api/state) on the port printed by the launcher. If you started with `--port 7855`, use 7855 in both links. In the response, check that `demo.ids` contains eight video IDs and `demo.lines` contains five shots.

The Chinese editor opens **离开地球** with eight NASA excerpts and five shots totaling 15 seconds. Press Space to play. Select shot 02, click **编辑** (Edit), enter **金黄色的太阳耀斑** (golden solar flare) and save. The new shot should show the Sun. Press Ctrl+Z to undo.

To change where a shot starts or how long it lasts, choose **调整剪点** (Trim). Choose **导出 MP4** (Export MP4) to render the cut, then save the finished video.

## Edit your own footage

1. Choose **导入素材** (Import) and **新建项目并导入** (Create project and import) to keep your videos separate from the demo. You can also drop files on the editor. Indexing runs on the CPU.
2. Paste one visual description per line. Append `@seconds` to override the three-second default. For example, on the sample footage try the following lines.

```text
绿色极光 @3
穿白色宇航服的宇航员 @2.5
金黄色的太阳耀斑 @4
```

3. Use **按脚本选镜** (Match shots to script) to match the storyboard. Drag rows to reorder them. Select a shot and click a thumbnail to swap just that shot. Click **调整剪点** to trim. The speaker button controls preview and export audio.
4. **导出 MP4** renders a local copy. Save the video and optionally the JSON cut list with source names and in/out times. The list is a reference for finishing work. Framepick cannot import that list as a project.

## Scope and storage

- Up to 60 videos per project, each at most 1 GB and 30 minutes. Formats include MP4, MOV, M4V, MKV, WebM and AVI with compatible codecs. Up to 40 shots, 0.5–60 seconds each. Short sources limit actual duration.
- [SigLIP 2](https://arxiv.org/abs/2502.14786) compares text to sampled frames. Neighboring frames and repeated regions influence the ranking. It can miss fast actions and small objects. It cannot verify whether a scene exists, interpret dialogue or generate new footage.
- Preview and export use local H.264 copies. Output is 24 fps with AAC, 1280×720, 720×1280 or 720×720, with padding to preserve framing. Original files remain unchanged. Cuts may pause briefly during interactive preview.
- If an older preview is missing its final frame, import the original video again and select the new copy. Existing timelines keep their old previews, so reimporting uses additional disk space.
- The service listens only on loopback and is intended for a single trusted machine. Imported videos go to the local service. After setup the editor needs no external service. The project list and timelines live in browser site storage. Use the same browser profile, hostname and port. Clearing site data loses edits.
- By default `.framepick/data/` holds weights, previews, thumbnails, embeddings and exported MP4s. Removing a source from a project leaves its index on disk. To keep generated files in a folder under your home directory, set `$env:FRAMEPICK_RUNTIME = Join-Path $HOME 'FramepickData'` before launch. A machine-local `.runtime-root` file can set the same preference. Use Ctrl+C in the launch terminal to stop.
- If setup is interrupted, rerun the command. [Quantized ONNX weights](https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX) are pinned by revision and checked by SHA-256. Run `python -B -X utf8 launch.py --prepare` to prepare without starting the editor. Use `--port 7855` if the default port is occupied.

Framepick selected and edited the [NASA source footage](demo/sources.md) for this demonstration. NASA did not review or endorse the edit and is not responsible for its accuracy. The [independent test video](docs/blind-sources.md) uses footage from the National Park Service.

[Verification and independent footage test](docs/verification.zh-CN.md) · [Research and alternatives](docs/research.zh-CN.md)
