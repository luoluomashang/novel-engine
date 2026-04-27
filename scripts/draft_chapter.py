from __future__ import annotations

import re
from typing import Any

from scripts.common import (
    MIN_FULL_CHAPTER_CJK,
    MIN_TRIAL_CHAPTER_CJK,
    count_cjk_characters,
    ensure_regression_content_allowed,
    get_project_root,
    published_compiled_chapter_root,
    published_effective_views_root,
    read_json,
    read_json_if_exists,
    split_paragraphs,
    update_workflow_stage,
    write_json,
    write_text,
)

PLANNING_LABEL_PATTERN = re.compile(r'^围绕[“"].+?[”"]展开[，,、:： ]*')
OPENING_VARIANTS = [
    "{protagonist}刚把气息压稳，就发现{focus}已经逼近到不能装作没看见的地步",
    "{protagonist}侧过半步，让自己和{focus}之间只剩一线能挪动的余地",
    "{protagonist}没急着抬头，只先用余光确认{focus}是不是又往前挪了一寸",
    "{protagonist}把肩背绷紧，借着{action}给自己抢出一点判断时间",
    "{protagonist}听见周围静了半拍，第一反应就是{focus}终于追到眼前了",
]
DIALOGUE_VARIANTS = [
    "别再装作没事，{dialogue_fact}已经够让人起疑了",
    "你现在还想绕过去？{beat_conflict}这事可不是拖一拖就能过去的",
    "把话说清楚，{focus}到底是你先碰上的，还是它先找上你的",
    "再拖一秒，{dialogue_fact}就会把所有人都牵进来",
    "你要么现在给我答案，要么看着{relationship_shift}彻底压到明面上",
    "门外那一步都压过来了，你还想靠{action}把事盖住吗",
]
AFTERMATH_VARIANTS = [
    "空气像被这一下轻轻扯裂，谁都知道局面再也回不到刚才了",
    "那股不对劲没有散，反而顺着沉默一路往更近处逼来",
    "短暂的停顿只让危险显得更近，像下一秒就会真正落地",
    "原本还能遮掩的体面在这一瞬间被撕开一角，所有试探都开始带上锋刃",
]
BRIDGE_VARIANTS = [
    "{protagonist}很清楚，这一刻最麻烦的不是已经露面的麻烦，而是那些顺着痕迹追来的后手。",
    "他强迫自己把心跳压下去，因为只要再乱一步，周围所有视线都会顺着裂口扎进来。",
    "{observer}没有继续追问，可这种克制本身就比逼问更像警报。",
    "真正让人发冷的不是答案，而是答案还没说出口之前，局势已经先一步合拢了。",
]
CONFLICT_MARKERS = ["危险", "追索", "试探", "怀疑", "敌意", "压迫", "失控", "逼近", "异常"]
INFO_RELEASE_MARKERS = ["看到", "发现", "确认", "意识到", "知道", "明白", "听见"]
HOOK_STRENGTH_MARKERS = ["必须", "立刻", "不能再", "逼近", "危险", "追索", "问题"]
META_LEAK_PATTERNS = [
    (re.compile(r'完成[“"].+?[”"]后[，,、:： ]*场面停在'), "scene_contract_exit"),
    (re.compile(r'本章|本段|下一段|章纲|规划|合同|输出要求', re.IGNORECASE), "planning_label"),
    (re.compile(r'beat|scene', re.IGNORECASE), "english_planning_label"),
    (re.compile(r'根据以上设定|根据上下文|按照要求'), "instructional_meta"),
    (re.compile(r'立钩|立规则|给反压|结构探测|节奏探测|风险暴露'), "planning_jargon"),
    (re.compile(r'主角'), "role_placeholder"),
    (
        re.compile(
            r'意识到自己已被盯上|必须回避真相，同时避免暴露|双方都没有说破，但警惕更深|真正的追索者已经逼到能看见(?:主角|他|[\u4e00-\u9fff]{1,4})的位置|周围人开始注意到(?:他|主角|[\u4e00-\u9fff]{1,4})|一句看似平淡的话逼近核心问题|敌意已经从暗处伸到明面|更近的危险已经贴到眼前|他不会突然变强，只会更早看见危险和代价|眼前这点默契还托不住更大的危险|异常一冒头，彼此之间那点警惕立刻更实了'
        ),
        "writer_card_leak",
    ),
]

ROLE_PLACEHOLDER_NAMES = {"主角", "关键配角", "阶段压迫源", "压迫源"}


