from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import (
    V2_SCHEMA_VERSION,
    count_cjk_characters,
    current_timestamp,
    excerpt,
    get_project_root,
    list_text_files,
    reference_analysis_root,
    read_text,
    split_paragraphs,
    top_keywords,
    update_workflow_stage,
    write_json,
)
from scripts.source_assets.source_asset_manifest import build_asset_manifest, write_asset_manifest


def analyze_reference(project_id: str) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    raw_dir = project_root / "references/raw"
    analysis_root = reference_analysis_root(project_root)
    files = list_text_files(raw_dir)
    if not files:
        raise FileNotFoundError("未找到参考作品，请先把 txt 或 md 文件放入 references/raw/。")

    results = []
    report_paths = []
    for file_path in files:
        analysis = _analyze_single_reference(file_path)
        analysis_path = analysis_root / "reports" / f"{file_path.stem}.json"
        write_json(analysis_path, analysis["report"])
        results.append(analysis["report"])
        report_paths.append(analysis_path)

    summary_payload = {
        "schema_version": V2_SCHEMA_VERSION,
        "reference_count": len(results),
        "generated_at": current_timestamp(),
        "references": [item["reference_name"] for item in results],
        "combined_keywords": _merge_keywords(results),
        "structured_constraints": _merge_list_field(results, "executable_constraints")[:12],
        "structured_field_coverage": [
            "opening_patterns",
            "conflict_escalation_patterns",
            "reveal_rhythm",
            "dialogue_density",
            "paragraph_pressure_modes",
            "ending_hook_patterns",
            "forbidden_expressions",
            "narrative_distance",
            "exposition_ratio",
            "action_psychology_ratio",
            "cleaning_report",
        ],
        "cleaning_notes": _merge_cleaning_notes(results),
        "summary_zh": (
            f"已完成 {len(results)} 部参考作品的结构化拆解，"
            f"共沉淀 {len(_merge_list_field(results, 'executable_constraints')[:12])} 条可执行约束，可继续进入 build-dna 生成风格 DNA。"
        ),
    }
    summary_path = analysis_root / "reference_summary.json"
    write_json(summary_path, summary_payload)
    manifest = build_asset_manifest(
        project_root,
        asset_bundle_id=f"reference-analysis:{project_id}",
        producer_stage="reference_analysis",
        source_files=files,
        output_files=[summary_path, *report_paths],
        depends_on=[],
        status="ready",
        extra_fields={
            "reference_ids": [path.stem for path in files],
            "references": [path.name for path in files],
        },
    )
    write_asset_manifest(analysis_root / "reference_manifest.json", manifest)
    update_workflow_stage(
        project_root,
        stage_id="dna_build",
        summary="参考作品拆解已完成，下一步建议进入“编译创作DNA”。",
        recommended_next=["build-dna"],
        completed_stage_id="reference_analysis",
    )
    return {
        "project_id": project_id,
        "reference_count": len(results),
        "summary": summary_payload["summary_zh"],
    }


