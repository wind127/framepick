# 拾镜 Framepick｜为什么押注可修改的本地 AI 粗剪

调研日期为 2026 年 12 月 27 日。

旅行回来，想剪出「清晨的站台 → 车窗外的田野 → 傍晚的海边」。故事只占三行，找齐三个镜头却可能要拖完几十条视频。**我押注，到 2028 年底，按文字描述从实拍素材中挑出镜头、排成可逐段修改的初稿，会成为主流剪辑工具的常见入口。** 拾镜把这件事放在本机做。假如第二镜挑成了公路，用户可以只换这一镜，保留喜欢的开头和结尾。

## 三个方向，为什么选粗剪

判断依据有三个。普通电脑能否完成一次完整操作，用户能否立刻看出错在哪里，修正一次错误要付出多少代价。

| 方向 | 技术进展 | 今天交给用户的难点 |
| --- | --- | --- |
| 端侧按分镜剪实拍视频 | [SigLIP 2 论文](https://arxiv.org/abs/2502.14786)（2025-02-20）展示了多语言图文检索能力。[CutClaw](https://arxiv.org/abs/2603.29664)（2026-03-31）进一步研究如何按指令和音乐节奏把数小时素材剪成短片。 | 单帧容易把「上车」和「下车」看成同一件事。先让人看到候选片段，错了可以就地改选。 |
| 开放词汇视频分割 | [Meta 发布 SAM 3.1](https://ai.meta.com/blog/segment-anything-model-3/)（2026-03-27），可按文字指定对象并持续跟踪，一次前向计算最多跟踪 16 个对象。 | 适合局部调色或遮挡。官方每秒 32 帧的结果来自单张 H100、目标数量中等的视频，不能据此承诺普通笔记本实时运行。漏掉一帧也可能需要手工修补。 |
| 个性化跨应用智能体 | [iOSWorld 评测](https://arxiv.org/abs/2606.09764)（2026-06-08）在 26 个模拟应用里设计了 133 个任务。论文中综合表现最好的配置在跨应用任务上只完成了 37%。 | 让助手按个人习惯查行程、协调日历很有价值，但需要多处授权，写错日程也比换错镜头更难发现。该数字只适用于论文的测试条件。 |

## 哪些能力已经进入产品

[Google Photos 在 2026-12-01 介绍的 Video Maker](https://blog.google/products-and-platforms/products/photos/google-photos-video-maker/) 能按描述找照片和视频，让人挑选素材，还能跟随音乐节拍调整剪辑。[Adobe Premiere 的媒体搜索指南](https://helpx.adobe.com/premiere/desktop/organize-media/file-organization/search-for-media-using-ai-powered-media-intelligence.html)（2026-12-02 更新）则明确说明，画面分析与搜索均留在本机，视觉搜索当时只支持英语，用户可把匹配点拖进时间线。

这两条路径正在接近。消费端让更多人习惯用一句话找素材，专业端保留了对原片和剪点的控制。拾镜要验证的是，把中文分镜、自动组接和逐镜改选放进同一个本地流程，能否让第一次动手剪片的人更快拿到满意的初稿。

## 开工前的 GitHub 对照

在 GitHub 仓库搜索中使用以下查询，兼顾活跃度和相似度。

```text
video search semantic stars:>50 pushed:>2026-04-01
video search local stars:>100 pushed:>2026-05-01
video editing AI stars:>500 pushed:>2026-05-01
```

Star 数取自当日北京时间 12:52 的 GitHub REST API。更新日期按默认分支可核实的最近功能或修复提交记录，采用 UTC，均为 2026 年。演示与上手步骤依据项目说明，未逐一安装测评。

| 仓库及 Star 数 | 实质更新 | 面向谁、如何试用 | 拾镜借鉴与取舍 |
| --- | --- | --- | --- |
| [OpenMontage](https://github.com/OpenMontageInc/OpenMontage) · 91,254 | [12-24 修复场景参数校验](https://github.com/OpenMontageInc/OpenMontage/commit/cdf36a075870201b164c1d865c00dbf7243c9ac0) | 面向整片制作，有动态分镜演示。准备 Python、Node.js、FFmpeg 和 AI 编程助手后运行安装命令。 | 借鉴逐镜确认，省去创作者配置编程助手的步骤。 |
| [VideoHighlighter](https://github.com/Aseiel/VideoHighlighter) · 564 | [12-22 支持 RF-DETR 检测器](https://github.com/Aseiel/VideoHighlighter/commit/9a8eb9d6b1826c76f1be9028426b725722933e65) | 适合从长视频找事件和高光，可看时间轴演示视频，Windows 有安装包。 | 保留预览复核，让用户直接写想要的画面，无需选择检测器。 |
| [VideoSeek](https://github.com/6v17/VideoSeek) · 150 | [12-18 加入网页时间轴原型](https://github.com/6v17/VideoSeek/commit/767cb146039123c5c01810f0b5768ed78d6114e9) | 面向素材库和后期团队。按图文指南导入模型与 FFmpeg，同步后可搜画面、字幕并导出 MP4 或剪辑工程。 | 与拾镜最接近。拾镜把多行描述一次排成初稿放在首位，暂不覆盖专业工程交接。 |
| [MaterialSearch](https://github.com/chn-lee-yumi/MaterialSearch) · 2,019 | [03-19 增加停止扫描](https://github.com/chn-lee-yumi/MaterialSearch/commit/838e6a6a076036729d4ddd841e813d41a8d621c3) | 适合管理本地图片和视频，有中文视频教程、含模型的 Windows 包及 Docker 镜像。 | 借鉴低门槛启动，把查到的片段直接用于粗剪。9 月的推送只增添了赞助链接。 |

## 当前版本能判断什么

拾镜在 CPU 上运行量化的 SigLIP 2 Base Patch16 224 ONNX 双塔模型。图像和文字分别编码，每行分镜与采样画面比对，附近几帧也参与打分。组接时尽量避开重复片段，用户可改选、微调剪点，再导出 MP4。画面来自原视频，不生成新镜头。当前版本没有复现 CutClaw 的音乐同步功能，也不根据对白选片。

检索排名只回答「现有素材里哪个更像」。如果没拍海边，排第一的也可能是河流。短促动作、小物体和抽象情绪尤其需要预览确认。第一次处理长素材的等待时间，以及用户纠错所花的时间，都会影响实际收益。

## 两年后怎样判定押注是否成立

到 **2028 年 12 月 27 日**，复查 Google Photos、Apple 照片、剪映、Adobe Premiere 和 DaVinci Resolve 的公开正式版。若至少三款能按文字从用户实拍视频中自动选段、排成多镜头初稿，并允许单独更换其中一段，且至少一款明确支持断网完成选段与组接，预测成立。缺任一条件就算落空。只支持关键词检索、整片重新生成或邀请测试的功能不计入。

这个标准衡量的是产品功能覆盖。Star 数和功能发布都无法说明多少人经常使用。如果云端服务长期占优，或逐镜纠错比手动挑选还慢，本地粗剪可能仍只适合少数工作流程。