def draft_chapter(
    project_id: str,
    chapter_id: str = "ch001",
    mode: str = "trial",
) -> dict[str, Any]:
    ensure_regression_content_allowed(project_id, "draft-chapter")
    project_root = get_project_root(project_id)
    compiled_root = published_compiled_chapter_root(project_root, chapter_id)
    context_pack = read_json_if_exists(compiled_root / "context_pack.json", {})
    if not context_pack:
        context_pack = read_json(project_root / "compiled/current_context_pack.json")
    permission_pack = read_json_if_exists(compiled_root / "permission_pack.json", {})
    if not permission_pack:
        permission_pack = read_json(project_root / "compiled/current_permission_pack.json")
    scene_beats = read_json(project_root / f"chapters/{chapter_id}/scene_beats.json")
    chapter_goal = read_json(project_root / f"chapters/{chapter_id}/chapter_goal.json")
    characters = read_json(published_effective_views_root(project_root) / "character_view.json").get("characters", [])
    protagonist = _resolve_character_label(
        characters,
        preferred_ids=["char_protagonist"],
        preferred_roles={"主角"},
        fallback="他",
    )
    observer = _resolve_character_label(
        characters,
        preferred_ids=["char_female_lead"],
        preferred_roles={"关键配角"},
        fallback="对方",
    )

    beats = scene_beats.get("beats", [])
    if mode == "trial":
        selected_beats = beats[: min(3, len(beats))]
        target_length = MIN_TRIAL_CHAPTER_CJK
        output_name = "trial.md"
        next_stage = "full_draft"
        next_commands = ["draft-chapter --mode full"]
    else:
        selected_beats = beats
        target_length = MIN_FULL_CHAPTER_CJK
        output_name = "draft.md"
        next_stage = "chapter_review"
        next_commands = ["review-chapter"]

    paragraphs = []
    for beat_index, beat in enumerate(selected_beats, start=1):
        paragraphs.extend(
            _render_beat_block(
                protagonist=protagonist,
                observer=observer,
                beat=beat,
                permission_pack=permission_pack,
                story_core=context_pack.get("story_core", {}),
                chapter_goal=chapter_goal,
                beat_index=beat_index,
                total_beats=len(selected_beats),
                mode=mode,
            )
        )
    text = "\n\n".join(paragraphs)
    text = _pad_text(
        text=text,
        protagonist=protagonist,
        observer=observer,
        target_length=target_length,
        beats=selected_beats,
        chapter_goal=chapter_goal,
        mode=mode,
    )
    meta_scan = _build_meta_leak_report(text)

    write_text(project_root / f"chapters/{chapter_id}/{output_name}", text + "\n")
    metrics = _build_draft_metrics(text=text, beats=selected_beats, mode=mode)
    metrics["meta_leak_count"] = meta_scan["issue_count"]
    write_json(project_root / f"logs/draft_metrics_{chapter_id}_{mode}.json", metrics)
    if mode == "full":
        write_json(project_root / f"logs/draft_metrics_{chapter_id}.json", metrics)
    write_json(project_root / f"logs/draft_meta_scan_{chapter_id}_{mode}.json", meta_scan)
    if mode == "trial":
        trial_report = _build_trial_report(
            chapter_id=chapter_id,
            text=text,
            beats=selected_beats,
            chapter_goal=chapter_goal,
            target_length=target_length,
            meta_scan=meta_scan,
        )
        write_json(project_root / f"chapters/{chapter_id}/trial_report.json", trial_report)
        next_stage = trial_report["revision_route"]["next_stage"]
        next_commands = trial_report["revision_route"]["recommended_next"]
        summary = (
            f"已完成{chapter_id}的试写{'并通过 gate' if trial_report.get('passed') else '，但 trial gate 未通过'}，"
            f"当前文本约 {count_cjk_characters(text)} 字。"
        )
    else:
        summary = f"已完成{chapter_id}的整章正文，当前文本约 {count_cjk_characters(text)} 字。"
    update_workflow_stage(
        project_root,
        stage_id=next_stage,
        summary=summary,
        recommended_next=next_commands,
        completed_stage_id="trial_draft" if mode == "trial" else "full_draft",
    )
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "mode": mode,
        "summary": summary,
    }


def _render_beat_block(
    protagonist: str,
    observer: str,
    beat: dict[str, Any],
    permission_pack: dict[str, Any],
    story_core: dict[str, Any],
    chapter_goal: dict[str, Any],
    beat_index: int,
    total_beats: int,
    mode: str,
) -> list[str]:
    payload = _scene_payload(
        protagonist=protagonist,
        observer=observer,
        beat=beat,
        story_core=story_core,
        chapter_goal=chapter_goal,
        beat_index=beat_index,
        total_beats=total_beats,
    )
    beat_type = beat.get("beat_type", "anomaly_escalation")
    renderer = {
        "opening_pressure": _render_opening_pressure_scene,
        "relationship_probe": _render_relationship_probe_scene,
        "anomaly_escalation": _render_anomaly_escalation_scene,
        "information_reveal": _render_information_reveal_scene,
        "crisis_lockdown": _render_crisis_lockdown_scene,
        "reverse_hook": _render_reverse_hook_scene,
    }.get(beat_type, _render_anomaly_escalation_scene)
    return renderer(payload, mode)


def _scene_payload(
    protagonist: str,
    observer: str,
    beat: dict[str, Any],
    story_core: dict[str, Any],
    chapter_goal: dict[str, Any],
    beat_index: int,
    total_beats: int,
) -> dict[str, Any]:
    action = _sanitize_visible_action(beat.get("visible_action", "眼前的异常就贴了上来"))
    focus = _describe_focus(beat, story_core, protagonist)
    writer_view = beat.get("writer_view", {})
    beat_goal = _replace_role_labels(
        _sanitize_fragment(beat.get("beat_goal") or beat.get("goal") or writer_view.get("objective", "")),
        protagonist,
    )
    beat_conflict = _replace_role_labels(
        _sanitize_fragment(beat.get("beat_conflict") or beat.get("conflict") or writer_view.get("conflict_pressure", beat_goal)),
        protagonist,
    )
    relationship_shift = _replace_role_labels(
        _sanitize_fragment(beat.get("relationship_shift") or writer_view.get("relationship_note", "关系里的警惕被继续抬高")),
        protagonist,
    )
    information_drop = _replace_role_labels(
        _sanitize_fragment(beat.get("information_drop") or beat.get("info_release") or writer_view.get("information_event", focus)),
        protagonist,
    )
    emotion_push = _replace_role_labels(
        _sanitize_fragment(beat.get("micro_hook") or beat.get("emotion_push") or writer_view.get("closing_hook", "事情只会更糟")),
        protagonist,
    )
    exit_state = _replace_role_labels(
        _sanitize_fragment(beat.get("exit_state") or writer_view.get("closing_hook") or "危险已经逼到眼前"),
        protagonist,
    )
    speaker = _replace_role_labels(str(beat.get("active_role") or observer), protagonist, observer)
    if speaker == protagonist:
        speaker = observer
    emotion_curve = beat.get("emotion_curve", {})
    promise_alignment = beat.get("promise_alignment", {})
    writer_constraints = {
        "world_pressure": _replace_role_labels(
            _sanitize_fragment(writer_view.get("world_pressure_hint") or promise_alignment.get("world_rule_pressure", "规则层面的代价正在逼近")),
            protagonist,
        ),
        "power_note": _replace_role_labels(
            _sanitize_fragment(writer_view.get("power_note") or promise_alignment.get("power_growth_track", "主角被迫学着更快判断局势")),
            protagonist,
        ),
        "relationship_constraint": _replace_role_labels(
            _sanitize_fragment(writer_view.get("relationship_constraint") or promise_alignment.get("relationship_mainline", "关系里的警惕还不能放松")),
            protagonist,
        ),
    }
    return {
        "beat": beat,
        "protagonist": protagonist,
        "observer": observer,
        "speaker": speaker,
        "action": action,
        "focus": focus,
        "beat_goal": beat_goal,
        "beat_conflict": beat_conflict,
        "relationship_shift": relationship_shift,
        "information_drop": information_drop,
        "emotion_push": emotion_push,
        "exit_state": exit_state,
        "emotion_curve": emotion_curve,
        "writer_constraints": writer_constraints,
        "chapter_goal": chapter_goal,
        "beat_index": beat_index,
        "total_beats": total_beats,
    }