def _analyze_single_reference(file_path: Path) -> dict[str, Any]:
    raw_text = read_text(file_path).strip()
    text, cleaning_report = _normalize_reference_text(raw_text)
    paragraphs = split_paragraphs(text)
    if not paragraphs:
        paragraphs = [text]
    middle_index = len(paragraphs) // 2
    opening_patterns = _opening_patterns(paragraphs)
    conflict_escalation_patterns = _conflict_escalation_patterns(paragraphs)
    reveal_rhythm = _reveal_rhythm(paragraphs)
    dialogue_density = _dialogue_density_profile(text, paragraphs)
    paragraph_pressure_modes = _paragraph_pressure_modes(paragraphs)
    ending_hook_patterns = _ending_hook_patterns(paragraphs)
    forbidden_expressions = _forbidden_expressions()
    narrative_distance = _narrative_distance_profile()
    exposition_ratio = _exposition_ratio_profile(text)
    action_psychology_ratio = _action_psychology_ratio_profile(text)
    parsed = {
        "reference_name": file_path.name,
        "original_char_count": count_cjk_characters(raw_text),
        "paragraph_count": len(paragraphs),
        "char_count": count_cjk_characters(text),
        "first_excerpt": excerpt(paragraphs[0]),
        "middle_excerpt": excerpt(paragraphs[middle_index]),
        "last_excerpt": excerpt(paragraphs[-1]),
        "keywords": top_keywords(text),
        "dialogue_density": round(text.count("“") / max(len(paragraphs), 1), 2),
        "action_density": _action_density(paragraphs),
        "tension_density": _tension_density(text),
        "samples": paragraphs[:3],
        "cleaning_report": cleaning_report,
    }
    executable_constraints = _executable_constraints(
        opening_patterns=opening_patterns,
        conflict_escalation_patterns=conflict_escalation_patterns,
        reveal_rhythm=reveal_rhythm,
        dialogue_density=dialogue_density,
        paragraph_pressure_modes=paragraph_pressure_modes,
        ending_hook_patterns=ending_hook_patterns,
        narrative_distance=narrative_distance,
        exposition_ratio=exposition_ratio,
        action_psychology_ratio=action_psychology_ratio,
        forbidden_expressions=forbidden_expressions,
    )
    report = {
        "reference_name": file_path.name,
        "summary_zh": "",
        "keywords": parsed["keywords"],
        "style_tags": _style_tags(parsed),
        "recommended_takeaways": _recommended_takeaways(executable_constraints),
        "banned_risks": _banned_risks(parsed, forbidden_expressions),
        "opening_patterns": opening_patterns,
        "conflict_escalation_patterns": conflict_escalation_patterns,
        "reveal_rhythm": reveal_rhythm,
        "dialogue_density": dialogue_density,
        "paragraph_pressure_modes": paragraph_pressure_modes,
        "ending_hook_patterns": ending_hook_patterns,
        "forbidden_expressions": forbidden_expressions,
        "narrative_distance": narrative_distance,
        "exposition_ratio": exposition_ratio,
        "action_psychology_ratio": action_psychology_ratio,
        "executable_constraints": executable_constraints,
        "source_excerpt": [
            parsed["first_excerpt"],
            parsed["middle_excerpt"],
            parsed["last_excerpt"],
        ],
        "cleaning_report": cleaning_report,
    }
    report["summary_zh"] = _build_summary(parsed, report)
    return {"parsed": parsed, "report": report}


def _build_summary(parsed: dict[str, Any], report: dict[str, Any]) -> str:
    return (
        f"《{parsed['reference_name']}》共拆出 {parsed['paragraph_count']} 段，"
        f"关键词集中在 {', '.join(parsed['keywords'][:4]) or '核心冲突'}，"
        f"对话密度为 {parsed['dialogue_density']}，动作密度为 {parsed['action_density']}，"
        f"已提炼 {len(report.get('executable_constraints', []))} 条可执行约束。"
    )


def _style_tags(parsed: dict[str, Any]) -> list[str]:
    tags = ["中文网文", "场面推进"]
    if parsed["dialogue_density"] >= 0.3:
        tags.append("对话驱动")
    if parsed["action_density"] >= 0.35:
        tags.append("动作密集")
    if parsed["tension_density"] >= 0.03:
        tags.append("压迫感")
    return tags


def _recommended_takeaways(executable_constraints: list[str]) -> list[str]:
    return executable_constraints[:6]


def _banned_risks(parsed: dict[str, Any], forbidden_expressions: list[str]) -> list[str]:
    risks = ["开头连续三段解释设定", "情绪高点后立刻总结主题"]
    if parsed["dialogue_density"] < 0.1:
        risks.append("缺少人物交锋，容易让段落发空。")
    if forbidden_expressions:
        risks.append(f"避免直接落入 {forbidden_expressions[0]} 等总结腔表达。")
    return risks


def _opening_patterns(paragraphs: list[str]) -> list[str]:
    patterns = ["开篇先给现实压力或异常信号，再补最少必要背景。"]
    if any("“" in paragraph for paragraph in paragraphs[:2]):
        patterns.append("开篇对白只用于施压或试探，不用于闲聊式介绍。")
    patterns.append("前两段至少让主角被迫做出一次动作选择，不能只停在感受判断。")
    patterns.append("开篇异常必须可见，优先落到手势、视线或环境变化上。")
    return patterns[:4]


def _conflict_escalation_patterns(paragraphs: list[str]) -> list[str]:
    patterns = [
        "冲突升级先加外部压力，再加暴露风险，不直接用旁白宣布更危险了。",
        "每次升级都要附带新的代价、旁人反应或行动受阻。",
    ]
    if any("“" in paragraph for paragraph in paragraphs):
        patterns.append("关键升级点优先通过短对白逼近核心问题，而不是改写上一段说明。")
    patterns.append("升级后的段尾必须留下更近一步的威胁，而不是把局面讲圆。")
    return patterns[:4]


