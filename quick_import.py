import re


FIELD_ALIASES = {
    "category": ["方向", "类别", "分类", "研究方向"],
    "question": ["问题", "想验证的问题", "实验问题", "假设"],
    "evidence": ["结果", "结果证据", "做成了什么", "实验过程", "过程与结果"],
    "liked": ["喜欢", "喜欢的部分", "优点"],
    "disliked": ["不足", "不喜欢", "不喜欢或怀疑什么", "怀疑与不足", "局限"],
    "productivity": ["生产力", "现实价值", "生产力与现实价值", "生产力和现实价值"],
    "reference_notes": ["论文", "文献", "参考文献", "参考资料", "论文与文献"],
    "next_action": ["下一步", "下一步行动", "决定", "去留决定", "结论"],
    "interest": ["兴趣", "兴趣评分", "评分"],
    "hours": ["时间", "投入时间", "耗时"],
}

ALIAS_TO_FIELD = {
    alias: field
    for field, aliases in FIELD_ALIASES.items()
    for alias in aliases
}

LABEL_SEPARATOR = re.compile(r"^([^:：]{1,30})[:：]\s*(.*)$")
ARXIV_ID = re.compile(r"^(?:arxiv:)?(\d{4}\.\d{4,5}(?:v\d+)?)$", re.IGNORECASE)
DOI = re.compile(r"^(?:doi:\s*)?(10\.\d{4,9}/\S+)$", re.IGNORECASE)


def normalize_label(text: str) -> str:
    return re.sub(r"^[#*\-\s]+|[#*:\s：]+$", "", text).strip()


def normalize_paper_url(raw: str) -> str | None:
    value = raw.strip()
    if not value:
        return None

    if value.startswith(("http://", "https://")):
        return value
    if value.startswith("www."):
        return f"https://{value}"

    arxiv_match = ARXIV_ID.match(value)
    if arxiv_match:
        return f"https://arxiv.org/abs/{arxiv_match.group(1)}"

    doi_match = DOI.match(value)
    if doi_match:
        return f"https://doi.org/{doi_match.group(1)}"

    return None


def parse_paper_entries(text: str) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip().lstrip("-•* ").strip()
        if not line:
            continue

        if "|" in line:
            title, raw_link = line.split("|", 1)
        elif "\t" in line:
            title, raw_link = line.split("\t", 1)
        else:
            title, raw_link = "", line

        url = normalize_paper_url(raw_link)
        if not url:
            continue

        title = title.strip() or raw_link.strip()
        entries.append((title, url))

    return entries


def parse_quick_note(raw: str) -> dict:
    result = {
        "name": "",
        "category": "",
        "question": "",
        "evidence": "",
        "liked": "",
        "disliked": "",
        "productivity": "",
        "reference_notes": "",
        "next_action": "",
        "interest": 0.0,
        "hours": 0.0,
    }
    collected = {field: [] for field in result}
    current_field: str | None = None
    fallback_lines: list[str] = []

    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line:
            if current_field:
                collected[current_field].append("")
            continue

        if line.startswith("# ") and not result["name"]:
            result["name"] = line[2:].strip()
            continue

        without_heading = re.sub(r"^#{2,6}\s*", "", line).strip()
        heading_label = normalize_label(without_heading)
        if heading_label in ALIAS_TO_FIELD:
            current_field = ALIAS_TO_FIELD[heading_label]
            continue

        match = LABEL_SEPARATOR.match(without_heading)
        if match:
            label = normalize_label(match.group(1))
            field = ALIAS_TO_FIELD.get(label)
            if field:
                current_field = field
                value = match.group(2).strip()
                if value:
                    collected[field].append(value)
                continue

        if current_field:
            collected[current_field].append(raw_line.rstrip())
        else:
            fallback_lines.append(line)

    for field in ("category", "question", "evidence", "liked", "disliked",
                  "productivity", "reference_notes", "next_action"):
        value = "\n".join(collected[field]).strip()
        if value:
            result[field] = value

    if not result["name"]:
        result["name"] = fallback_lines[0][:80] if fallback_lines else "快速导入实验"

    if not result["category"] and fallback_lines:
        result["category"] = fallback_lines[1][:80] if len(fallback_lines) > 1 else ""

    interest_text = "\n".join(collected["interest"])
    interest_match = re.search(
        r"([0-9]+(?:\.[0-9]+)?)\s*(?:/\s*10)?",
        interest_text,
    )
    if interest_match:
        result["interest"] = min(10.0, float(interest_match.group(1)))

    hours_text = "\n".join(collected["hours"])
    hours_match = re.search(r"[0-9]+(?:\.[0-9]+)?", hours_text)
    if hours_match:
        result["hours"] = float(hours_match.group(0))

    return result