def _select_variant(options: list[str], seed: int, values: dict[str, str]) -> str:
    template = options[(seed - 1) % len(options)]
    return template.format(**values)


def _dialogue_fact(payload: dict[str, Any]) -> str:
    fact = _summarize_info_release(payload.get("information_drop", ""), payload["protagonist"])
    return fact or payload.get("focus", "那一下异动")


def _variant_values(payload: dict[str, Any]) -> dict[str, str]:
    writer_constraints = payload.get("writer_constraints", {})
    values = {
        "protagonist": payload["protagonist"],
        "observer": payload["observer"],
        "speaker": payload["speaker"],
        "focus": payload["focus"],
        "action": payload["action"],
        "beat_goal": payload["beat_goal"],
        "beat_conflict": payload["beat_conflict"],
        "relationship_shift": payload["relationship_shift"],
        "information_drop": payload["information_drop"],
        "emotion_push": payload["emotion_push"],
        "exit_state": payload["exit_state"],
        "world_pressure": writer_constraints.get("world_pressure", "规则层面的代价正在逼近"),
        "power_note": writer_constraints.get("power_note", "被迫学着更快判断局势"),
        "relationship_constraint": writer_constraints.get("relationship_constraint", "关系里的警惕还不能放松"),
        "peak_emotion": payload.get("emotion_curve", {}).get("peak", "压迫贴脸"),
        "end_emotion": payload.get("emotion_curve", {}).get("end", "疑心更深"),
        "dialogue_fact": _dialogue_fact(payload),
    }
    values["dialogue_line"] = _select_variant(DIALOGUE_VARIANTS, payload["beat_index"] + 2, values)
    return values


def _variant_text(options: list[str], payload: dict[str, Any], salt: int = 0) -> str:
    return _select_variant(options, payload["beat_index"] + salt, _variant_values(payload))


def _render_opening_pressure_scene(payload: dict[str, Any], mode: str) -> list[str]:
    first = _variant_text(
        [
            OPENING_VARIANTS[0] + "。{protagonist}一边{action}，一边逼自己先把眼前局势稳住，因为{beat_conflict}，再慢半拍就会让压力直接砸到身上。",
            "最先压近的不是脚步，而是{focus}贴到呼吸里的那一下。{protagonist}借着{action}把身体侧开半寸，心里却只剩{beat_conflict}这一件事。",
            "周围静下来的那半拍里，{protagonist}先确认的不是退路，而是{focus}已经近得不给人装糊涂的空档。再晚一点，{beat_conflict}就会直接砸到身上。",
            "趁着{protagonist}{action}的间隙，{focus}几乎一步不差地压进了判断线内。{protagonist}知道自己只能先稳住局面，不然{beat_conflict}立刻会变成明面上的危机。",
            OPENING_VARIANTS[4] + "。{protagonist}把呼吸压得更轻，因为{beat_conflict}已经不允许他再慢半拍。",
        ],
        payload,
    )
    second = _variant_text(
        [
            "空气里的不对劲没有给他任何缓冲，{information_drop}几乎是贴着动作落下来的。{world_pressure}，这让他连回头确认的余地都被压缩。",
            "{information_drop}不是远处传来的动静，而是顺着{action}直接压进了现实。{world_pressure}，逼得{protagonist}只能先把所有判断都往更短的那一步里收。",
            "真正不给余地的不是声响，而是{information_drop}已经和呼吸挤到了一起。{world_pressure}，连犹豫都像是在主动送出破绽。",
            "{focus}还没真正碰到人，{information_drop}却已经先把局势压低了一层。{world_pressure}，{protagonist}只剩先把动作做稳这一条路。",
        ],
        payload,
        salt=1,
    )
    if mode == "trial":
        return [first, second]
    third = _variant_text(
        [
            "{peak_emotion}。{emotion_push}。",
            "{emotion_push}。{peak_emotion}没有半点要退下去的意思。",
            "等{protagonist}重新把呼吸压平，{peak_emotion}已经贴到下一步里。{emotion_push}。",
        ],
        payload,
        salt=2,
    )
    return [first, second, third]


def _render_relationship_probe_scene(payload: dict[str, Any], mode: str) -> list[str]:
    first = _variant_text(
        [
            "{speaker}没有急着逼近，只把视线稳稳压在{protagonist}的手上。{relationship_shift}，而{protagonist}最清楚的事只有一件：{beat_conflict}。",
            "真正先压上来的不是质问，而是{speaker}那道不肯挪开的目光。{relationship_shift}，{protagonist}只好把全部注意力都压回{beat_conflict}。",
            "{speaker}一句话都没说，可那点停在手背上的审视已经够锋利了。{protagonist}最怕的不是对方开口，而是{beat_conflict}会先露出来。",
        ],
        payload,
    )
    second = _variant_text(
        [
            "“{dialogue_line}”{speaker}把话压得极轻，却比正面喝问更像刀锋。{protagonist}没有解释，只顺着{action}把破绽再压低半寸，硬生生把{information_drop}藏进更短的回话里。",
            "“{dialogue_line}”这句话没带多少火气，偏偏把{protagonist}逼得连呼吸都得重新收住。{protagonist}借着{action}把动作做得更自然，没让{information_drop}在眼神里先漏出去。",
            "“{dialogue_line}”{speaker}说得像闲话，可每个字都往{protagonist}最不愿回答的地方压。{protagonist}只好顺着{action}先稳住手势，再把{information_drop}压回没那么扎眼的位置。",
        ],
        payload,
        salt=1,
    )
    if mode == "trial":
        return [first, second]
    third = _variant_text(
        [
            "{end_emotion}。{emotion_push}。",
            "{emotion_push}。{relationship_constraint}。",
            "{speaker}没有再逼问，反而让{end_emotion}这一层更难退下去。{emotion_push}。",
        ],
        payload,
        salt=2,
    )
    return [first, second, third]


