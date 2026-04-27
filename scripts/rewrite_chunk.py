from __future__ import annotations

import re
from typing import Any

from scripts.common import count_cjk_characters, ensure_regression_content_allowed, get_project_root, read_json, read_text, split_paragraphs, top_keywords, write_json, write_text
from scripts.fix_local_continuity import fix_local_continuity

REWRITE_DIALOGUE_VARIANTS = [
    "“先看前面，盯住{focus}，别让{cue}先露头，{tail}。”他把声音压得很低，目光没有从对方脸上挪开。",
    "“别急着追问，先压住{focus}，先把{cue}稳住，{tail}。”他先把气息压住，只让语尾擦着警惕落下去。",
    "“现在还不是摊牌的时候，先看{focus}，盯死{cue}，{tail}。”他抬眼截住对方的动作，没让节奏继续散。",
    "“先退半步，把{focus}看稳，别让{cue}乱掉，{tail}。”他把话说得极轻，却故意把每个字都钉得很稳。",
    "“你先盯住{focus}，我来卡住{cue}，{tail}。”他没有解释，只把更近的风险先推到眼前。",
    "“别把声音放大，先别丢掉{focus}，也别让{cue}失手，{tail}。”他顺手压住手腕，像是在替自己抢最后半拍缓冲。",
]
REWRITE_DIALOGUE_FOCUS = ["外面", "痕迹", "门口", "对方的手", "脚步", "那点异样"]
REWRITE_DIALOGUE_TAILS = ["别让人先看穿", "先把呼吸压稳", "别把脚步弄乱", "先看清对面的反应", "别让局势先失控"]
REWRITE_DIALOGUE_CUES = ["退路", "视线", "动静", "门缝", "破绽", "下一步"]
FOLLOW_UP_VARIANTS = [
    "他没有再给对方追问的机会，而是顺着新的动静先把自己挪到了更有利的位置。",
    "他借着那一瞬的停顿换了个站位，让真正的破绽继续沉在更暗的地方。",
    "他没有把话补满，只留给对方一个更难继续逼近的角度。",
    "他把呼吸压得更稳，先把下一步可能砸下来的风险卡在视线之外。",
]
TRANSITION_REPAIR_VARIANTS = [
    "下一瞬，",
    "话音未散，",
    "他还没来得及把上一口气压稳，",
    "紧跟着那点异样又往前顶了一寸，",
]
EMOTION_REPAIR_VARIANTS = [
    "他后槽牙微微咬紧，才没让那一下发冷直接写在脸上。",
    "背脊先一步绷住，连呼吸都像被更近的危险卡了一下。",
    "他指节收紧了一瞬，才把那股猛地窜上的寒意重新按回去。",
    "那一下不是想明白了什么，而是身体先替他感到了不对。",
]
HOOK_REPAIR_VARIANTS = [
    "可真正的问题是，下一步到底会先从谁身上炸开？",
    "可他比谁都清楚，这还不是结果，只是更大危险伸进门缝前的预告。",
    "答案还没露面，新的代价却已经在往更近处逼。",
    "他不敢把这一下当成侥幸，因为真正要命的那一步显然还没落地。",
]
ACTION_REPAIR_VARIANTS = [
    "他先把肩背侧开，借动作把那一下解释不清的波动压进死角。",
    "他没再继续解释，只把脚步往更窄的缝里挪了半寸。",
    "他顺手压住手腕，先把会暴露自己的动作切断。",
    "他盯着对方眼神的变化，先用一个更短的动作把话题截住。",
]
BLOCKED_REWRITE_TOKENS = {"很清楚", "主角", "角色", "关键配角", "阶段压迫源"}
MAX_PLAIN_PARAGRAPH_CJK = 220
OPENING_REPAIR_VARIANTS = [
    "{lead}，{focus}先把他的注意力狠狠拽了过去，",
    "{lead}，还没等他把上一口气压稳，{focus}已经把局势往更近处顶了一寸，",
    "{lead}，最先刺进感官的不是人声，而是{focus}贴脸时那一下不对劲，",
    "{lead}，他刚想把视线挪开，{focus}已经先一步逼得他不能装作没看见，",
    "{lead}，走廊里那点短促的静默一落下，{focus}立刻把更大的麻烦勾到了眼前，",
    "{lead}，几乎就在眨眼之间，{focus}已经把原本还能拖住的节奏直接打断，",
    "{lead}，{cue}先乱了一拍，{focus}也跟着把压力顶近了，",
    "{lead}，{focus}一逼近，{cue}立刻把呼吸扯紧，",
]
OPENING_REPAIR_LEADS = [
    "门口那边",
    "侧后方",
    "贴墙那侧",
    "眼角余光里",
    "呼吸落下前",
    "脚步停住时",
    "抬眼的一瞬",
    "手腕发紧时",
    "人群缝隙里",
    "安静断开的那刻",
]
META_REWRITE_REPLACEMENTS = [
    (re.compile(r'完成[“"].+?[”"]后[，,、:： ]*场面停在[:：]?', re.IGNORECASE), ""),
    (re.compile(r'根据以上设定|根据上下文|按照要求', re.IGNORECASE), ""),
    (re.compile(r'下一章必须立刻应对', re.IGNORECASE), "真正的危险已经逼到眼前"),
    (re.compile(r'本章|本段|下一段|章纲|规划|合同|输出要求', re.IGNORECASE), ""),
    (re.compile(r'beat|scene', re.IGNORECASE), ""),
    (re.compile(r'立钩|立规则|给反压|结构探测|节奏探测|风险暴露', re.IGNORECASE), ""),
    (re.compile(r'从.+?推进到.+?[。！？，,；;]?', re.IGNORECASE), "两人之间的警惕又往上抬了一层。"),
    (re.compile(r'保持高压观察关系，不提前进入和解或信任[。！？，,；;]?', re.IGNORECASE), "谁都没打算先交出信任。"),
]


