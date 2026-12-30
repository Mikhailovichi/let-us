"""Validate the repository's restricted YAML dialect and build a script-free ZIP."""
import argparse
import io
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "let-us-talk"
OUTPUT = ROOT / "dist/workbuddy" / (NAME + ".zip")
WORKBUDDY_SPECS = {
    "let-us-talk": {
        "intro": ("WorkBuddy 版默认由当前会话主持。先问用户想当场做单模型红蓝自审，还是要一张手动第二意见卡。"
                  "需要其他伙伴时，确认人选、角色和分享范围。参见 @references/protocol.md 和 @references/backends.md。"
                  "后续接入获授权的只读 MCP 并核验两路回复后，才可升级为自动双模。"),
        "portable_refs": {"backends.md"},
        "raw_refs": {"protocol.md"},
    },
    "let-us-work": {
        "intro": ("WorkBuddy 纯对话版聚焦任务拆解、文件边界、依赖排序和独立复核清单。"
                  "可承接 @references/decision-brief.md，需要真正执行代码或独立审稿时，按 @references/adapters.md 交由外部执行者与审稿者。"),
        "portable_refs": {"adapters.md"},
        "raw_refs": {"decision-brief.md"},
    },
}
META = {"display_name", "display_name_en", "description_zh", "description_en",
        "examples_zh", "examples_en", "version", "author"}
PRIVATE = re.compile(
    r"(?i)(?:/(?:users|home)/[^/\s]+|[a-z]:\\users\\|-----BEGIN [\w ]*PRIVATE KEY-----"
    r"|\b(?:sk-[\w-]{10,}|gh[pousr]_[\w-]{16,}|github_pat_[\w-]+|AIza[\w-]{20,}|AKIA[A-Z0-9]{16})"
    r"|\b(?:10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b"
    r"|\b[\w-]+\.(?:internal|corp|lan|local)\b|(?:--host\s+|ssh\s+|`)[a-z]{2,20}-v?\d{1,3}(?=\s|`|$)|https?://[^/\s@]+@"
    r"|\b(?:[\w-]*api[_-]?key|password|access_token|secret)[\"']?\s*[:=]\s*[\"']?[a-z0-9_./+-]{8,}"
    r"|\bBearer [a-z0-9._-]{10,}|[\w.+-]+@[\w.-]+\.[a-z]{2,})"
)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def public(text, label):
    check(not PRIVATE.search(text), f"Possible private data in {label}")


def scalar(value):
    # JSON double-quoted strings are a subset of YAML scalars.
    if value.startswith('"'):
        value = json.loads(value)
    else:
        check(re.fullmatch(r"[a-z][a-z0-9-]*", value) and
              value not in {"null", "true", "false", "yes", "no", "on", "off"},
              "Quote non-slug scalars")
    check(isinstance(value, str) and value.strip(), "Empty or non-string field")
    return value


def yaml_fields(text):
    """Accept only our mappings, two-space string lists and folded paragraphs."""
    check(not re.search(r"[\x00-\x09\x0b-\x1f]", text), "Invalid YAML control")
    fields = {}
    lines = iter(text.splitlines())
    line = next(lines, None)
    while line is not None:
        match = re.fullmatch(r"([a-z][a-z_-]*):(?: (.+))?", line)
        check(match, "Invalid frontmatter line")
        key, value = match.groups()
        check(key not in fields, "Duplicate field")
        line = next(lines, None)
        block = []
        while line is not None and line.startswith("  "):
            check(line[2:].strip() and line[2] != " ", "Invalid indentation")
            block.append(line[2:])
            line = next(lines, None)
        if value == ">-":
            check(block, "Empty folded scalar")
            fields[key] = " ".join(block)
        elif key == "metadata":
            check(not value and block, "Expected metadata mapping")
            fields[key] = yaml_fields("\n".join(block))
            check(all(isinstance(v, str) for v in fields[key].values()), "Invalid metadata")
        elif key in ("examples_zh", "examples_en"):
            check(not value and block and all(s.startswith("- ") for s in block), "Invalid list")
            fields[key] = [scalar(s[2:]) for s in block]
        else:
            check(value and not block, "Invalid scalar")
            fields[key] = scalar(value)
    return fields


def parse(text, slug, workbuddy=False):
    first, sep, rest = text.partition("\n")
    header, end, body = rest.partition("\n---\n")
    check(first == "---" and sep and end and body.strip(), f"Invalid SKILL.md in {slug}")
    fields = yaml_fields(header)
    required = {"name", "description"}
    if workbuddy:
        check(set(fields) == required | META, "Incomplete WorkBuddy fields")
    else:
        check(required <= set(fields) <= required | {"metadata"}, "Unexpected skill fields")
    check(fields["name"] == slug and len(slug) <= 64 and
          re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug), "Invalid skill name")
    check(len(fields["description"]) <= 1024, "Description too long")
    return fields, body