def _render_anomaly_escalation_scene(payload: dict[str, Any], mode: str) -> list[str]:
    first = _variant_text(
        [
            "{protagonist}刚想把{focus}按回错觉里，{information_drop}就先一步撞进视线。他知道自己现在最该做的是{beat_goal}，可真正麻烦的是{beat_conflict}。",
            "{information_drop}没给人留出自欺的余地，几乎是在{protagonist}眨眼之前就压进了眼底。{protagonist}只能先把{beat_goal}顶到最前面，因为{beat_conflict}已经开始失控。",
            "最先露出破绽的不是人，而是{focus}在视野边缘那一下不该有的偏移。{protagonist}清楚自己该先做{beat_goal}，可{beat_conflict}偏偏不给他慢慢判断的时间。",
            "{protagonist}还没来得及把那点异样压回去，{information_drop}就已经把局势往前推了一截。现在真正要命的，不是看见了什么，而是{beat_conflict}。",
        ],
        payload,
    )
    second = _variant_text(
        [
            "{protagonist}借着{action}去遮掩那一下异动，可{speaker}和周围人的反应已经说明，异常不可能再被轻轻带过去。{power_note}。",
            "他把{action}做得比平时更稳，想把所有失控都压回动作缝里，可周围那圈目光已经先一步替他认下了异常。{power_note}。",
            "明面上还能维持平静，可{protagonist}一动手去掩，{speaker}那边的反应就比先前更快了。{power_note}，连拖延都显得太响。",
        ],
        payload,
        salt=1,
    )
    if mode == "trial":
        return [first, second]
    aftermath = AFTERMATH_VARIANTS[(payload["beat_index"] - 1) % len(AFTERMATH_VARIANTS)]
    third = _variant_text(
        [
            aftermath + "。{emotion_push}。",
            "{emotion_push}。" + aftermath + "。",
            "那一下异动没有收回去，" + aftermath + "。{emotion_push}。",
        ],
        payload,
        salt=2,
    )
    return [first, second, third]


def _render_information_reveal_scene(payload: dict[str, Any], mode: str) -> list[str]:
    first = _variant_text(
        [
            "直到这一刻，{protagonist}才真正确认{information_drop}不是自己神经过敏。可越是看清这一点，他就越明白{beat_conflict}。",
            "答案不是一下子掉下来的，而是被{information_drop}一点点钉死在眼前。{protagonist}刚把这一层看明白，就知道{beat_conflict}已经躲不过去了。",
            "最让人发冷的不是猜中，而是{information_drop}真的在眼前落了地。{protagonist}心里立刻只剩一个判断：{beat_conflict}。",
        ],
        payload,
    )
    second = _variant_text(
        [
            "他没有把答案说出口，只把{information_drop}压进动作里。{relationship_shift}，而真正该被按住的那层真相仍然不该在这里被说破。",
            "那点刚被确认的东西没有变成解释，反而先顺着{action}沉进了身体反应里。{relationship_shift}，谁都知道话再往下说就要碰到更危险的位置。",
            "{protagonist}把要出口的话硬生生咽了回去，只留下动作和眼神去兜住{information_drop}。{relationship_shift}，真正的答案还不能在这种地方见光。",
        ],
        payload,
        salt=1,
    )
    if mode == "trial":
        return [first, second]
    third = _variant_text(
        [
            "{peak_emotion}。{emotion_push}。",
            "{emotion_push}。连{protagonist}自己都知道这一下已经不可能再按回去。",
            "答案虽然还没说破，可{peak_emotion}已经先把下一步压到了脸上。{emotion_push}。",
        ],
        payload,
        salt=2,
    )
    return [first, second, third]


def _render_crisis_lockdown_scene(payload: dict[str, Any], mode: str) -> list[str]:
    first = _variant_text(
        [
            "真正让人发冷的不是异动本身，而是{beat_conflict}已经没有回头路。{protagonist}只能先顺着{beat_goal}去抢那一点还没完全合上的缝。",
            "局面真正锁死下来，是从{beat_conflict}不再留缓冲开始的。{protagonist}知道自己只能先把{beat_goal}顶上去，别让裂口再往外撕。",
            "还没等谁把话说满，{beat_conflict}就已经把退路压得所剩无几。{protagonist}只好先靠{beat_goal}去争那一点还没完全扣死的余地。",
        ],
        payload,
    )
    second = _variant_text(
        [
            "{information_drop}让局面一下子从猜测变成了逼到脚边的现实。他借着{action}勉强把自己和{speaker}之间的距离守住，可{world_pressure}已经写在下一步里。",
            "最难应付的不是谁先开口，而是{information_drop}已经把风险推到了脚边。{protagonist}只能顺着{action}硬撑住姿态，可{world_pressure}显然不会再给他第二次缓冲。",
            "那一下落地之后，原本还能拖延的东西全都变得太近了。{protagonist}借着{action}守住表面的平静，却也看见{world_pressure}已经逼到下一步门口。",
        ],
        payload,
        salt=1,
    )
    if mode == "trial":
        return [first, second]
    third = _variant_text(
        [
            "{peak_emotion}。{emotion_push}。",
            "{emotion_push}。这一下之后，危机已经不是还能不能来的问题。",
            "等{protagonist}意识到自己已经退无可退，{peak_emotion}早就压到了面前。{emotion_push}。",
        ],
        payload,
        salt=2,
    )
    return [first, second, third]


def _render_reverse_hook_scene(payload: dict[str, Any], mode: str) -> list[str]:
    first = _variant_text(
        [
            "表面上看，{protagonist}像是刚把这一轮冲击扛了过去，可他比谁都清楚这只是错觉。因为{beat_conflict}，真正的麻烦还在顺着痕迹往更近处逼。",
            "最像能喘口气的那一刻，往往也是后手开始收网的时候。{protagonist}还没真放松下来，就已经知道{beat_conflict}根本没过去。",
            "冲击表面落下时，事情看着像被暂时按住了，可{protagonist}心里很清楚：{beat_conflict}只会把下一轮麻烦送得更近。",
        ],
        payload,
    )
    second = _variant_text(
        [
            "{information_drop}没有给出完整答案，反而把问题钉得更深。{relationship_shift}，而{protagonist}能做的只有先把{action}继续下去，别让更大的破绽在这里冒头。",
            "看似收住的这一口气，反而让{information_drop}显得更扎眼。{relationship_shift}，{protagonist}只能继续顺着{action}把局面按住，不让更深的裂口现在冒出来。",
            "答案没有变得更清楚，只有{information_drop}把所有疑问往更危险的方向拧紧。{relationship_shift}，{protagonist}先把{action}接下去，硬撑着不让下一层麻烦提前见光。",
        ],
        payload,
        salt=1,
    )
    if mode == "trial":
        return [first, second]
    third = _variant_text(
        [
            "{end_emotion}。{emotion_push}。",
            "{emotion_push}。连暂时的平静都像是在替下一步积蓄力道。",
            "局面看着像停住了，可{end_emotion}已经把下一步推到不能再拖的位置。{emotion_push}。",
        ],
        payload,
        salt=2,
    )
    return [first, second, third]


