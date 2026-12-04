# Shadowline

面向 **惠普暗影精灵笔记本 + RTX 5070 Ti** 的本地 AI 视频框架。

出片顺序参考 [LibTV](https://www.liblib.tv) 的画布方法：定调、定版、九宫格、clean、单镜、终剪。生成不走 LibTV 云端，也不调用它的 API。权重跑在你自己的 ComfyUI 上。

这个仓库 **不包含模型权重**，也 **不会在烟测里占用显卡**。烟测只检查计划、显存判定、提示词和工作流是否自洽。

## 先看清这张卡

暗影精灵上的 **RTX 5070 Ti 是笔记本芯片：12GB GDDR7，5888 CUDA，192-bit，大约 140W**。桌面版 5070 Ti 才是 16GB、8960 CUDA。两张卡不能套用同一套模型。

LibTV Desktop 的本地模型（公开资料里的 MiniMax H3）要求至少 **16GB 独显 + 32GB 内存**。这台笔记本默认不要上。

| 模型 | 这台 12GB 笔记本 | 说明 |
| --- | --- | --- |
| Wan 2.2 TI2V-5B | 默认 | 文生和图生同一套，Apache-2.0。480p 试错放得下，720p 贴边 |
| Wan 2.2 A14B Q4 | 只做单镜对比 | 量化加卸载，会热、会慢 |
| FramePack | 备选，未接入默认管线 | 低显存延长一张定版图 |
| LTX-2.3 | 不建议 | 16GB 卡上的公开测量峰值约 15GB，还带声音 |
| HunyuanVideo 1.5 | 不建议 | 官方卸载门槛约 14GB，许可还有地区限制 |
| MiniMax H3 | 不跑 | LibTV 桌面本地档，16GB 起 |

时间是估算：用公开的 16GB 卡耗时，乘这台笔记本大约 2.1 倍的功耗和核心差。不是在你的机器上实测的成绩。

## 管线

```text
一句话
  → 定调（锁质感）
  → 角色 / 场景 / 道具定版句
  → 九宫格故事板（短句 6 镜，长句 9 镜）
  → clean（去掉格号、箭头，只留单镜）
  → Wan 单镜（先 480p）
  → 抽帧自查
  → ffmpeg 交叉淡化终剪
```

细节和不能破的规则在 [PIPELINE.md](PIPELINE.md)。

## 烟测

不需要显卡，不需要 ComfyUI。

```bash
cd shadowline
python3 -m shadowline smoke
python3 -m unittest discover -s tests -v
```

Windows：

```powershell
py -3 -m shadowline smoke
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap-omen.ps1
```

`doctor` 会读 `nvidia-smi`。没有 NVIDIA 驱动时仍然可以排计划，它会说明出片要换到笔记本上。

## 常用命令

```bash
python3 -m shadowline doctor
python3 -m shadowline plan --brief "雨夜里，一个人关上笔记本" --out project.json
python3 -m shadowline workflow --brief "雨夜里，一个人关上笔记本" --shot shot_01 --out shot_01.json
```

`project.json` 里有每镜的 clean 提示词、种子、分辨率、预估秒数，以及一条 ffmpeg 终剪命令。`shot_01.json` 是 ComfyUI API 格式。节点名按 2026 年 12 月常见的 Wan 2.2 模板来写。如果你的 ComfyUI 改过类名，用模板里的节点换掉同名 `class_type`，不要改提示词和种子。

## 在暗影精灵上出片

1. 安装支持 Blackwell 的 NVIDIA 驱动，以及带 CUDA 的 PyTorch（笔记本是 sm_120，旧的 cu121 包经常直接拒绝加载）。
2. 安装 [ComfyUI](https://github.com/comfyanonymous/ComfyUI)。确认版本够新，模板库里能搜到 Wan 2.2 5B。
3. 权重文件名以你本机模板为准。`catalog.json` 里的文件名是常见模板名，不是下载脚本。5B 这一套大约 17GB，先留出磁盘。
4. 先跑 `draft`：832×480，大约 2 秒，20 步。九个镜头都过了，再考虑 `balance`（720p，贴着 12GB）。
5. 生成时插电、垫高进风口，关掉浏览器和游戏。140W 闷在桌布上会降频，预估时间就不再成立。
6. 每镜看开头、中间、结尾三帧。角色或场景漂了，就回到定版句，不要直接把 14B 档开起来硬跑。
7. 镜头文件放到 `shots/shot_01.mp4` 这种路径后，执行计划里的 ffmpeg 命令。需要本机有 ffmpeg。

## 仓库里有什么

```text
catalog.json          硬件、模型、档位、分镜节拍
shadowline/           Python 包：plan / workflow / doctor / smoke
scripts/bootstrap-omen.ps1
PIPELINE.md           给自己或 Agent 用的铁律
tests/test_smoke.py
```

交互式拆镜台和这个包用同一份 `catalog.json`。预览里改硬件档位，看到的显存判定和这里的 `plan` 一致。

## 许可

框架代码是 MIT。模型权重不在仓库里，各自遵循 Wan、腾讯混元、Lightricks、MiniMax 的许可。不要把这个仓库当成 LibTV 的客户端。
