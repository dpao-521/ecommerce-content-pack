"""Generate and render a monthly commerce content pack."""

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator


SKILL = Path(__file__).resolve().parent.parent
SCHEMA_PATH = SKILL / "references" / "pack.schema.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def parse_day(value, label):
    try:
        day = date.fromisoformat(value)
        if day.isoformat() == value:
            return day
    except ValueError:
        pass
    raise ValueError(f"{label} 必须是有效的 YYYY-MM-DD 日期。")


def parse_month(value):
    if re.fullmatch(r"(?!0000)[0-9]{4}-(0[1-9]|1[0-2])", value):
        return date.fromisoformat(f"{value}-01")
    raise ValueError("月份必须是有效的 YYYY-MM 值。")


def validate_pack(pack):
    validator = Draft202012Validator(read_json(SCHEMA_PATH))
    error = next(validator.iter_errors(pack), None)
    if error:
        location = ".".join(str(part) for part in error.absolute_path) or "素材包"
        raise ValueError(f"{location} 格式有误。{error.message}")

    for collection in (pack["facts"], pack["research_notes"], pack["pending"]):
        if any(not value.strip() for value in collection):
            raise ValueError("商家事实、调研说明和待确认清单中的条目须填写内容。")
    if not pack["merchant"].strip() or not pack["facts"] or not pack["entries"]:
        raise ValueError("请填写商家名称、至少一条已确认事实和至少一条成稿。")
    if not pack["research"] and not pack["research_notes"]:
        raise ValueError("没有同行样本时，请在 research_notes 说明调研缺口。")

    parse_month(pack["month"])
    used_ids = set()
    for item in pack["entries"]:
        item_id = item["id"]
        if not re.fullmatch(r"item-[0-9]{2,}", item_id) or item_id in used_ids:
            raise ValueError(f"无效或重复的成稿编号 {item_id!r}，例 item-01。")
        used_ids.add(item_id)
        if str(parse_day(item["date"], item_id))[:7] != pack["month"]:
            raise ValueError(f"{item_id} 的发布日期超出 {pack['month']}。")
        if any(not item[field].strip() for field in ("product", "format", "title", "body")):
            raise ValueError(f"{item_id} 须填写商品、形式、标题与成稿。")

    for sample in pack["research"]:
        parse_day(sample["observed_on"], "样本查看日期")
        if any(not sample[field].strip() for field in ("source", "metrics", "finding")):
            raise ValueError("同行样本须填写出处、可见互动情况与写法观察。")
    for item in pack["auxiliary"]:
        if not item["title"].strip() or not item["body"].strip():
            raise ValueError("辅助素材须填写标题和正文。")


def one_line(value):
    return " ".join(value.splitlines()).strip()


def bullets(values):
    return "\n".join(f"- {one_line(value)}" for value in values) or "暂无。"