def _sanitize_visible_action(action: str) -> str:
    cleaned = _sanitize_fragment(action)
    if cleaned.startswith("人物"):
        cleaned = cleaned[2:].lstrip("在被向朝对从把让跟着 ")
    return cleaned or "眼前的异常就贴了上来"


def _describe_focus(
    beat: dict[str, Any],
    story_core: dict[str, Any],
    protagonist: str,
) -> str:
    info_release = _replace_role_labels(
        _sanitize_fragment(beat.get("information_drop") or beat.get("info_release", "")),
        protagonist,
    )
    info_release = _summarize_info_release(info_release, protagonist)
    if info_release:
        return info_release

    hook = _replace_role_labels(
        _sanitize_fragment(story_core.get("one_line_hook", "")),
        protagonist,
    )
    if "第一次听见" in hook and "说话" in hook:
        return "那道像是贴着耳根响起的低语"
    return hook or "那股异常"


def _sanitize_fragment(text: str) -> str:
    cleaned = str(text).strip()
    cleaned = PLANNING_LABEL_PATTERN.sub("", cleaned)
    replacements = [
        (r'主角意识到自己已被盯上', '那些视线已经不再只是试探'),
        (r'意识到自己已被盯上', '一下子明白，那些视线已经不是试探'),
        (r'主角必须回避真相，同时避免暴露', '既不能认下异常，也不能把破绽露出去'),
        (r'必须回避真相，同时避免暴露', '既不能认下异常，也不能把破绽露出去'),
        (r'双方都没有说破，但警惕更深', '谁都没把话挑明，可那点防备又重了一层'),
        (r'真正的追索者已经逼到能看见(?:主角|他|[\u4e00-\u9fff]{1,4})的位置', '走廊尽头已经有人影压到能彼此看清的距离'),
        (r'周围人开始注意到(?:他|主角|[\u4e00-\u9fff]{1,4})', '几道视线已经从四周钉到了他身上'),
        (r'一句看似平淡的话逼近核心问题', '那句听着平静的话，偏偏把最不该碰的地方挑了出来'),
        (r'敌意已经从暗处伸到明面', '藏在暗处的恶意，已经逼得人不得不正面接招'),
        (r'更近的危险已经贴到眼前', '再眨一下眼，危险就要真的砸到脸上'),
        (r'他不会突然变强，只会更早看见危险和代价', '那股异样没有给他底气，只逼着他更早看见代价'),
        (r'眼前这点默契还托不住更大的危险', '他们这点暂时的配合，根本扛不住下一波冲击'),
        (r'异常一冒头，彼此之间那点警惕立刻更实了', '异样刚露头，两人之间那层防备就又收紧了一圈'),
        (r'眼前的人还在互相观察，没人敢先放松警惕', '谁都还盯着谁的手和呼吸，没人敢先露出半点松劲'),
        (r'主角看到来自高层追索的迹象', '瞥见了更高一层追索留下的痕迹'),
        (r'[^，。；！？\s]{1,6}出现第一轮异动', '那道异样最先闪过了一线冷光'),
        (r'[^，。；！？\s]{1,4}对危险作出反应', '那道异样像是先一步认出了逼近的危险'),
        (r'异动在周围环境里留下了新的追索线索', '那点异动已经在周围留下了能被反查的痕迹'),
        (r'[^，。；！？\s]{1,6}再次发热，像在催(?:主角|他|[\u4e00-\u9fff]{1,4})立刻离场', '那道异样忽然发烫，像在逼他现在就走'),
        (r'怀疑先被坐实，和解还远', '怀疑已经坐实，离把话说开还差得远'),
    ]
    for pattern, replacement in replacements:
        cleaned = re.sub(pattern, replacement, cleaned)
    return cleaned.strip('，,。！？；： “”"')


def _resolve_character_label(
    characters: list[dict[str, Any]],
    *,
    preferred_ids: list[str],
    preferred_roles: set[str],
    fallback: str,
) -> str:
    for card in characters:
        if str(card.get("character_id", "")).strip() in preferred_ids:
            return _normalize_character_label(card.get("name"), fallback)
    for card in characters:
        if str(card.get("role", "")).strip() in preferred_roles:
            return _normalize_character_label(card.get("name"), fallback)
    return fallback


def _normalize_character_label(raw_name: Any, fallback: str) -> str:
    cleaned = str(raw_name or "").strip()
    if not cleaned or cleaned.startswith("待定") or cleaned in ROLE_PLACEHOLDER_NAMES:
        return fallback
    return cleaned


def _replace_role_labels(
    text: str,
    protagonist: str,
    observer: str = "对方",
    pressure: str = "追索者",
) -> str:
    replaced = str(text or "")
    for source, target in [
        ("待定主角", protagonist),
        ("主角与关键配角", "两人"),
        ("主角-关键配角", "两人"),
        ("待定关键配角", observer),
        ("关键配角", observer),
        ("待定压迫源", pressure),
        ("阶段压迫源", pressure),
        ("压迫源", pressure),
        ("主角", protagonist),
    ]:
        replaced = replaced.replace(source, target)
    return replaced


def _summarize_info_release(text: str, protagonist: str) -> str:
    if text.startswith(f"{protagonist}看到") and text.endswith("迹象"):
        return "那道" + text[len(protagonist) + 2 :]
    return text


def _ensure_sentence(text: str) -> str:
    if text.endswith(("。", "！", "？")):
        return text
    return text + "。"


def _pad_text(
    text: str,
    protagonist: str,
    observer: str,
    target_length: int,
    beats: list[dict[str, Any]],
    chapter_goal: dict[str, Any],
    mode: str,
) -> str:
    max_bridge_paragraphs = len(beats) if mode == "trial" else max(len(beats) + 1, 6)
    for bridge_index in range(1, max_bridge_paragraphs + 1):
        if count_cjk_characters(text) >= target_length:
            break
        beat = beats[(bridge_index - 1) % len(beats)] if beats else {}
        text += "\n\n" + _render_bridge_paragraph(
            protagonist=protagonist,
            observer=observer,
            beat=beat,
            chapter_goal=chapter_goal,
            bridge_index=bridge_index,
            mode=mode,
        )
    if mode == "trial" and beats:
        paragraphs = split_paragraphs(text)
        if not paragraphs or not _has_trial_hook(paragraphs[-1], beats[-1]):
            text += "\n\n" + _render_closing_pressure(protagonist, observer, chapter_goal, beats[-1])
    if count_cjk_characters(text) < target_length:
        text += "\n\n" + _render_closing_pressure(protagonist, observer, chapter_goal, beats[-1] if beats else {})
    if count_cjk_characters(text) < target_length:
        text += "\n\n" + _render_last_buffer(protagonist, observer, beats[-1] if beats else {})
    return text


