# Collage 2K · 自定义比例拼图

把一张横图做成竖版，先保留完整全景，再把灯塔、帆船和落日分别拉近。也可以把一批横竖照片拼满同一张画布。

**[下载技能 ZIP](https://github.com/sxb26/collage-2k/releases/latest/download/collage-2k.zip)** · [查看发布记录](https://github.com/sxb26/collage-2k/releases) · [反馈问题](https://github.com/sxb26/collage-2k/issues)

A local Python CLI and a Codex skill for making collages at any aspect ratio. Keep the whole scene and use close-ups to fill the remaining space. No API key is needed for cropping or layout.

<table>
<tr><th width="65%">原画 16:9 与宽幅 21:9</th><th width="35%">竖版 9:16</th></tr>
<tr><td><img src="examples/harbor.png" alt="海港全景，左侧灯塔，右侧帆船"><br><img src="examples/wide.png" alt="右侧增加灯塔和帆船特写"></td><td><img src="examples/portrait.png" alt="上方保留海港全景，下方是灯塔、帆船和落日特写"></td></tr>
</table>

示例用同一幅原创插画和指定的取景中心生成，全程本地裁切。可运行 `python examples/render.py demo` 在新目录中复现。

## 在 Codex 中使用

下载并解压 [collage-2k.zip](https://github.com/sxb26/collage-2k/releases/latest/download/collage-2k.zip)。把里面的 `collage-2k` 文件夹交给 Codex，告诉它「安装这个技能并检查 Python 和 Pillow 依赖」。也可将整个文件夹放进 `~/.codex/skills/`，自定义了 `CODEX_HOME` 时放进该目录下的 `skills`。新开对话，上传图片，试试以下说法。

> 用 $collage-2k 把这张横图转成 9:16。保留完整全景，再给灯塔、帆船和太阳各一个特写。只用原图。

> 把这 10 张图排成 21:9，尽量少裁边。按文件名顺序阅读。

> 做成 4:5，保留全景。如果可以生图，把背影角色的正面近景放进一格，其他格子用原图裁切。

## 本地运行 · Quick start

使用 Python 3.10+ 和 Pillow 11+。在仓库根目录运行以下命令。命令行独立可用，不需要 Codex 账号。

```bash
python -m pip install -r requirements.txt
python scripts/collage.py examples/harbor.png --ratio 9:16 -o portrait.png
python scripts/collage.py examples/harbor.png --ratio 9:16 --focus 1.1 .17 .36 --zoom 1.1 1.4 --focus 1.2 .81 .65 --zoom 1.2 1.85 --focus 1.3 .66 .41 --zoom 1.3 2 -o harbor-detail.png
```

批量输入可以用文件夹、多个文件路径，或 UTF-8 清单。清单每行一个路径，相对于清单所在目录。文件夹仅读取本层，按文件名自然排序。输出请放在输入目录之外，脚本拒绝覆盖已有文件。

```bash
python scripts/collage.py photos --ratio 21:9 -o wide.png
python scripts/collage.py --list files.txt --size 1080x1920 --ordered --mode fit -o frames.png
```

| 参数 | 用途 |
| --- | --- |
| `--ratio 9:16` | 竖图 1440×2560。未指定时为 16:9。长边约 2560，21:9 为 2562×1098 |
| `--size 1080x1920` | 精确指定像素，与比例参数二选一 |
| `--mode auto` | 默认保留单图全景，多图允许少量裁边，大空隙用局部特写填充 |
| `--mode details` | 保留每张主图，空余区域放特写 |
| `--mode fit` | 完整显示并用深灰补边，适合文字和分镜 |
| `--mode fill` / `blur` | 居中裁满或虚化补边 |
| `--ordered` | 按输入顺序从左到右、从上到下阅读 |
| `--plan layout.json` | 记录每格位置和裁切范围，便于精调 |
| `--focus 1.1 .2 .4` | 第一张图的第一格特写，中心位于原图左起 20%、上起 40% |
| `--zoom 1.1 3` | 将该特写相对铺满放大三倍 |
| `--insert 1.2 closeup.png` | 用已有图片替换某一格特写。以布局文件实际编号为准，主图不能替换 |

## 图片来源与限制

- 本地脚本不联网。自动特写按局部对比度取景，无法判断谁是故事主角。重要人物可手动指定中心和倍率。
- AI 补图由宿主在具备权限和额度时调用生图工具，可能需要向该工具提交参考图。想只用原图就明确说「仅裁切」。生成的正脸和模糊处细节属于创作推演。
- 动图只用首帧，HEIC 可能需要安装 `pillow-heif`。画布最大 4000 万像素，每边不超过 65535 像素。拼入的图越多，每张图能展示的细节越少。

## 测试与分发

```bash
python -m unittest discover -s tests
python scripts/share.py -o dist/collage-2k.zip
```

分享包只含技能、脚本、中文使用说明和许可证。欢迎提交 Issue，附上输入张数、宽高比、运行命令和可公开的示例图。请勿附上私人照片、密钥或账号信息。

[MIT License](LICENSE) · Copyright © 2026 Collage 2K contributors
