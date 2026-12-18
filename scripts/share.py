"""Build a redistributable ZIP from the skill's public files only."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

FILES = ("LICENSE", "SKILL.md", "agents/openai.yaml", "scripts/collage.py", "scripts/share.py")
GUIDE = """2K 自动拼图  |  collage-2k

将一张或多张图片排成任意比例，默认输出 2560×1440。可批量传图。
先解压压缩包，找到包含 SKILL.md 的 collage-2k 文件夹。

用 Codex
将解压后的文件夹交给 Codex，告诉它：
“请帮我安装这个 collage-2k 技能，检查 Python 和 Pillow 依赖，然后验证能否使用。”
也可以自己把整个 collage-2k 文件夹放进 Codex 用户技能目录
（通常是 ~/.codex/skills/，若设置了 CODEX_HOME，则放在该目录的 skills 下）。
如有同名文件夹，请先核对版本。新开对话后发送图片，试试下面三种说法。

  用 $collage-2k 把这批照片排满一张 21:9 的宽图。
  把这张横图做成 9:16，保留全景，下面放角色特写，只裁原图。
  做成 4:5，有生图权限和额度就补一张背影角色的正面近景，否则用原图特写。

使用 Codex 时，生图依赖接收方的工具、授权和额度。没有生图权限也能本地拼图。
生成的正脸或远景人物细节属于 AI 推演。不会随压缩包分享账号、凭证或素材。

直接运行脚本
需要 Python 3.10 或更高版本。进入解压后的 collage-2k 目录，打开终端。
以下示例假设你把原图放在同级的“照片”文件夹里。若使用 python3，请相应替换 python。

  python -m pip install "Pillow>=11"
  python scripts/collage.py "../照片" -o "../拼图.png"

也可以一次指定多个文件。文件夹只读取第一层，输出文件名须未被占用。
  python scripts/collage.py "1.jpg" "2.png" "3.webp" --ordered --mode fit -o "../完整拼图.png"

比例与补图
  python scripts/collage.py "原图.png" --ratio 9:16 --plan "布局.json" -o "试排.png"
  python scripts/collage.py "原图.png" --ratio 9:16 --focus 1.1 0.3 0.4 --zoom 1.1 3 --insert 1.2 "补图.png" -o "成图.png"

--ratio 接受宽:高，如 16:9、21:9、9:16、3:4、1:1。默认长边约 2560 像素。
--size 1080x1920 指定准确尺寸，和 --ratio 二选一。
--list files.txt 批量读取 UTF-8 清单，每行一个文件路径，相对清单位置解析。
--mode auto 默认单图保留全景，多图允许少量裁边。较大空位自动截取局部特写。
--mode details 保留每张主图，空隙放特写。--mode fit 完整显示并用深灰补边。
--mode blur 虚化补边。--mode fill 居中裁边铺满。--ordered 保留阅读顺序。

独立脚本只处理本地图片。布局.json 里的 slot 编号形如 1.1，表示第 1 张原图的第 1 个特写。
请用试排实际存在的编号。.0 为主图，不能被替换。--focus 的两个数字为从左、从上量的相对位置，
取值 0 到 1。--zoom 指定放大倍数。--insert 可以放入自己准备好的参考图或生成图。
HEIC / HEIF 文件可能另需 python -m pip install pillow-heif。
脚本在本地处理图片。分享技能时只需转发 ZIP，不需要附上照片。
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    dest = parser.parse_args().output
    if dest.suffix.lower() != ".zip":
        parser.error("Choose a .zip output")
    root = Path(__file__).resolve().parents[1]
    content = {"collage-2k/" + name: (root/name).read_bytes() for name in FILES}
    content["使用说明.txt"] = GUIDE.replace("\n", "\r\n").encode("utf-8-sig")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(dest, "x", compression=ZIP_DEFLATED) as z:
        for name, data in content.items():
            z.writestr(name, data)
    with ZipFile(dest) as z:
        if z.testzip() is not None or set(z.namelist()) != set(content):
            raise ValueError("ZIP verification failed")
    print(dest.resolve(), dest.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