def _goal_sentence(goal: str, chapter_goal: dict[str, Any], protagonist: str) -> str:
    if goal:
        return goal.strip("。") + "。"
    must_achieve = chapter_goal.get("must_achieve", [])
    if must_achieve:
        fallback = _replace_role_labels(_sanitize_fragment(must_achieve[0]), protagonist)
        return fallback + "。"
    return "先把局面稳住，再想下一步。"


def _conflict_sentence(conflict: str, protagonist: str) -> str:
    if conflict:
        return conflict.strip("。") + "这层平静"
    return f"{protagonist}原本还能维持的镇定"


def _aftershock_sentence(info_release: str, protagonist: str) -> str:
    if info_release:
        return _summarize_info_release(info_release, protagonist) + "像冷针一样扎进神经"
    return "那股异样顺着皮肤一路逼近心口"


def _conflict_pressure(conflict: str, protagonist: str) -> str:
    if conflict:
        return f"他很清楚，{conflict.strip('。')}，稍慢一点就会被人顺着裂口看穿。"
    return f"他很清楚，真正要命的不是回答本身，而是回答之前那一点迟疑。"


def _concrete_hook(beat: dict[str, Any], protagonist: str) -> str:
    info_release = _replace_role_labels(
        _sanitize_fragment(beat.get("information_drop") or beat.get("info_release", "新的异样已经贴到眼前")),
        protagonist,
    )
    return f"{protagonist}甚至能感觉到，{info_release}已经不再像错觉，而是下一步就会压到现实里的东西。"


def _render_bridge_paragraph(
    protagonist: str,
    observer: str,
    beat: dict[str, Any],
    chapter_goal: dict[str, Any],
    bridge_index: int,
    mode: str,
) -> str:
    writer_view = beat.get("writer_view", {})
    emotion = _replace_role_labels(
        _sanitize_fragment(writer_view.get("closing_hook") or beat.get("micro_hook") or beat.get("emotion_push", "局势继续收紧")),
        protagonist,
    )
    info_release = _replace_role_labels(
        _sanitize_fragment(writer_view.get("information_event") or beat.get("information_drop") or beat.get("info_release", "")),
        protagonist,
    )
    beat_goal = _replace_role_labels(
        _sanitize_fragment(beat.get("beat_goal") or beat.get("goal") or ""),
        protagonist,
    ).strip("。") or _goal_sentence("", chapter_goal, protagonist).strip("。")
    beat_conflict = _replace_role_labels(
        _sanitize_fragment(beat.get("beat_conflict") or beat.get("conflict") or writer_view.get("conflict_pressure", "")),
        protagonist,
    ).strip("。") or "再慢一步就会被看穿"
    action = _sanitize_visible_action(beat.get("visible_action", "把呼吸压得更稳"))
    focus = _summarize_info_release(info_release, protagonist) or "那股异样"
    values = {
        "protagonist": protagonist,
        "observer": observer,
        "focus": focus,
        "action": action,
        "information_drop": info_release or "新的异样已经贴到眼前",
        "beat_goal": beat_goal,
        "beat_conflict": beat_conflict,
        "emotion_push": emotion,
    }
    opener_groups = {
        "opening_pressure": [
            "那股逼近感一直贴着皮肤不散，{protagonist}只能借着{action}重新抢一点判断时间。",
            "{focus}没有从眼前退开，{protagonist}先把肩背绷住，确认自己还能往哪边侧。",
            "周围刚安静下来的半拍，反而让{information_drop}显得更近，像下一秒就会落到身上。",
        ],
        "relationship_probe": [
            "{observer}没有追问，反倒把沉默压成了更难躲的试探。",
            "视线一旦停在{protagonist}手上太久，连{action}都像在暴露底牌。",
            "谁都不肯先开口，可{observer}那点克制比逼问更像催促。",
        ],
        "information_reveal": [
            "答案没有被直接说破，可{information_drop}已经把真正的问题推到了眼前。",
            "{protagonist}把那层刚冒头的真相压在喉咙里，连呼吸都不敢放重。",
            "最让人发冷的不是有人逼问，而是{information_drop}已经足够说明太多事。",
        ],
        "crisis_lockdown": [
            "局面锁死的速度比人反应得更快，{protagonist}只能先靠{action}给自己续半口气。",
            "{information_drop}一落地，原本还能拖延的余地就被一下子抽空了。",
            "离真正失控只差再错一步，{protagonist}不得不先把退路和人群位置重新量一遍。",
        ],
        "reverse_hook": [
            "表面上的缓口气只维持了半拍，{protagonist}比谁都清楚后手还在往这边靠。",
            "最像能暂时收住局面的这一瞬间，往往也是下一轮麻烦开始合拢的时候。",
            "{focus}没给出完整答案，反而让{protagonist}更确定后面还有更近的追索。",
        ],
        "anomaly_escalation": [
            "{protagonist}没让自己顺着那一下异动乱下去，而是借着{action}重新量了一遍{focus}离自己还有多近。",
            "楼道里越安静，{protagonist}越能确定{information_drop}不是幻觉，而是已经贴到脚边的现实。",
            "那股压迫感没从人群里散开，{protagonist}只好先盯住{focus}，再把{action}做得更稳。",
        ],
    }
    opener = _select_variant(opener_groups.get(beat.get("beat_type", "anomaly_escalation"), opener_groups["anomaly_escalation"]), bridge_index, values)
    middle = _select_variant(
        [
            "{protagonist}没让自己顺着心跳乱下去，而是先盯住{information_drop}，确认真正先失控的会是哪一环。",
            "真正不能放过去的不是声响，而是{beat_conflict}已经把退路磨得更窄。",
            "他先把{beat_goal}压回脑子最前面，因为只要再慢一步，{beat_conflict}就会被人顺着裂口看穿。",
        ],
        bridge_index + 1,
        values,
    )
    tail = _select_variant(
        [
            "{observer}的沉默没替他争来缓冲，反而让这一层压力更像正在收口的网。",
            "越是没人补上一句话，越像有人已经顺着痕迹摸到了附近。",
            "眼下最要命的还不是答案，而是{information_drop}已经逼得谁都没法继续装作没看见。",
        ],
        bridge_index + 2,
        values,
    )
    if mode == "trial":
        return f"{opener}{_ensure_sentence(emotion)}"
    return (
        f"{opener}{middle}{tail}"
        f"{_ensure_sentence(emotion)}"
    )