def rewrite_chunk(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    ensure_regression_content_allowed(project_id, "rewrite-chunk")
    project_root = get_project_root(project_id)
    annotations = read_json(project_root / f"chapters/{chapter_id}/review_annotations.json").get("chunks", [])
    plan = read_json(project_root / f"chapters/{chapter_id}/rewrite_plan.json").get("tasks", [])
    paragraphs = split_paragraphs(read_text(project_root / f"chapters/{chapter_id}/draft.md"))

    annotation_map = {item["chunk_id"]: item for item in annotations}
    changed_indices: list[int] = []
    rewrite_log = []
    for task in plan:
        annotation = annotation_map.get(task.get("chunk_id"))
        if not annotation:
            continue
        index = annotation.get("source_index")
        if index is None or index >= len(paragraphs):
            continue
        original = paragraphs[index]
        occupied_openings = {
            _opening_signature(paragraph)
            for paragraph_index, paragraph in enumerate(paragraphs)
            if paragraph_index != index and _opening_signature(paragraph)
        }
        rewritten = _rewrite_text(
            original,
            task.get("instruction", ""),
            task.get("must_keep", []),
            task_type=task.get("task_type", "rewrite"),
            problem_types=task.get("problem_evidence", {}).get("problem_types", []),
            variant_index=len(rewrite_log),
            occupied_openings=occupied_openings,
        )
        paragraphs[index] = rewritten
        changed_indices.append(index)
        rewrite_log.append(
            {
                "chunk_id": task.get("chunk_id"),
                "task_type": task.get("task_type", "rewrite"),
                "source_problem_type": task.get("source_problem_type", "generic_risk"),
                "instruction": task.get("instruction"),
                "before_keywords": top_keywords(original, 4),
                "after_keywords": top_keywords(rewritten, 4),
            }
        )

    paragraphs = _split_long_plain_paragraphs(paragraphs)
    write_text(project_root / f"chapters/{chapter_id}/draft.md", "\n\n".join(paragraphs) + "\n")
    continuity_result = fix_local_continuity(project_id, chapter_id)
    write_json(project_root / f"logs/rewrite_{chapter_id}.json", {"changes": rewrite_log})
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "summary": f"已完成片段重写：共处理 {len(rewrite_log)} 个 chunk。{continuity_result['summary']}",
    }