def _reveal_rhythm(paragraphs: list[str]) -> dict[str, Any]:
    return {
        "pattern": "先给异常表象，再给角色压制动作，中后段只半揭示新信息，段尾留钩。",
        "sequence": ["异常表象", "角色应对", "压力升级", "半揭示留钩"],
        "directive": "信息释放按‘表象 -> 应对 -> 升级 -> 半揭示’推进，避免一次性说穿。",
        "evidence": [excerpt(paragraph) for paragraph in paragraphs[:2] + paragraphs[-1:]],
    }


def _dialogue_density_profile(text: str, paragraphs: list[str]) -> dict[str, Any]:
    value = round(text.count("“") / max(len(paragraphs), 1), 2)
    if value >= 0.4:
        label = "高"
    elif value >= 0.2:
        label = "中"
    else:
        label = "低"
    return {
        "value": value,
        "label": label,
        "directive": "每个关键 beat 至少保留一轮带压力的对白，让冲突和关系同步推进。",
    }


def _paragraph_pressure_modes(paragraphs: list[str]) -> list[str]:
    modes = [
        "短段推进，单段只承担一拍主要压力。",
        "动作前置，判断和解释后置。",
        "段尾用危险、问题句或视线变化继续加压。",
    ]
    if any("？" in paragraph or "?" in paragraph for paragraph in paragraphs):
        modes.append("多用追问或未答完的问题句制造段落余压。")
    return modes[:4]


def _ending_hook_patterns(paragraphs: list[str]) -> list[str]:
    patterns = [
        "段尾优先让更近的危险落地，不用‘下一章继续’式空钩子。",
        "段尾只推进半步答案，同时把更大的问题继续吊住。",
        "关系试探段的收尾要留下未说破的警惕，而不是和解性总结。",
    ]
    if paragraphs:
        patterns.append(f"当前样本尾段表现为：{excerpt(paragraphs[-1])}")
    return patterns[:4]


def _forbidden_expressions() -> list[str]:
    return ["总之", "可以说", "某种意义上", "也就是说", "换句话说", "显然"]


def _narrative_distance_profile() -> dict[str, Any]:
    return {
        "mode": "近距离限知",
        "directive": "叙述尽量贴主角当前感知走，不提前替读者总结全局判断。",
    }


def _exposition_ratio_profile(text: str) -> dict[str, Any]:
    exposition_markers = ["因为", "其实", "原来", "意味着", "说明", "总之", "也就是说"]
    action_markers = ["抬手", "转身", "逼近", "按住", "抬头", "后退", "冲", "盯住"]
    exposition_hits = sum(text.count(marker) for marker in exposition_markers)
    action_hits = sum(text.count(marker) for marker in action_markers)
    estimate = round(exposition_hits / max(exposition_hits + action_hits, 1), 2)
    if estimate <= 0.35:
        label = "低"
        directive = "解释段占比保持偏低，只在动作和冲突之间补最小必要信息。"
    elif estimate <= 0.55:
        label = "中"
        directive = "解释段只能服务当前冲突，不能替代真正的动作推进。"
    else:
        label = "高"
        directive = "解释密度偏高，下游写作应主动压缩说明腔并补动作落点。"
    return {"estimate": estimate, "label": label, "directive": directive}


def _action_psychology_ratio_profile(text: str) -> dict[str, Any]:
    action_markers = ["抬手", "转身", "逼近", "按住", "后退", "挡住", "冲", "盯住"]
    psychology_markers = ["意识到", "心里", "觉得", "明白", "犹豫", "警惕", "恐惧", "不安"]
    action_hits = sum(text.count(marker) for marker in action_markers)
    psychology_hits = sum(text.count(marker) for marker in psychology_markers)
    total = max(action_hits + psychology_hits, 1)
    action_share = round(action_hits / total, 2)
    psychology_share = round(psychology_hits / total, 2)
    return {
        "action_share": action_share,
        "psychology_share": psychology_share,
        "directive": "动作与心理保持 6:4 左右的推进比，先让动作落地，再补情绪和判断。",
    }