def _render_closing_pressure(
    protagonist: str,
    observer: str,
    chapter_goal: dict[str, Any],
    beat: dict[str, Any],
) -> str:
    info_release = _replace_role_labels(
        _sanitize_fragment(beat.get("writer_view", {}).get("information_event") or beat.get("information_drop") or beat.get("info_release", "更近的危险已经落位")),
        protagonist,
    )
    emotion = _replace_role_labels(
        _sanitize_fragment(beat.get("writer_view", {}).get("closing_hook") or beat.get("micro_hook") or beat.get("emotion_push", "事情已经没有回头路")),
        protagonist,
    )
    world_pressure = _replace_role_labels(
        _sanitize_fragment(beat.get("writer_view", {}).get("world_pressure_hint", "危险已经顺着痕迹压到眼前")),
        protagonist,
    )
    return (
        f"到这一步，{protagonist}终于把所有零碎的不对劲都拢到了一起：{info_release}早就不是能压回去的征兆，"
        f"而是已经把真正的危险拖到了脚边。{observer}还站在能看见他的位置上，真正的追索却已经逼近到再拖一步就会砸穿体面的距离。"
        f"{world_pressure}。"
        f"{_ensure_sentence(emotion)}"
    )


def _render_last_buffer(protagonist: str, observer: str, beat: dict[str, Any]) -> str:
    emotion = _replace_role_labels(
        _sanitize_fragment(beat.get("micro_hook") or beat.get("emotion_push", "事情已经逼到必须立刻回应")),
        protagonist,
    )
    return (
        f"{protagonist}知道自己没有继续装作无事的余地了，连{observer}那一点刻意压低的呼吸都像在提醒他，"
        f"真正的麻烦已经逼到只剩下一步的地方，再拖下去，连最迟的补救都会变成更响的暴露。{_ensure_sentence(emotion)}"
    )


def _build_trial_report(
    chapter_id: str,
    text: str,
    beats: list[dict[str, Any]],
    chapter_goal: dict[str, Any],
    target_length: int,
    meta_scan: dict[str, Any],
) -> dict[str, Any]:
    paragraphs = split_paragraphs(text)
    structure_breakpoints = _detect_structure_breakpoints(paragraphs, beats)
    if meta_scan.get("issue_count"):
        structure_breakpoints.append(
            {
                "issue_type": "planning_meta_leak",
                "severity": "high",
                "detail": f"检测到 {meta_scan['issue_count']} 处规划层/合同层泄漏，当前 trial 不能进入 full draft。",
            }
        )
    pacing_breakpoints = _detect_pacing_breakpoints(text, paragraphs, beats, target_length)
    suggestions = _build_trial_revision_suggestions(
        structure_breakpoints=structure_breakpoints,
        pacing_breakpoints=pacing_breakpoints,
        chapter_goal=chapter_goal,
        beats=beats,
    )
    passed = not structure_breakpoints and not pacing_breakpoints
    return {
        "chapter_id": chapter_id,
        "mode": "trial",
        "passed": passed,
        "summary": "试写报告已生成，可用于判断是否进入 full draft。",
        "coverage": {
            "beat_count": len(beats),
            "paragraph_count": len(paragraphs),
            "cjk_characters": count_cjk_characters(text),
            "target_cjk_characters": target_length,
        },
        "meta_leak_scan": meta_scan,
        "structure_breakpoints": structure_breakpoints,
        "pacing_breakpoints": pacing_breakpoints,
        "revision_suggestions": suggestions,
        "revision_route": _build_trial_revision_route(chapter_id, passed),
    }


def _build_trial_revision_route(chapter_id: str, passed: bool) -> dict[str, Any]:
    if passed:
        return {
            "next_stage": "full_draft",
            "recommended_next": [
                f"ensure-prereq <project_id> full_draft --chapter-id {chapter_id}",
                f"draft-chapter --chapter-id {chapter_id} --mode full",
            ],
            "rationale": "trial 报告通过，可继续进入整章生成。",
        }
    return {
        "next_stage": "plan_revise",
        "recommended_next": [
            f"/plan-revise <project_id> {chapter_id}",
            f"export-prompt-pack --chapter-id {chapter_id} --mode trial",
            f"draft-chapter --chapter-id {chapter_id} --mode trial",
        ],
        "rationale": "trial 报告未通过，应先通过独立的 plan revise 入口回修 planning source，再重新试写。",
    }