def _rewrite_text(
    text: str,
    instruction: str,
    must_keep: list[str],
    task_type: str,
    problem_types: list[str],
    variant_index: int,
    occupied_openings: set[str],
) -> str:
    rewritten = text
    for phrase in ["总之", "可以说", "某种意义上", "不得不说", "也就是说", "与此同时"]:
        rewritten = rewritten.replace(phrase, "")
    rewritten = _rewrite_by_task_type(rewritten, task_type, must_keep, variant_index, occupied_openings)
    for extra_problem in problem_types:
        if extra_problem == task_type:
            continue
        rewritten = _rewrite_by_task_type(rewritten, extra_problem, must_keep, variant_index, occupied_openings)
    if "起手" in instruction or "开头" in instruction:
        rewritten = _ensure_unique_opening(rewritten, must_keep, variant_index, occupied_openings)
    if "重复" in instruction or "复述" in instruction:
        rewritten = rewritten.replace("空气里有股说不出的紧绷，像是谁把看不见的线一圈圈勒在他手腕上。", "空气里压着潮湿的冷意，像有无形的压力正一寸寸逼近。")
    rewritten = re.sub(r"([。！？]){2,}", r"\1", rewritten)
    if ("动作" in instruction or "对话" in instruction) and "“" not in rewritten:
        rewritten += _rewrite_dialogue_line(rewritten, must_keep, variant_index)
    if "禁止话题" in instruction or "暗线" in instruction:
        rewritten = rewritten.replace("真相", "答案")
    for word in must_keep:
        if word and word not in rewritten:
            rewritten += f"{word}。"
    if count_cjk_characters(rewritten) < 220:
        rewritten += FOLLOW_UP_VARIANTS[variant_index % len(FOLLOW_UP_VARIANTS)]
    return rewritten.strip()


def _split_long_plain_paragraphs(paragraphs: list[str]) -> list[str]:
    normalized: list[str] = []
    for paragraph in paragraphs:
        normalized.extend(_split_long_plain_paragraph(paragraph))
    return normalized