def _executable_constraints(
    opening_patterns: list[str],
    conflict_escalation_patterns: list[str],
    reveal_rhythm: dict[str, Any],
    dialogue_density: dict[str, Any],
    paragraph_pressure_modes: list[str],
    ending_hook_patterns: list[str],
    narrative_distance: dict[str, Any],
    exposition_ratio: dict[str, Any],
    action_psychology_ratio: dict[str, Any],
    forbidden_expressions: list[str],
) -> list[str]:
    constraints = [
        opening_patterns[0],
        opening_patterns[-1],
        conflict_escalation_patterns[0],
        conflict_escalation_patterns[-1],
        reveal_rhythm.get("directive", ""),
        dialogue_density.get("directive", ""),
        paragraph_pressure_modes[0],
        ending_hook_patterns[0],
        narrative_distance.get("directive", ""),
        exposition_ratio.get("directive", ""),
        action_psychology_ratio.get("directive", ""),
        f"避免直接使用 {'/'.join(forbidden_expressions[:4])} 这类总结腔表达。",
    ]
    merged: list[str] = []
    for item in constraints:
        if item and item not in merged:
            merged.append(item)
    return merged[:12]


def _merge_list_field(results: list[dict[str, Any]], key: str) -> list[str]:
    merged: list[str] = []
    for item in results:
        for value in item.get(key, []):
            if value not in merged:
                merged.append(value)
    return merged


def _merge_cleaning_notes(results: list[dict[str, Any]]) -> list[str]:
    notes: list[str] = []
    for item in results:
        cleaning_report = item.get("cleaning_report", {})
        for note in cleaning_report.get("notes", []):
            if note not in notes:
                notes.append(note)
    return notes


def _merge_keywords(results: list[dict[str, Any]]) -> list[str]:
    merged: list[str] = []
    for item in results:
        for keyword in item.get("keywords", []):
            if keyword not in merged:
                merged.append(keyword)
    return merged[:12]


def _action_density(paragraphs: list[str]) -> float:
    action_words = ["冲", "砸", "扑", "躲", "抬手", "逼近", "拦住", "转身", "按住"]
    hits = sum(1 for paragraph in paragraphs if any(word in paragraph for word in action_words))
    return round(hits / max(len(paragraphs), 1), 2)


def _tension_density(text: str) -> float:
    tension_words = ["危险", "压迫", "杀意", "冷汗", "失控", "警报", "异样"]
    hits = sum(text.count(word) for word in tension_words)
    return round(hits / max(len(text), 1), 4)


def _normalize_reference_text(text: str) -> tuple[str, dict[str, Any]]:
    notes: list[str] = []
    normalized = text.replace("\ufeff", "").strip()
    raw_line_count = len(normalized.splitlines())
    start_marker = "---------------------------用户上传之内容开始--------------------------------"
    end_marker = "---------------------------用户上传之内容结束--------------------------------"
    cleaned_prefix = False
    cleaned_suffix = False
    if start_marker in normalized:
        normalized = normalized.split(start_marker, 1)[1].strip()
        cleaned_prefix = True
    if end_marker in normalized:
        normalized = normalized.split(end_marker, 1)[0].strip()
        cleaned_suffix = True

    lines = normalized.splitlines()
    while lines and (
        not lines[0].strip()
        or lines[0].strip().startswith("声明：")
        or "用户上传" in lines[0]
        or set(lines[0].strip()) == {"-"}
    ):
        lines.pop(0)
    while lines and (
        not lines[-1].strip()
        or lines[-1].strip().startswith("声明：")
        or "txt80.com" in lines[-1]
        or "用户上传" in lines[-1]
        or set(lines[-1].strip()) == {"-"}
    ):
        lines.pop()
    normalized_lines = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            normalized_lines.append("")
            continue
        if stripped.startswith("声明：") or "txt80.com" in stripped or stripped == end_marker:
            continue
        normalized_lines.append(line)
    normalized = "\n".join(normalized_lines).strip()
    if cleaned_prefix or cleaned_suffix:
        notes.append("已剔除站点免责声明和上传前缀。")
    if not notes:
        notes.append("未发现需要剔除的显著站点前后缀。")
    cleaned_line_count = len(normalized.splitlines())
    cleaning_report = {
        "removed_prefix": cleaned_prefix,
        "removed_suffix": cleaned_suffix,
        "raw_cjk_characters": count_cjk_characters(text),
        "cleaned_cjk_characters": count_cjk_characters(normalized),
        "trimmed_cjk_characters": max(count_cjk_characters(text) - count_cjk_characters(normalized), 0),
        "raw_line_count": raw_line_count,
        "cleaned_line_count": cleaned_line_count,
        "removed_line_count": max(raw_line_count - cleaned_line_count, 0),
        "notes": notes,
        "summary": "参考清洗已完成，可追踪头尾清理和文本裁剪情况。",
    }
    return normalized, cleaning_report