def _detect_structure_breakpoints(
    paragraphs: list[str],
    beats: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    expected_paragraphs = len(beats) * 2
    if len(paragraphs) < expected_paragraphs:
        issues.append(
            {
                "issue_type": "missing_beat_landing",
                "severity": "high",
                "detail": "试写段落数不足，至少有一个 beat 没有落成双段结构。",
            }
        )
    if paragraphs and not _has_trial_hook(paragraphs[-1], beats[-1] if beats else {}):
        issues.append(
            {
                "issue_type": "weak_trial_hook",
                "severity": "medium",
                "detail": "试写收尾还没有形成明确的追更钩子或危机门槛。",
            }
        )
    return issues


def _detect_pacing_breakpoints(
    text: str,
    paragraphs: list[str],
    beats: list[dict[str, Any]],
    target_length: int,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    cjk_count = count_cjk_characters(text)
    if cjk_count < target_length:
        issues.append(
            {
                "issue_type": "under_target_length",
                "severity": "medium",
                "detail": f"试写当前约 {cjk_count} 字，尚未达到 {target_length} 字目标。",
            }
        )
    if text.count("“") < _expected_trial_dialogue_count(beats):
        issues.append(
            {
                "issue_type": "low_dialogue_presence",
                "severity": "medium",
                "detail": "试写对白参与度偏低，节奏推进容易只剩说明。",
            }
        )
    repeated_openings = _repeated_opening_count(paragraphs)
    if repeated_openings:
        issues.append(
            {
                "issue_type": "repeated_opening",
                "severity": "low",
                "detail": f"检测到 {repeated_openings} 组段落起手近似重复，节奏可能趋同。",
            }
        )
    return issues


def _build_trial_revision_suggestions(
    structure_breakpoints: list[dict[str, Any]],
    pacing_breakpoints: list[dict[str, Any]],
    chapter_goal: dict[str, Any],
    beats: list[dict[str, Any]],
) -> list[str]:
    suggestions: list[str] = []
    if any(item["issue_type"] == "planning_meta_leak" for item in structure_breakpoints):
        suggestions.append("先回收 scene beats 和 draft 里的合同句，保证正文只保留动作、关系和信息落点。")
    if any(item["issue_type"] == "weak_trial_hook" for item in structure_breakpoints):
        suggestions.append("回到章末 beat，补强下一步必须立刻应对的危机或问题句。")
    if any(item["issue_type"] == "missing_beat_landing" for item in structure_breakpoints):
        suggestions.append("检查 trial 使用的每个 beat 是否都已落成动作段加回应段，避免跳步。")
    if any(item["issue_type"] == "under_target_length" for item in pacing_breakpoints):
        suggestions.append("在不新增旁支的前提下，把冲突、对白和信息释放写完整，再进入 full draft。")
    if any(item["issue_type"] == "low_dialogue_presence" for item in pacing_breakpoints):
        suggestions.append("为试探或施压类 beat 增加短对白，让关系推进和情节推进同时落地。")
    if any(item["issue_type"] == "repeated_opening" for item in pacing_breakpoints):
        suggestions.append("调整段落起手句型，避免多个 beat 都以同一压迫句开头。")
    if not suggestions:
        suggestions.append(
            f"试写已通过基础 gate，可围绕 {chapter_goal.get('chapter_role', '当前章节任务')} 继续扩写 full draft。"
        )
    if beats and len(suggestions) < 3:
        suggestions.append("保留现有 beat 顺序，full draft 时优先扩写信息落点和段尾钩子，不要另起旁支。")
    return suggestions[:3]


def _expected_trial_dialogue_count(beats: list[dict[str, Any]]) -> int:
    dialogue_forward_types = {"relationship_probe", "crisis_lockdown"}
    dialogue_beats = sum(1 for beat in beats if beat.get("beat_type") in dialogue_forward_types)
    if not beats:
        return 0
    return max(1, dialogue_beats)


def _has_trial_hook(paragraph: str, beat: dict[str, Any]) -> bool:
    hook_markers = ["下一章", "必须", "已经逼近", "立刻", "不能再", "追索", "危险"]
    if any(marker in paragraph for marker in hook_markers):
        return True
    return any(cue in paragraph for cue in _trial_hook_cues(beat))


def _trial_hook_cues(beat: dict[str, Any]) -> list[str]:
    writer_view = beat.get("writer_view", {}) if isinstance(beat.get("writer_view"), dict) else {}
    cues = [
        writer_view.get("closing_hook", ""),
        beat.get("micro_hook", ""),
        beat.get("emotion_push", ""),
    ]
    return [cue for cue in (_sanitize_fragment(str(item)) for item in cues) if len(cue) >= 4]


def _repeated_opening_count(paragraphs: list[str]) -> int:
    opening_counter: dict[str, int] = {}
    for paragraph in paragraphs:
        opener = _opening_signature(paragraph)
        opening_counter[opener] = opening_counter.get(opener, 0) + 1
    return sum(count - 1 for count in opening_counter.values() if count > 1)


def _opening_signature(text: str) -> str:
    compact = re.sub(r"\s+", "", text)
    return compact[:18]


def _build_draft_metrics(text: str, beats: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    paragraphs = split_paragraphs(text)
    paragraph_count = max(len(paragraphs), 1)
    conflict_ratio = round(
        sum(1 for paragraph in paragraphs if any(marker in paragraph for marker in CONFLICT_MARKERS)) / paragraph_count,
        2,
    )
    dialogue_ratio = round(
        sum(1 for paragraph in paragraphs if "“" in paragraph) / paragraph_count,
        2,
    )
    information_ratio = round(
        sum(1 for paragraph in paragraphs if any(marker in paragraph for marker in INFO_RELEASE_MARKERS)) / paragraph_count,
        2,
    )
    ending_hook = _ending_hook_strength(paragraphs[-1] if paragraphs else "")
    repeated_opening_rate = round(_repeated_opening_count(paragraphs) / paragraph_count, 2)
    duplicate_rate = round(_approx_duplicate_paragraph_rate(paragraphs), 2)
    return {
        "mode": mode,
        "paragraph_count": len(paragraphs),
        "cjk_characters": count_cjk_characters(text),
        "scene_strategy_coverage": _scene_strategy_coverage(beats),
        "conflict_paragraph_ratio": conflict_ratio,
        "dialogue_paragraph_ratio": dialogue_ratio,
        "information_release_paragraph_ratio": information_ratio,
        "ending_hook_strength": ending_hook,
        "repeated_opening_rate": repeated_opening_rate,
        "approx_duplicate_paragraph_rate": duplicate_rate,
    }


def _build_meta_leak_report(text: str) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    for pattern, issue_type in META_LEAK_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            sample = matches[0] if isinstance(matches[0], str) else ""
            issues.append(
                {
                    "issue_type": issue_type,
                    "count": len(matches),
                    "sample": str(sample)[:80],
                }
            )
    return {
        "passed": not issues,
        "issue_count": len(issues),
        "issues": issues,
        "summary": "未检测到规划层泄漏。" if not issues else f"检测到 {len(issues)} 类规划层泄漏风险。",
    }


def _scene_strategy_coverage(beats: list[dict[str, Any]]) -> dict[str, int]:
    coverage: dict[str, int] = {}
    for beat in beats:
        beat_type = beat.get("beat_type", "anomaly_escalation")
        coverage[beat_type] = coverage.get(beat_type, 0) + 1
    return coverage


def _ending_hook_strength(paragraph: str) -> dict[str, Any]:
    score = sum(1 for marker in HOOK_STRENGTH_MARKERS if marker in paragraph)
    if "？" in paragraph or "?" in paragraph:
        score += 1
    if score >= 4:
        label = "strong"
    elif score >= 2:
        label = "medium"
    else:
        label = "weak"
    return {"score": min(score, 5), "label": label}


def _approx_duplicate_paragraph_rate(paragraphs: list[str]) -> float:
    if not paragraphs:
        return 0.0
    normalized_counts: dict[str, int] = {}
    for paragraph in paragraphs:
        normalized = _normalize_for_compare(paragraph)
        normalized_counts[normalized] = normalized_counts.get(normalized, 0) + 1
    duplicates = sum(count - 1 for count in normalized_counts.values() if count > 1)
    return duplicates / len(paragraphs)


def _normalize_for_compare(text: str) -> str:
    return re.sub(r"[\s，。！？、；：“”‘’\-]", "", text)