def _split_long_plain_paragraph(paragraph: str) -> list[str]:
    if "“" in paragraph or len(paragraph) <= MAX_PLAIN_PARAGRAPH_CJK:
        return [paragraph]
    sentences = [item.strip() for item in re.findall(r"[^。！？]+[。！？]?", paragraph) if item.strip()]
    if len(sentences) < 2:
        return [paragraph]

    parts: list[str] = []
    current = ""
    for sentence in sentences:
        candidate = current + sentence
        if current and len(candidate) > MAX_PLAIN_PARAGRAPH_CJK - 20:
            parts.append(current.strip())
            current = sentence
            continue
        current = candidate
    if current.strip():
        parts.append(current.strip())

    compact_parts = [part for part in parts if part]
    if len(compact_parts) <= 1:
        midpoint = max(1, len(sentences) // 2)
        compact_parts = ["".join(sentences[:midpoint]).strip(), "".join(sentences[midpoint:]).strip()]
    return [part for part in compact_parts if part]


def _diversify_opening(text: str) -> str:
    replacements = [
        ("他刚把", "他先把"),
        ("她刚把", "她先把"),
        ("空气里有股说不出的紧绷", "周围的空气忽然像被人拧紧"),
        ("他没空去想", "他来不及细想"),
        ("她没空去想", "她来不及细想"),
    ]
    rewritten = text
    for old, new in replacements:
        if old in rewritten:
            rewritten = rewritten.replace(old, new, 1)
            break
    return rewritten


def _rewrite_dialogue_line(text: str, must_keep: list[str], variant_index: int) -> str:
    focus = _dialogue_focus_word(text, must_keep, variant_index)
    cue = _dialogue_cue_word(text, must_keep, focus, variant_index)
    tail = REWRITE_DIALOGUE_TAILS[variant_index % len(REWRITE_DIALOGUE_TAILS)]
    template = REWRITE_DIALOGUE_VARIANTS[variant_index % len(REWRITE_DIALOGUE_VARIANTS)]
    return template.format(focus=focus, cue=cue, tail=tail)


def _is_rewrite_token_candidate(cleaned: str, max_length: int) -> bool:
    return 1 < len(cleaned) <= max_length and cleaned not in BLOCKED_REWRITE_TOKENS


def _dialogue_focus_word(text: str, must_keep: list[str], variant_index: int) -> str:
    for word in must_keep:
        cleaned = str(word).strip()
        if _is_rewrite_token_candidate(cleaned, 6):
            return cleaned
    for word in top_keywords(text, 3):
        cleaned = str(word).strip()
        if _is_rewrite_token_candidate(cleaned, 6):
            return cleaned
    return REWRITE_DIALOGUE_FOCUS[variant_index % len(REWRITE_DIALOGUE_FOCUS)]


def _dialogue_cue_word(text: str, must_keep: list[str], focus: str, variant_index: int) -> str:
    candidates = [str(word).strip() for word in must_keep] + [str(word).strip() for word in top_keywords(text, 5)]
    for cleaned in candidates:
        if cleaned != focus and _is_rewrite_token_candidate(cleaned, 6):
            return cleaned
    return REWRITE_DIALOGUE_CUES[variant_index % len(REWRITE_DIALOGUE_CUES)]


def _rewrite_by_task_type(
    text: str,
    task_type: str,
    must_keep: list[str],
    variant_index: int,
    occupied_openings: set[str],
) -> str:
    if task_type == "repeated_opening":
        return _repair_repeated_opening(text, must_keep, variant_index, occupied_openings)
    strategies = {
        "planning_leak": _repair_planning_leak,
        "contract_leak": _repair_contract_leak,
        "meta_instruction_leak": _repair_meta_instruction_leak,
        "beat_state_leak": _repair_beat_state_leak,
        "flat_exposition": _repair_flat_exposition,
        "weak_transition": _repair_weak_transition,
        "blunt_emotion": _repair_blunt_emotion,
        "missing_hook": _repair_missing_hook,
        "dialogue_same_voice": _repair_dialogue_same_voice,
        "over_summary": _repair_over_summary,
    }
    strategy = strategies.get(task_type)
    if not strategy:
        return text
    return strategy(text, must_keep, variant_index)


def _repair_repeated_opening(
    text: str,
    must_keep: list[str],
    variant_index: int,
    occupied_openings: set[str],
) -> str:
    return _ensure_unique_opening(text, must_keep, variant_index, occupied_openings)


def _repair_flat_exposition(text: str, must_keep: list[str], variant_index: int) -> str:
    rewritten = _repair_over_summary(text, must_keep, variant_index)
    if "“" not in rewritten:
        rewritten += ACTION_REPAIR_VARIANTS[variant_index % len(ACTION_REPAIR_VARIANTS)]
    return rewritten


def _repair_planning_leak(text: str, must_keep: list[str], variant_index: int) -> str:
    rewritten = _strip_meta_language(text, variant_index)
    if rewritten == text:
        rewritten += ACTION_REPAIR_VARIANTS[variant_index % len(ACTION_REPAIR_VARIANTS)]
    return rewritten


def _repair_contract_leak(text: str, must_keep: list[str], variant_index: int) -> str:
    rewritten = _strip_meta_language(text, variant_index)
    if all(marker not in rewritten for marker in ["危险", "逼近", "问题"]):
        rewritten += HOOK_REPAIR_VARIANTS[variant_index % len(HOOK_REPAIR_VARIANTS)]
    return rewritten


def _repair_meta_instruction_leak(text: str, must_keep: list[str], variant_index: int) -> str:
    rewritten = _strip_meta_language(text, variant_index)
    if "“" not in rewritten:
        rewritten += _rewrite_dialogue_line(rewritten, must_keep, variant_index)
    return rewritten


def _repair_beat_state_leak(text: str, must_keep: list[str], variant_index: int) -> str:
    rewritten = _strip_meta_language(text, variant_index)
    if all(word not in rewritten for word in ["警惕", "怀疑", "逼近", "危险"]):
        rewritten += "两个人谁都没退，空气里的警惕反而更实了一层。"
    return rewritten


def _repair_weak_transition(text: str, must_keep: list[str], variant_index: int) -> str:
    if text.startswith("“") or any(text.startswith(prefix) for prefix in TRANSITION_REPAIR_VARIANTS):
        return text
    return TRANSITION_REPAIR_VARIANTS[variant_index % len(TRANSITION_REPAIR_VARIANTS)] + text


def _repair_blunt_emotion(text: str, must_keep: list[str], variant_index: int) -> str:
    if any(word in text for word in ["心跳", "背脊", "呼吸", "发冷", "指节"]):
        return text
    return text + EMOTION_REPAIR_VARIANTS[variant_index % len(EMOTION_REPAIR_VARIANTS)]


def _repair_missing_hook(text: str, must_keep: list[str], variant_index: int) -> str:
    if any(marker in text for marker in ["？", "?", "必须", "立刻", "危险"]):
        return text
    return text + HOOK_REPAIR_VARIANTS[variant_index % len(HOOK_REPAIR_VARIANTS)]


def _repair_dialogue_same_voice(text: str, must_keep: list[str], variant_index: int) -> str:
    rewritten = re.sub(r'“[^”]+”', '', text, count=1).strip()
    return rewritten + _rewrite_dialogue_line(rewritten, must_keep, variant_index)


def _repair_over_summary(text: str, must_keep: list[str], variant_index: int) -> str:
    rewritten = text
    for phrase in ["总之", "可以说", "某种意义上", "不得不说", "也就是说", "与此同时", "这意味着"]:
        rewritten = rewritten.replace(phrase, "")
    return rewritten


def _strip_meta_language(text: str, variant_index: int) -> str:
    rewritten = text
    for pattern, replacement in META_REWRITE_REPLACEMENTS:
        rewritten = pattern.sub(replacement, rewritten)
    rewritten = rewritten.replace("场面停在", "")
    rewritten = rewritten.replace("下一章继续", "真正的危险还没落地")
    rewritten = re.sub(r'[，,；;]{2,}', '，', rewritten)
    rewritten = re.sub(r'[。！？]{2,}', '。', rewritten)
    rewritten = re.sub(r'^[:：，,、\s]+', '', rewritten)
    rewritten = re.sub(r'([。！？])[，,、\s]+', r'\1', rewritten)
    rewritten = rewritten.strip()
    if not rewritten:
        return HOOK_REPAIR_VARIANTS[variant_index % len(HOOK_REPAIR_VARIANTS)]
    return rewritten


def _ensure_unique_opening(text: str, must_keep: list[str], variant_index: int, occupied_openings: set[str]) -> str:
    rewritten = _diversify_opening(text)
    focus_candidates = _opening_candidates(rewritten, must_keep, REWRITE_DIALOGUE_FOCUS)
    cue_candidates = _opening_candidates(rewritten, must_keep, REWRITE_DIALOGUE_CUES)
    for offset, lead in enumerate(OPENING_REPAIR_LEADS):
        focus = focus_candidates[offset % len(focus_candidates)]
        cue = cue_candidates[offset % len(cue_candidates)]
        for variant_offset, template in enumerate(OPENING_REPAIR_VARIANTS):
            prefix = template.format(lead=lead, focus=focus, cue=cue)
            candidate = _replace_first_clause(rewritten, prefix)
            if _opening_signature(candidate) not in occupied_openings:
                return candidate
    fallback_focus = focus_candidates[0]
    fallback_cue = cue_candidates[0]
    fallback_prefix = f"第{variant_index + 1}下异样刚擦过来，{fallback_focus}先把{fallback_cue}逼到了眼前，"
    return _replace_first_clause(rewritten, fallback_prefix)


def _opening_candidates(text: str, must_keep: list[str], defaults: list[str]) -> list[str]:
    candidates: list[str] = []
    for source in [*must_keep, *top_keywords(text, 6), *defaults]:
        cleaned = str(source).strip()
        if cleaned not in candidates and _is_rewrite_token_candidate(cleaned, 8):
            candidates.append(cleaned)
    return candidates or defaults[:]


def _replace_first_clause(text: str, prefix: str) -> str:
    if "，" in text:
        _, remainder = text.split("，", 1)
        return prefix + remainder
    return prefix + text


def _opening_signature(text: str) -> str:
    compact = re.sub(r"\s+", "", text)
    return compact[:18]