def render_pack(pack):
    first_day = parse_month(pack["month"])
    schedule = [
        "| 日期 | 渠道 | 商品 | 形式 | 标题 | 状态 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    weeks = {}
    counts = Counter()
    for item in sorted(pack["entries"], key=lambda item: (item["date"], item["id"])):
        day = date.fromisoformat(item["date"])
        week = (day.day - 1 + first_day.weekday()) // 7 + 1
        filename = f"{week:02d}-第{week}周.md"
        item_id = item["id"]
        cells = [one_line(item[key]).replace("|", "\\|") for key in ("date", "platform", "product", "format")]
        title = one_line(item["title"]).replace("|", "\\|")
        cells.extend([f"{title} [成稿]({filename}#{item_id})", item["status"]])
        schedule.append("| " + " | ".join(cells) + " |")
        counts[item["platform"]] += 1
        weeks.setdefault(filename, [f"# 第 {week} 周"]).append(
            f"## {item_id}\n\n**{one_line(item['title'])}**\n\n"
            f"{item['date']} · {item['platform']} · {item['status']}\n\n{item['body'].strip()}"
        )

    sources = [
        f"{sample['platform']} · {sample['observed_on']} · {sample['metrics']}。"
        f"{sample['finding']}。{sample['source']}"
        for sample in pack["research"]
    ]
    platform_counts = "、".join(f"{platform} {count} 条" for platform, count in counts.items())
    cover = [
        f"# {one_line(pack['merchant'])} · {pack['month']} 素材包",
        f"共 {len(pack['entries'])} 条成稿（{platform_counts}）。",
        "## 发布排期",
        "\n".join(schedule),
        "## 已知商家事实",
        bullets(pack["facts"]),
        "## 同行调研",
        bullets(sources + pack["research_notes"]),
        "## 待确认",
        bullets(pack["pending"]),
    ]
    files = {filename: "\n\n".join(sections) + "\n" for filename, sections in weeks.items()}
    if pack["auxiliary"]:
        cover.append(f"[辅助素材（{len(pack['auxiliary'])} 项）](90-辅助素材.md)")
        sections = ["# 辅助素材"]
        for item in pack["auxiliary"]:
            sections.append(f"## {one_line(item['title'])}\n\n{item['status']}\n\n{item['body'].strip()}")
        files["90-辅助素材.md"] = "\n\n".join(sections) + "\n"
    files["00-交付说明.md"] = "\n\n".join(cover) + "\n"
    files["素材包.json"] = json.dumps(pack, ensure_ascii=False, indent=2) + "\n"
    return files


def write_pack(pack, output):
    validate_pack(pack)
    files = render_pack(pack)
    output.mkdir(parents=True)
    try:
        for filename, contents in files.items():
            (output / filename).write_text(contents, encoding="utf-8")
    except (OSError, KeyboardInterrupt):
        shutil.rmtree(output)
        raise


def generate_pack(brief_path, month, search):
    parse_month(month)
    brief = brief_path.read_text(encoding="utf-8").strip()
    if not brief:
        raise ValueError("商家简报为空。")
    if not shutil.which("codex"):
        raise ValueError("找不到 codex 命令。请先安装并登录 Codex CLI。")
    rules = "\n\n".join(
        (SKILL / name).read_text(encoding="utf-8")
        for name in ("SKILL.md", "references/platforms.md", "references/deliverables.md")
    )
    research = (
        "只使用公开网页搜索调研。遇到打不开的页面，在 research_notes 记录缺口。"
        if search else "本次调研仅使用简报里的同行资料，缺少样本时在 research_notes 说明。"
    )
    prompt = (
        f"制作 {month} 的月度素材包。最终响应必须符合给定 JSON Schema。"
        "提供逐条成稿，标题、详情、团购、海报和评论回复可按简报需要放在 auxiliary。"
        "按简报指定数量生成，辅助素材独立计数。用用户提供的事实与公开可见证据。"
        "只输出 JSON，由本地程序保存和排版。只读资料，勿发布、发消息或写文件。\n"
        f"{research}\n\n工作流与交付约定\n{rules}\n\n商家简报\n{brief}\n"
    )
    with TemporaryDirectory(prefix="ecommerce-codex-") as directory:
        result_path = Path(directory) / "result.json"
        research_flags = ["--search"] if search else ["-c", 'web_search="disabled"']
        command = [
            "codex", "-a", "never", *research_flags, "exec", "--sandbox", "read-only",
            "--skip-git-repo-check", "--ephemeral", "--ignore-user-config", "--output-schema", str(SCHEMA_PATH),
            "--output-last-message", str(result_path), "-",
        ]
        try:
            subprocess.run(command, input=prompt, encoding="utf-8", cwd=directory,
                           stdout=subprocess.DEVNULL, check=True)
        except subprocess.CalledProcessError as error:
            raise ValueError(f"Codex 生成失败（退出码 {error.returncode}）。") from error
        pack = read_json(result_path)
    if isinstance(pack, dict) and pack.get("month") != month:
        raise ValueError("Codex 返回的素材包月份与 --month 不一致。")
    return pack


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    render = commands.add_parser("render", help="校验已有 JSON 并导出 Markdown 月包")
    render.add_argument("pack", type=Path)
    generate = commands.add_parser("generate", help="用 Codex 根据简报生成并导出月包")
    generate.add_argument("brief", type=Path)
    generate.add_argument("--month", required=True, help="排期月份（YYYY-MM）")
    generate.add_argument("--no-search", action="store_true", help="调研仅使用简报所附样本")
    for command in (render, generate):
        command.add_argument("--out", required=True, type=Path, help="一个尚不存在的输出目录")

    args = parser.parse_args()
    try:
        if args.out.exists() or args.out.is_symlink():
            raise ValueError(f"输出目录已存在，请选一个新目录。{args.out}")
        pack = read_json(args.pack) if args.command == "render" else generate_pack(args.brief, args.month, not args.no_search)
        write_pack(pack, args.out)
    except (ValueError, OSError) as error:
        parser.exit(1, f"错误。{error}\n")
    print(args.out / "00-交付说明.md")


if __name__ == "__main__":
    main()