def validate_sources(root):
    sources = {}
    for directory in sorted((root / "skills").iterdir()):
        if not directory.is_dir():
            continue
        entry = directory / "SKILL.md"
        check(entry.is_file(), "Missing skill entry")
        text = entry.read_text(encoding="utf-8")
        if directory.name in WORKBUDDY_SPECS:
            check(len(text.splitlines()) <= 160, f"Skill {directory.name} exceeds 160 lines")
        sources[directory.name] = parse(text, directory.name)
    check({"let-us-talk", "let-us-work", "orca-flow", "orca-discuss"} <= sources.keys(), "Missing skill")
    for folder in ("skills", "packaging", "tests", "examples"):
        if not (root / folder).exists():
            continue
        for path in (root / folder).rglob("*"):
            check(not path.is_symlink(), "Symlink in source tree")
            if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
                public(path.read_text(encoding="utf-8"), path.relative_to(root))
    for filename in ("README.md", "README.zh-CN.md", "LICENSE", ".gitignore", "AGENTS.md", "STATE.md", ".ws/manifest.toml"):
        if (root / filename).exists():
            public((root / filename).read_text(encoding="utf-8"), filename)
    return sources


def portable(text, replacement=""):
    pattern = r"<!-- local:start -->.*?<!-- local:end -->"
    text, count = re.subn(pattern, replacement, text, flags=re.S)
    check(count == 1 and "<!-- local:" not in text, "Invalid local section")
    return text.strip() + "\n"


def render(fields):
    lines = ["---"]
    for k, v in fields.items():
        if isinstance(v, list):
            lines.append(k + ":")
            lines.extend("  - " + json.dumps(item, ensure_ascii=False) for item in v)
        else:
            lines.append(k + ": " + json.dumps(v, ensure_ascii=False))
    return "\n".join(lines) + "\n---\n"


def files(root, slug=NAME):
    spec = WORKBUDDY_SPECS[slug]
    fields, body = validate_sources(root)[slug]
    meta = yaml_fields((root / "packaging/workbuddy" / f"{slug}.meta.yaml").read_text(encoding="utf-8"))
    check(set(meta) == META and re.fullmatch(r"\d+\.\d+\.\d+", meta["version"]), "Invalid WorkBuddy metadata")
    refs = root / "skills" / slug / "references"
    out = {"SKILL.md": render({**fields, **meta}) + portable(body, spec["intro"])}
    for ref in sorted(spec["raw_refs"]):
        out["references/" + ref] = (refs / ref).read_text(encoding="utf-8")
    for ref in sorted(spec["portable_refs"]):
        out["references/" + ref] = portable((refs / ref).read_text(encoding="utf-8"))
    return out


def verify(buffer, expected, slug=NAME):
    with zipfile.ZipFile(buffer) as package:
        check(sorted(package.namelist()) == sorted(slug + "/" + k for k in expected), "Wrong ZIP layout")
        check(package.testzip() is None, "Corrupt ZIP")
        for name, original in expected.items():
            text = package.read(slug + "/" + name).decode()
            check(text == original, "ZIP content mismatch")
            public(text, name)
            check(not re.search(r"scripts/|\.py\b|python3|room\.json|profile\.json|work_helper|--dry-run|<!-- local:", text),
                  "Local-only instructions in ZIP")
            if name == "SKILL.md":
                parse(text, slug, workbuddy=True)
                for target in re.findall(r"(?:@|\()(references/[\w.-]+)", text):
                    check(target in expected, "Broken reference")


def build(root=ROOT, output=OUTPUT, slug=NAME):
    expected = files(root, slug)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as package:
        for name, content in expected.items():
            info = zipfile.ZipInfo(slug + "/" + name)
            info.external_attr = 0o100644 << 16
            package.writestr(info, content.encode(), compress_type=zipfile.ZIP_DEFLATED)
    verify(buffer, expected, slug)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(buffer.getvalue())
    verify(output, expected, slug)


def build_all(root=ROOT):
    outputs = []
    for slug in WORKBUDDY_SPECS:
        out = root / "dist/workbuddy" / (slug + ".zip")
        build(root, out, slug)
        outputs.append(out)
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Build and verify (also the default)")
    parser.parse_args()
    built = build_all()
    print("Validated all skills and", ", ".join(str(p.relative_to(ROOT)) for p in built))
