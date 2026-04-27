from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
from typing import Any

from scripts.analyze_reference import analyze_reference
from scripts.bootstrap_project import bootstrap_project
from scripts.build_dna import build_dna
from scripts.audit_v2_paths import audit_v2_paths
from scripts.chapter_room import chapter_room, confirm_chapter_room
from scripts.common import (
    ENGINE_ROOT,
    canonical_stage_id,
    file_sha256,
    get_project_root,
    read_json,
    read_json_if_exists,
    read_text,
    write_json,
    write_pending_confirmation,
    write_text,
)
from scripts.draft_chapter import (
    _approx_duplicate_paragraph_rate,
    _opening_signature,
    _render_beat_block,
    _render_bridge_paragraph,
)
from scripts.bridge.merge_runtime_facts import analyze_runtime_fact_conflicts
from scripts.retrieve_assets import retrieve_assets
from scripts.scene_room import _build_outline_sources, confirm_scene_room, scene_room
from scripts.regression.v200_support import (
    FIXTURE_PROJECT_ID,
    REFERENCE_FILE,
    TEST_ROOT,
    _remove_project_if_exists,
    prepare_output_root,
    prepare_regression_project_id,
    _seed_reference,
    run_v200_chain,
)
from scripts.regression.run_v201_skill_contract_regression import run_v201_skill_contract_regression
from scripts.story_room import confirm_story_room, story_room


def run_v200_focused_regressions(output_root: Path | None = None) -> dict[str, Any]:
    requested_root = output_root or TEST_ROOT
    root = prepare_output_root(requested_root)

    fixture_project_id = prepare_regression_project_id(FIXTURE_PROJECT_ID)
    chain_payload = run_v200_chain(root, fixture_project_id)
    contract_report = chain_payload.get("v2_contract_report", {})
    schema_validation = chain_payload.get("schema_validation", {})
    claude_audit = chain_payload.get("claude_audit", {})
    next_chapter_prereq = chain_payload.get("next_chapter_prereq", {})
    review_report = chain_payload.get("review_report", {})
    draft_diversity = _draft_diversity_probe()
    story_setup_proposal = _story_setup_proposal_probe()
    story_setup_confirm_failure = _story_setup_confirm_failure_probe()
    story_setup_scoped_publish = _story_setup_scoped_publish_probe()
    story_setup_lifecycle_probe = _story_setup_lifecycle_probe()
    story_setup_consumers = _story_setup_consumer_probe(chain_payload)
    chapter_planning_probe = _chapter_planning_projection_probe()
    schema_drift_probe = _schema_drift_probe(chain_payload)
    v2_only_skill_probe = _v2_only_skill_probe(claude_audit)
    discussion_contract_probe = _discussion_contract_probe(claude_audit)
    skill_contract_regression = run_v201_skill_contract_regression(root / "v201_skill_contract_regression")
    authoring_prompt_trace_probe = _authoring_prompt_trace_probe()
    failure_mode_route_probe = _failure_mode_route_probe(chain_payload)
    branch_skill_contract_probe = _branch_skill_contract_probe(claude_audit, skill_contract_regression)
    path_audit = audit_v2_paths(fixture_project_id, output_file=root / "v2_path_audit.json")
    runtime_conflict_probe = _runtime_fact_conflict_probe()
    checks = [
        _check(
            "12.8.1.a",
            "clean fixture 项目和快照都已重建",
            bool(chain_payload.get("project_root")) and bool(chain_payload.get("snapshot_dir")),
            f"project={chain_payload.get('project_root', '')}; snapshot={chain_payload.get('snapshot_dir', '')}",
        ),
        _check(
            "12.8.1.b",
            "source_assets 三层输入已齐备",
            contract_report.get("checks", {}).get("source_assets_ready", False),
            str(contract_report.get("issues", [])),
        ),
        _check(
            "12.8.1.c",
            "story-room proposal 只产出 source_assets，confirm 后 story setup 已进入 bridge 可消费态",
            story_setup_proposal.get("passed", False),
            (
                f"paths={story_setup_proposal.get('proposed_paths', [])}; "
                f"readiness={story_setup_proposal.get('readiness_status', 'missing')}; "
                f"stage={story_setup_proposal.get('workflow_stage_after_confirm', '')}"
            ),
        ),
        _check(
            "12.8.1.d",
            "confirm-stage story_setup 若 schema 校验失败则不会推进 workflow",
            story_setup_confirm_failure.get("passed", False),
            (
                f"error={story_setup_confirm_failure.get('error', '')}; "
                f"stage={story_setup_confirm_failure.get('workflow_stage_after_failure', '')}; "
                f"progress={story_setup_confirm_failure.get('progress_stage_after_failure', '')}; "
                f"rollback={story_setup_confirm_failure.get('rolled_back', False)}; "
                f"pending={story_setup_confirm_failure.get('pending_restored', False)}"
            ),
        ),
        _check(
            "12.8.1.e",
            "story_setup 支持 asset-level proposal 与 scoped publish 语义",
            story_setup_scoped_publish.get("passed", False),
            (
                f"character_scope={story_setup_scoped_publish.get('character_scope', 'missing')}; "
                f"world_scope={story_setup_scoped_publish.get('world_scope', 'missing')}; "
                f"workflow_stage={story_setup_scoped_publish.get('workflow_stage', 'missing')}"
            ),
        ),
        _check(
            "12.8.1.f",
            "lifecycle_status 会重算 manifest，并驱动 active-only thread/world projection",
            story_setup_lifecycle_probe.get("passed", False),
            (
                f"character_manifest={story_setup_lifecycle_probe.get('character_manifest', {})}; "
                f"world_manifest={story_setup_lifecycle_probe.get('world_manifest', {})}; "
                f"hooks={story_setup_lifecycle_probe.get('hook_count', 'missing')}; "
                f"foreshadows={story_setup_lifecycle_probe.get('foreshadow_count', 'missing')}"
            ),
        ),
        _check(
            "12.8.2.a",
            "published/base_views 与 effective_views 已按 v2 路径生成",
            contract_report.get("checks", {}).get("published_views_ready", False)
            and contract_report.get("checks", {}).get("base_views_ready", False)
            and contract_report.get("checks", {}).get("effective_views_ready", False),
            str(contract_report.get("statuses", {})),
        ),
        _check(
            "12.8.2.b",
            "published/compiled/chapters/ch001 产物包完整",
            contract_report.get("checks", {}).get("compiled_pack_ready", False),
            str(contract_report.get("issues", [])),
        ),
        _check(
            "12.8.2.c",
            "review -> rewrite -> finalize -> update-canon 主链已闭环",
            bool(review_report.get("passed", False)) and chain_payload.get("review_recovered_by_rewrite", False),
            review_report.get("summary", ""),
        ),
        _check(
            "12.8.2.d",
            "runtime facts / evidence / apply report 完整且冲突已清空",
            contract_report.get("checks", {}).get("runtime_fact_chain_ready", False)
            and contract_report.get("checks", {}).get("evidence_ready", False)
            and contract_report.get("checks", {}).get("runtime_conflict_clear", False),
            str(contract_report.get("statuses", {})),
        ),
        _check(
            "12.8.2.e",
            "workflow 报告已刷新并且 ch002 scene_planning 前置通过",
            contract_report.get("checks", {}).get("workflow_reports_ready", False)
            and contract_report.get("checks", {}).get("next_chapter_ready", False)
            and not next_chapter_prereq.get("missing_requirements"),
            str(next_chapter_prereq.get("missing_requirements", [])),
        ),
        _check(
            "12.8.2.f",
            "schema validation 与 Claude Code audit 都通过",
            schema_validation.get("passed", False) and claude_audit.get("passed", False),
            f"schema={schema_validation.get('summary', '')}; audit={claude_audit.get('summary', '')}",
        ),
        _check(
            "12.8.2.g",
            "draft renderers 与 bridge 段不会退回重复起手模板",
            draft_diversity.get("passed", False),
            (
                f"paragraphs={draft_diversity.get('paragraph_count', 0)}; "
                f"reused_openings={draft_diversity.get('reused_opening_groups', 0)}; "
                f"duplicate_rate={draft_diversity.get('approx_duplicate_rate', 0.0)}"
            ),
        ),
        _check(
            "12.8.2.h",
            "chapter_room / scene_room / retrieve_assets / compile_context 可持续消费 story setup bridge 结果",
            story_setup_consumers.get("passed", False),
            (
                f"consumer_steps={story_setup_consumers.get('consumer_steps', {})}; "
                f"chapter_source={story_setup_consumers.get('chapter_room_consumer_source', 'missing')}; "
                f"scene_source={story_setup_consumers.get('scene_room_consumer_source', 'missing')}; "
                f"retrieval={story_setup_consumers.get('retrieval_status', 'missing')}; "
                f"context={story_setup_consumers.get('context_status', 'missing')}"
            ),
        ),
        _check(
            "12.8.2.i",
            "原始富形状误送入 retrieval/context 链时会被标红 schema_drift",
            schema_drift_probe.get("passed", False),
            (
                f"status={schema_drift_probe.get('retrieval_status', 'missing')}; "
                f"health={schema_drift_probe.get('retrieval_health_status', 'missing')}"
            ),
        ),
        _check(
            "12.8.2.j",
            "story setup 相关 skills 只保留 v2 定义，审计硬检查通过",
            v2_only_skill_probe.get("passed", False),
            str(v2_only_skill_probe.get("failing_checks", [])),
        ),
        _check(
            "12.8.2.k",
            "discussion agents、planning discussion agents、scoped proposal skills 与 CLAUDE contract 已进入 ready 状态",
            discussion_contract_probe.get("passed", False),
            str(discussion_contract_probe.get("failing_checks", [])),
        ),
        _check(
            "12.8.2.l",
            "v2 路径审计未发现旧版 analysis/canon、单文件 story setup 或未标注 legacy mirror",
            path_audit.get("passed", False),
            str(path_audit.get("issues", [])),
        ),
        _check(
            "12.8.2.m",
            "chapter/scene planning 会优先消费 planning source，并显式记录 scope 与 fallback 标记",
            chapter_planning_probe.get("passed", False),
            (
                f"chapter_explicit={chapter_planning_probe.get('chapter_explicit_projected', False)}; "
                f"scene_explicit={chapter_planning_probe.get('scene_explicit_projected', False)}; "
                f"chapter_scope={chapter_planning_probe.get('chapter_confirm_scope', 'missing')}; "
                f"scene_scope={chapter_planning_probe.get('scene_confirm_scope', 'missing')}; "
                f"chapter_fallback={chapter_planning_probe.get('chapter_fallback_marked', False)}; "
                f"scene_fallback={chapter_planning_probe.get('scene_fallback_marked', False)}"
            ),
        ),
        _check(
            "12.8.3.a",
            "runtime facts 可识别硬冲突，并允许 replace/supersede 策略安全推进",
            runtime_conflict_probe.get("passed", False),
            (
                f"hard_conflicts={runtime_conflict_probe.get('hard_conflict_count', 'missing')}; "
                f"rejected={runtime_conflict_probe.get('rejected_fact_ids', [])}; "
                f"applied={runtime_conflict_probe.get('applied_fact_ids', [])}"
            ),
        ),
        _check(
            "12.8.3.b",
            "freshness 将未来章节 compiled pack 缺失标为 expected_missing，不阻塞当前阶段",
            contract_report.get("statuses", {}).get("freshness_overall_status") == "ready",
            str(contract_report.get("statuses", {})),
        ),
        _check(
            "15.9.1.a",
            "skill contract regression 覆盖 README、skills、agents、docs 的关键 wording 与路径 contract",
            skill_contract_regression.get("passed", False),
            skill_contract_regression.get("summary", ""),
        ),
        _check(
            "15.9.1.b",
            "authoring_setup 已进入 prompt trace 观测项",
            authoring_prompt_trace_probe.get("passed", False),
            str(authoring_prompt_trace_probe.get("missing", [])),
        ),
        _check(
            "15.9.1.c",
            "failure_mode_policy 已形成 planning anti-ai、draft self-check、review/finalize gate 回归口径",
            failure_mode_route_probe.get("passed", False),
            str(failure_mode_route_probe),
        ),
        _check(
            "15.9.1.d",
            "branch skill contract 已纳入 audit 与 regression",
            branch_skill_contract_probe.get("passed", False),
            str(branch_skill_contract_probe.get("failing_checks", [])),
        ),
    ]
    passed = chain_payload.get("passed", False) and all(item["passed"] for item in checks)
    payload = {
        "passed": passed,
        "output_root": str(root),
        "preferred_output_root": str(requested_root),
        "project_id": chain_payload.get("project_id", FIXTURE_PROJECT_ID),
        "project_root": chain_payload.get("project_root", ""),
        "snapshot_dir": chain_payload.get("snapshot_dir", ""),
        "checks": checks,
        "chain_passed": chain_payload.get("passed", False),
        "review_recovered_by_rewrite": chain_payload.get("review_recovered_by_rewrite", False),
        "schema_validation": schema_validation,
        "claude_audit": claude_audit,
        "draft_diversity_probe": draft_diversity,
        "story_setup_proposal_probe": story_setup_proposal,
        "story_setup_confirm_failure_probe": story_setup_confirm_failure,
        "story_setup_scoped_publish_probe": story_setup_scoped_publish,
        "story_setup_lifecycle_probe": story_setup_lifecycle_probe,
        "story_setup_consumer_probe": story_setup_consumers,
        "chapter_planning_probe": chapter_planning_probe,
        "schema_drift_probe": schema_drift_probe,
        "v2_only_skill_probe": v2_only_skill_probe,
        "discussion_contract_probe": discussion_contract_probe,
        "skill_contract_regression": skill_contract_regression,
        "authoring_prompt_trace_probe": authoring_prompt_trace_probe,
        "failure_mode_route_probe": failure_mode_route_probe,
        "branch_skill_contract_probe": branch_skill_contract_probe,
        "path_audit": path_audit,
        "runtime_conflict_probe": runtime_conflict_probe,
        "v2_contract_report": contract_report,
        "next_chapter_prereq": next_chapter_prereq,
        "step_results": chain_payload.get("step_results", []),
        "issues": chain_payload.get("issues", []),
        "artifacts": [
            *chain_payload.get("artifacts", []),
            str(root / "focused_regressions.json"),
            str(root / "focused_regressions.md"),
        ],
    }
    write_json(root / "focused_regressions.json", payload)
    write_text(root / "focused_regressions.md", _render_report(payload))
    return {
        "passed": passed,
        "summary": (
            "已完成 v2.0.0 focused regressions，clean fixture 与 v2 契约检查全部通过。"
            if passed
            else f"v2.0.0 focused regressions 已执行，但仍有未通过项，请查看 {root / 'focused_regressions.md'}。"
        ),
        "report_file": str(root / "focused_regressions.json"),
        "output_root": str(root),
    }


def _check(check_id: str, description: str, passed: bool, evidence: str) -> dict[str, Any]:
    return {
        "id": check_id,
        "description": description,
        "passed": passed,
        "evidence": evidence,
    }


def _draft_diversity_probe() -> dict[str, Any]:
    protagonist = "林霄"
    observer = "顾闻"
    story_core = {"one_line_hook": "那道贴着耳根响起的低语"}
    chapter_goal = {"must_achieve": ["先把怀疑坐实"], "chapter_role": "第一轮试探"}
    beats = [
        {
            "beat_type": "opening_pressure",
            "visible_action": "压住指节那一下发紧",
            "beat_goal": "先把局势稳住",
            "beat_conflict": "那道低语已经逼近到不能装作没听见",
            "relationship_shift": "顾闻的警惕没有松开",
            "information_drop": "戒面那一下冷光比刚才更亮",
            "micro_hook": "下一步再慢一点就会露出更大的破绽",
            "emotion_curve": {"peak": "压迫贴脸", "end": "疑心更深"},
            "writer_view": {"world_pressure_hint": "规则代价已经追到眼前", "power_note": "他只能更早看见代价"},
            "active_role": observer,
        },
        {
            "beat_type": "anomaly_escalation",
            "visible_action": "借着侧身把戒面压进袖口",
            "beat_goal": "先遮住异动",
            "beat_conflict": "周围人的视线已经顺着裂口钉了过来",
            "relationship_shift": "顾闻没有说破，却看得更紧",
            "information_drop": "袖口下的温度忽然又烫了一层",
            "micro_hook": "异动已经在附近留下了可追索的痕迹",
            "emotion_curve": {"peak": "异样升级", "end": "警惕收紧"},
            "writer_view": {"power_note": "他被迫在更短时间里判断危险"},
            "active_role": observer,
        },
        {
            "beat_type": "relationship_probe",
            "visible_action": "把手指慢慢收回掌心",
            "beat_goal": "先稳住顾闻的怀疑",
            "beat_conflict": "顾闻只要再追问一句，异常就会被顶到明面上",
            "relationship_shift": "两人之间那层试探已经压得更实",
            "information_drop": "顾闻已经看见他手背上那一下迟滞",
            "micro_hook": "再下一句话就会碰到最不该碰的地方",
            "emotion_curve": {"peak": "试探加重", "end": "谁都不肯退"},
            "writer_view": {"relationship_constraint": "怀疑先坐实，和解还远"},
            "active_role": observer,
        },
        {
            "beat_type": "anomaly_escalation",
            "visible_action": "顺手把门把压回原位",
            "beat_goal": "先抹掉第二个破绽",
            "beat_conflict": "更高一层的追索已经顺着异动逼近走廊",
            "relationship_shift": "顾闻开始把他和外面的动静并到一起看",
            "information_drop": "门缝外那一下脚步停得太准",
            "micro_hook": "真正的追索已经靠到能听清呼吸的位置",
            "emotion_curve": {"peak": "危险落近", "end": "退路变窄"},
            "writer_view": {"power_note": "他不能再靠侥幸把局势拖过去"},
            "active_role": observer,
        },
        {
            "beat_type": "information_reveal",
            "visible_action": "把目光从门缝挪回顾闻脸上",
            "beat_goal": "先确认追索源头",
            "beat_conflict": "一旦认下源头，他就得立刻承担后果",
            "relationship_shift": "顾闻已经从沉默里读到了答案的一部分",
            "information_drop": "那阵脚步不是路过，而是在门外停下来等他出错",
            "micro_hook": "答案还没说出口，代价已经先压到门口",
            "emotion_curve": {"peak": "真相落地", "end": "没有回头路"},
            "active_role": observer,
        },
        {
            "beat_type": "reverse_hook",
            "visible_action": "把外套拉链又往上提了一寸",
            "beat_goal": "先把最后一层破绽压住",
            "beat_conflict": "门外的人已经等到只差他先露出那一步",
            "relationship_shift": "顾闻不再逼问，反而像在等他自己承认",
            "information_drop": "门外那道影子没有离开，反而更近了",
            "micro_hook": "现在再拖一步，真正的麻烦就会直接撞进来",
            "emotion_curve": {"peak": "后手逼近", "end": "必须立刻应对"},
            "active_role": observer,
        },
    ]
    paragraphs: list[str] = []
    for beat_index, beat in enumerate(beats, start=1):
        paragraphs.extend(
            _render_beat_block(
                protagonist=protagonist,
                observer=observer,
                beat=beat,
                permission_pack={},
                story_core=story_core,
                chapter_goal=chapter_goal,
                beat_index=beat_index,
                total_beats=len(beats),
                mode="full",
            )
        )
    for bridge_index, beat in enumerate(beats[:4], start=1):
        paragraphs.append(
            _render_bridge_paragraph(
                protagonist=protagonist,
                observer=observer,
                beat=beat,
                chapter_goal=chapter_goal,
                bridge_index=bridge_index,
                mode="full",
            )
        )

    opening_counts = Counter(_opening_signature(paragraph) for paragraph in paragraphs if paragraph.strip())
    reused = {key: count for key, count in opening_counts.items() if count > 1 and key}
    duplicate_rate = round(_approx_duplicate_paragraph_rate(paragraphs), 3)
    return {
        "passed": not reused and duplicate_rate == 0.0,
        "paragraph_count": len(paragraphs),
        "reused_opening_groups": len(reused),
        "reused_opening_samples": list(reused.items())[:3],
        "approx_duplicate_rate": duplicate_rate,
    }


def _chapter_planning_projection_probe() -> dict[str, Any]:
    project_id = prepare_regression_project_id("v200_planning_source_probe")
    try:
        project_root = _prepare_story_setup_probe_project(project_id)
        confirm_story_room(project_id, scope="bundle")

        chapter_room(
            project_id,
            chapter_id="ch001",
            brief="先验证 fallback 路径：危险门缝先压脸，再让角色被迫试探回应。",
        )
        chapter_fallback_proposal = read_json(project_root / "workflow/pending_confirmations/chapter_planning_ch001.json")
        chapter_fallback_preview = chapter_fallback_proposal.get("preview", {})
        chapter_fallback_marked = (
            chapter_fallback_preview.get("chapter_plan_source_ready") is True
            and chapter_fallback_preview.get("chapter_projector_primary_source") == "fallback"
            and chapter_fallback_preview.get("chapter_template_fallback_used") is True
        )

        chapter_plan_source_a = _chapter_plan_source_fixture(
            discussion_summary="冷库停电样本。",
            user_intent_summary="把冷库停电和第一次主动摸黑追索压到主角脸上。",
            role="把封闭空间压力和主动追索同时坐实。",
            must_hit_events=[
                "冷库应急灯失灵，主角只能沿着冰封闸门摸黑前进。",
                "监察员在冷凝水脚印里发现主角提前行动的痕迹。",
            ],
            scene_axes=[
                {
                    "label": "冷库停电",
                    "scene_title_hint": "冰封闸门",
                    "who": "主角与库房管理员",
                    "what": "冷库整片断电，主角必须逆着冷气源头摸进去确认异常。",
                    "why": "先把封闭空间危险压成现场动作。",
                    "where": "地下冷库区",
                    "when": "凌晨补货后",
                    "how": "靠应急灯失灵和冷凝水痕迹制造压迫。",
                },
                {
                    "label": "冷凝水脚印",
                    "scene_title_hint": "试探回声",
                    "who": "主角与监察员",
                    "what": "监察员顺着冷凝水脚印试探主角是否提前知道停电。",
                    "why": "把关系张力和异常压力绑到一起。",
                    "where": "冷库外缓冲通道",
                    "when": "断电刚恢复时",
                    "how": "用脚印、灯光反射和问询逼出第一轮试探。",
                },
                {
                    "label": "补光灯追索",
                    "scene_title_hint": "补光灯回头",
                    "who": "主角",
                    "what": "补光灯再次闪起，逼主角主动折返追索真正的异常落点。",
                    "why": "把被动求生推成第一次主动选择。",
                    "where": "冷库卸货口",
                    "when": "警戒线即将封死前",
                    "how": "通过回闪灯光和封门广播制造最后一拍压力。",
                },
            ],
            ending_hook="主角如果顺着补光灯折返，就会撞见更靠近核心的异常。",
            discussion_ref="probe:chapter:cold-storage",
        )
        chapter_plan_source_b = _chapter_plan_source_fixture(
            discussion_summary="高架误报样本。",
            user_intent_summary="把高架误报码和折返通道里的第一次主动拦截压成现场选择。",
            role="先让公共空间失序，再把主动拦截推成章节收口。",
            must_hit_events=[
                "高架误报码屏突然只剩主角能读懂的一行提示。",
                "主角必须在折返通道堵截下一次误报落点。",
            ],
            scene_axes=[
                {
                    "label": "误报码亮起",
                    "scene_title_hint": "误报码屏",
                    "who": "主角与站务员",
                    "what": "高架误报码屏滚出只对主角有意义的提示，让公共秩序瞬间失衡。",
                    "why": "把异常和人群压力绑到一起。",
                    "where": "高架换乘厅",
                    "when": "晚高峰换乘时",
                    "how": "借误报码屏和拥堵广播制造第一轮混乱。",
                },
                {
                    "label": "隔音墙试探",
                    "scene_title_hint": "隔音墙回波",
                    "who": "主角与监察员",
                    "what": "监察员在隔音墙回波里确认主角听见了不该听见的提示。",
                    "why": "让关系试探直接贴着公共风险发生。",
                    "where": "折返通道入口",
                    "when": "列车延误公告刚落下后",
                    "how": "靠回波、延误人群和封锁线逼主角表态。",
                },
                {
                    "label": "折返拦截",
                    "scene_title_hint": "折返通道",
                    "who": "主角",
                    "what": "主角抢在下一条误报兑现前冲进折返通道做第一次主动拦截。",
                    "why": "把章节结尾推成明确动作选择。",
                    "where": "高架折返层",
                    "when": "下一班车进站前",
                    "how": "让误报码和现场广播共同抬高最后一拍压力。",
                },
            ],
            ending_hook="主角一旦冲进折返通道，真正盯上他的那一方也会同步现身。",
            discussion_ref="probe:chapter:overpass",
        )
        chapter_plan_path_a = project_root / "chapters/ch001/chapter_plan_source_probe_a.json"
        chapter_plan_path_b = project_root / "chapters/ch001/chapter_plan_source_probe_b.json"
        write_json(chapter_plan_path_a, chapter_plan_source_a)
        write_json(chapter_plan_path_b, chapter_plan_source_b)

        chapter_room(
            project_id,
            chapter_id="ch001",
            plan_source=str(chapter_plan_path_a),
            proposal_scope="alignment",
            discussion_ref="probe:chapter:cold-storage",
        )
        proposal_a = read_json(project_root / "workflow/pending_confirmations/chapter_planning_ch001.json")
        outline_a = _proposal_content(proposal_a, "chapters/ch001/chapter_outline.json").get("outline", [])
        preview_a = proposal_a.get("preview", {})
        chapter_source_a = _proposal_content(proposal_a, "chapters/ch001/chapter_plan_source.json")

        chapter_room(
            project_id,
            chapter_id="ch001",
            plan_source=str(chapter_plan_path_b),
            proposal_scope="outline-patch",
            discussion_ref="probe:chapter:overpass",
        )
        proposal_b = read_json(project_root / "workflow/pending_confirmations/chapter_planning_ch001.json")
        outline_b = _proposal_content(proposal_b, "chapters/ch001/chapter_outline.json").get("outline", [])
        preview_b = proposal_b.get("preview", {})
        chapter_source_b = _proposal_content(proposal_b, "chapters/ch001/chapter_plan_source.json")

        outline_a_text = json.dumps(outline_a, ensure_ascii=False)
        outline_b_text = json.dumps(outline_b, ensure_ascii=False)
        chapter_a_projected = "冷库" in outline_a_text or "冰封闸门" in outline_a_text
        chapter_b_projected = "高架" in outline_b_text or "误报码屏" in outline_b_text or "折返通道" in outline_b_text
        outlines_differ = outline_a != outline_b
        chapter_source_ready = preview_a.get("chapter_plan_source_ready") is True and preview_b.get("chapter_plan_source_ready") is True
        chapter_primary_explicit = (
            preview_a.get("chapter_projector_primary_source") == "explicit"
            and preview_b.get("chapter_projector_primary_source") == "explicit"
        )
        chapter_fallback_fields = sorted(
            set(chapter_source_a.get("planning_trace", {}).get("fallback_fields", []))
            | set(chapter_source_b.get("planning_trace", {}).get("fallback_fields", []))
        )
        chapter_fallback_not_overreaching = (
            set(chapter_fallback_fields).issubset({"revision_notes"})
        )
        chapter_scope_metadata = proposal_a.get("proposal_scope") == "alignment" and proposal_b.get("proposal_scope") == "outline-patch"
        not_fixed_template = not _looks_like_fixed_outline(outline_a) and not _looks_like_fixed_outline(outline_b)

        confirm_chapter_room(project_id, chapter_id="ch001", scope="outline-patch")
        chapter_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
        chapter_confirm_scope = chapter_stage.get("confirmation_context", {}).get("proposal_scope", "")

        scene_room(project_id, "ch001", beat_count=4)
        scene_fallback_proposal = read_json(project_root / "workflow/pending_confirmations/scene_planning_ch001.json")
        scene_fallback_preview = scene_fallback_proposal.get("preview", {})
        scene_fallback_marked = (
            scene_fallback_preview.get("scene_plan_source_ready") is True
            and scene_fallback_preview.get("scene_projector_primary_source") == "fallback"
            and scene_fallback_preview.get("scene_template_fallback_used") is True
        )

        scene_plan_source_a = _scene_plan_source_fixture(
            discussion_summary="冷库 beat 样本。",
            beat_strategy="每拍都贴着冷库停电后的摸黑动作推进。",
            beat_titles=["冷库摸黑", "脚印试探", "补光灯折返"],
            keyword_queries=["冷库停电", "冰封闸门", "补光灯追索"],
            thread_id="thread_cold_storage",
            discussion_ref="probe:scene:cold-storage",
            query_character_ids=["char_observer"],
            query_thread_ids=["thread_cold_storage", "thread_cold_storage"],
        )
        scene_plan_source_b = _scene_plan_source_fixture(
            discussion_summary="高架 beat 样本。",
            beat_strategy="每拍都贴着高架误报码和折返通道的动作压力推进。",
            beat_titles=["误报码亮起", "隔音墙回波", "折返通道拦截"],
            keyword_queries=["高架误报码", "隔音墙回波", "折返通道"],
            thread_id="thread_overpass_alarm",
            discussion_ref="probe:scene:overpass",
            query_character_ids=["char_observer"],
            query_thread_ids=["thread_overpass_alarm", "thread_overpass_alarm"],
        )
        scene_plan_path_a = project_root / "chapters/ch001/scene_plan_source_probe_a.json"
        scene_plan_path_b = project_root / "chapters/ch001/scene_plan_source_probe_b.json"
        write_json(scene_plan_path_a, scene_plan_source_a)
        write_json(scene_plan_path_b, scene_plan_source_b)

        scene_room(
            project_id,
            "ch001",
            beat_count=4,
            plan_source=str(scene_plan_path_a),
            proposal_scope="beat-patch",
            discussion_ref="probe:scene:cold-storage",
        )
        proposal_scene_a = read_json(project_root / "workflow/pending_confirmations/scene_planning_ch001.json")
        beats_a = _proposal_content(proposal_scene_a, "chapters/ch001/scene_beats.json").get("beats", [])
        query_a = _proposal_content(proposal_scene_a, "chapters/ch001/context_query.json")
        permission_a = _proposal_content(proposal_scene_a, "chapters/ch001/context_permission_source.json")
        preview_scene_a = proposal_scene_a.get("preview", {})
        scene_source_a = _proposal_content(proposal_scene_a, "chapters/ch001/scene_plan_source.json")
        confirm_scene_room(project_id, chapter_id="ch001", scope="beat-patch")
        scene_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
        scene_confirm_scope = scene_stage.get("confirmation_context", {}).get("proposal_scope", "")

        scene_room(
            project_id,
            "ch001",
            beat_count=4,
            plan_source=str(scene_plan_path_b),
            proposal_scope="bundle",
            discussion_ref="probe:scene:overpass",
        )
        proposal_scene_b = read_json(project_root / "workflow/pending_confirmations/scene_planning_ch001.json")
        beats_b = _proposal_content(proposal_scene_b, "chapters/ch001/scene_beats.json").get("beats", [])
        query_b = _proposal_content(proposal_scene_b, "chapters/ch001/context_query.json")
        permission_b = _proposal_content(proposal_scene_b, "chapters/ch001/context_permission_source.json")
        preview_scene_b = proposal_scene_b.get("preview", {})
        scene_source_b = _proposal_content(proposal_scene_b, "chapters/ch001/scene_plan_source.json")

        beats_a_text = json.dumps(beats_a, ensure_ascii=False)
        beats_b_text = json.dumps(beats_b, ensure_ascii=False)
        scene_a_projected = "冷库" in beats_a_text or "补光灯" in beats_a_text
        scene_b_projected = "高架" in beats_b_text or "误报码" in beats_b_text or "折返通道" in beats_b_text
        beats_differ = beats_a != beats_b
        scene_source_ready = preview_scene_a.get("scene_plan_source_ready") is True and preview_scene_b.get("scene_plan_source_ready") is True
        scene_primary_explicit = (
            preview_scene_a.get("scene_projector_primary_source") == "explicit"
            and preview_scene_b.get("scene_projector_primary_source") == "explicit"
        )
        scene_fallback_fields = sorted(
            set(scene_source_a.get("planning_trace", {}).get("fallback_fields", []))
            | set(scene_source_b.get("planning_trace", {}).get("fallback_fields", []))
        )
        scene_fallback_not_overreaching = (
            set(scene_fallback_fields).issubset({"revision_notes"})
        )
        scene_scope_metadata = (
            proposal_scene_a.get("proposal_scope") == "beat-patch"
            and proposal_scene_b.get("proposal_scope") == "bundle"
            and scene_confirm_scope == "beat-patch"
        )
        canonical_query_stable = _canonical_query_shape(query_a) and _canonical_query_shape(query_b)
        protagonist_recalled = all(
            "char_protagonist" in query.get("character_ids", [])
            for query in [query_a, query_b]
        )
        thread_ids_deduped = all(
            len(query.get("thread_ids", [])) == len(set(query.get("thread_ids", [])))
            for query in [query_a, query_b]
        )
        forbidden_character_excluded = all(
            "char_lou_yi" not in query.get("character_ids", [])
            for query in [query_a, query_b]
        )
        canonical_permission_stable = _canonical_permission_shape(permission_a) and _canonical_permission_shape(permission_b)

        return {
            "passed": (
                chapter_fallback_marked
                and chapter_a_projected
                and chapter_b_projected
                and chapter_source_ready
                and chapter_primary_explicit
                and chapter_fallback_not_overreaching
                and chapter_scope_metadata
                and chapter_confirm_scope == "outline-patch"
                and outlines_differ
                and not_fixed_template
                and scene_fallback_marked
                and scene_a_projected
                and scene_b_projected
                and scene_source_ready
                and scene_primary_explicit
                and scene_fallback_not_overreaching
                and scene_scope_metadata
                and beats_differ
                and canonical_query_stable
                and protagonist_recalled
                and thread_ids_deduped
                and forbidden_character_excluded
                and canonical_permission_stable
            ),
            "chapter_plan_source_ready": chapter_source_ready,
            "chapter_projector_primary_source": preview_b.get("chapter_projector_primary_source", "missing"),
            "chapter_template_fallback_used": preview_b.get("chapter_template_fallback_used", True),
            "chapter_explicit_projected": chapter_a_projected and chapter_b_projected,
            "chapter_fallback_marked": chapter_fallback_marked,
            "chapter_fallback_fields": chapter_fallback_fields,
            "chapter_confirm_scope": chapter_confirm_scope,
            "outlines_differ": outlines_differ,
            "not_fixed_template": not_fixed_template,
            "scene_plan_source_ready": scene_source_ready,
            "scene_projector_primary_source": preview_scene_b.get("scene_projector_primary_source", "missing"),
            "scene_template_fallback_used": preview_scene_b.get("scene_template_fallback_used", True),
            "scene_explicit_projected": scene_a_projected and scene_b_projected,
            "scene_fallback_marked": scene_fallback_marked,
            "scene_fallback_fields": scene_fallback_fields,
            "scene_confirm_scope": scene_confirm_scope,
            "beats_differ": beats_differ,
            "canonical_query_stable": canonical_query_stable,
            "protagonist_recalled": protagonist_recalled,
            "thread_ids_deduped": thread_ids_deduped,
            "forbidden_character_excluded": forbidden_character_excluded,
            "canonical_permission_stable": canonical_permission_stable,
        }
    finally:
        _remove_project_if_exists(project_id, strict=False)


def _proposal_content(proposal_payload: dict[str, Any], target_path: str) -> dict[str, Any]:
    for item in proposal_payload.get("proposed_files", []):
        if item.get("path") == target_path:
            return item.get("content", {})
    return {}


def _chapter_plan_source_fixture(
    *,
    discussion_summary: str,
    user_intent_summary: str,
    role: str,
    must_hit_events: list[str],
    scene_axes: list[dict[str, Any]],
    ending_hook: str,
    discussion_ref: str,
) -> dict[str, Any]:
    return {
        "discussion_summary": discussion_summary,
        "user_intent_summary": user_intent_summary,
        "chapter_role_options": [role],
        "must_hit_events": must_hit_events,
        "must_keep_constraints": ["先把危险压成现场动作，再解释设定。"],
        "forbidden_moves": ["不要把说明性独白当成冲突推进。"],
        "relationship_focus": {
            "pair": "主角-监察员",
            "from": "互相试探",
            "to": "互相盯防",
            "progress_mode": "通过现场误判和跟进动作升级关系压力。",
        },
        "information_release_budget": {
            "surface_truths": ["异常正在现实层兑现。"],
            "withheld_truths": ["幕后追索者真实身份。"],
            "release_rule": "只交付现场危险，不提前交付解释。",
        },
        "emotion_curve_target": ["压迫感", "追更欲"],
        "ending_hook_options": [ending_hook],
        "scene_count_target": len(scene_axes),
        "candidate_scene_axes": scene_axes,
        "alignment_notes": [discussion_summary],
        "revision_notes": [],
        "source_discussion_ref": discussion_ref,
        "user_confirmed_constraints": [user_intent_summary],
    }


def _scene_plan_source_fixture(
    *,
    discussion_summary: str,
    beat_strategy: str,
    beat_titles: list[str],
    keyword_queries: list[str],
    thread_id: str,
    discussion_ref: str,
    query_character_ids: list[str] | None = None,
    query_thread_ids: list[str] | None = None,
    active_cast_focus: list[str] | None = None,
) -> dict[str, Any]:
    beat_candidates = []
    for index, title in enumerate(beat_titles, start=1):
        beat_candidates.append(
            {
                "beat_id": index,
                "title": title,
                "goal": f"让{title}对应的动作压力直接把主角往前逼一步。",
                "conflict": f"{title}发生时，主角没有余裕再维持表面正常。",
                "turn": f"{title}之后，下一层异常痕迹已经贴到眼前。",
                "exit_hook": f"如果主角继续顺着{title}往下追，下一轮危险会更近。",
                "beat_type": ["opening_pressure", "relationship_probe", "reverse_hook"][min(index - 1, 2)],
                "active_role": "主角" if index != 2 else "监察员",
                "visible_action": f"围绕{title}做出第一时间反应。",
                "relationship_shift": "双方都意识到对方没有把底牌放出来。",
                "information_drop": f"{title}暴露出新的异常落点。",
                "emotion_curve": {"peak": "压力上拱", "end": "危险更近"},
                "micro_hook": f"{title}只是更大异常的前奏。",
                "exit_state": "主角被迫继续往前。",
                "writer_view": {"world_pressure_hint": f"{title}让世界规则开始贴脸收费。"},
                "pov": "char_protagonist",
                "reveal_limit": 1,
            }
        )
    resolved_active_cast_focus = active_cast_focus or ["char_protagonist", "char_observer"]
    return {
        "discussion_summary": discussion_summary,
        "beat_count_target": len(beat_candidates),
        "beat_strategy": beat_strategy,
        "beat_candidates": beat_candidates,
        "reveal_budget": {
            "max_reveal_level": 1,
            "forbidden_reveals": ["不要提前揭示异常来源。"],
        },
        "permission_intent": {
            "thread_permissions": [
                {
                    "thread_id": thread_id,
                    "can_write": [discussion_summary],
                    "can_hint": [beat_titles[-1]],
                    "cannot_reveal": ["真正追索者身份。"],
                }
            ],
            "character_knowledge_limits": [
                {
                    "character": "主角",
                    "knows": [beat_titles[0]],
                    "cannot_know": ["完整幕后链条。"],
                }
            ],
            "forbidden_topics": ["幕后解释"],
        },
        "query_focus": {
            "character_ids": query_character_ids or ["char_protagonist", "char_observer"],
            "thread_ids": query_thread_ids or [thread_id],
            "keyword_queries": keyword_queries,
        },
        "active_cast_focus": resolved_active_cast_focus,
        "thread_focus": [thread_id],
        "world_focus": keyword_queries[:2],
        "rhythm_constraints": [
            "每拍都要有现场动作，不允许只有说明。",
            "最后一拍必须把下一轮压力顶到读者面前。",
        ],
        "forbidden_reveals": ["不要提前揭示异常来源。"],
        "writer_pressure_notes": [discussion_summary],
        "revision_notes": [],
        "source_discussion_ref": discussion_ref,
        "user_confirmed_constraints": [beat_strategy],
    }


def _canonical_query_shape(payload: dict[str, Any]) -> bool:
    return (
        isinstance(payload.get("character_ids"), list)
        and isinstance(payload.get("thread_ids"), list)
        and isinstance(payload.get("keyword_queries"), list)
        and "character_invocations" not in payload
        and "world_invocations" not in payload
        and "hook_references" not in payload
    )


def _canonical_permission_shape(payload: dict[str, Any]) -> bool:
    return (
        isinstance(payload.get("thread_permissions"), list)
        and isinstance(payload.get("character_knowledge_limits"), list)
        and isinstance(payload.get("forbidden_topics"), list)
        and isinstance(payload.get("max_reveal_level"), int)
        and "character_invocations" not in payload
        and "world_invocations" not in payload
    )


def _looks_like_fixed_outline(outline: list[dict[str, Any]]) -> bool:
    fixed_titles = ["压力落地", "异常坐实", "关系试压", "追更钩死"]
    fixed_turns = [
        "第一轮异动贴着动作落下来。",
        "异常会主动响应逼近的危险。",
        "一句压低的话把问题直接挑到眼前。",
        "更高一层的痕迹直接压到行动路径上。",
    ]
    if len(outline) != 4:
        return False
    return all(
        item.get("title") == fixed_titles[index] and item.get("turn") == fixed_turns[index]
        for index, item in enumerate(outline)
    )


def _runtime_fact_conflict_probe() -> dict[str, Any]:
    project_id = prepare_regression_project_id("v200_runtime_conflict_probe")
    try:
        bootstrap_project(
            project_id=project_id,
            title="Runtime conflict probe",
            genre="都市异常冒险",
            platform_target="番茄男频",
            one_line_hook="冲突探针。",
        )
        project_root = get_project_root(project_id)
        delta_root = project_root / "runtime_facts/chapter_deltas"
        write_json(
            delta_root / "ch001.json",
            {
                "schema_version": "2.0.0",
                "chapter_id": "ch001",
                "facts": [
                    {
                        "fact_id": "ch001:hook-added:001",
                        "fact_type": "hook_added",
                        "visibility": "public",
                        "merge_policy": "reject_on_conflict",
                        "payload": {"id": "hook_conflict", "content": "第一版钩子。"},
                    },
                    {
                        "fact_id": "ch001:relationship:001",
                        "fact_type": "relationship_change",
                        "visibility": "public",
                        "merge_policy": "replace",
                        "payload": {
                            "source_id": "char_a",
                            "target_id": "char_b",
                            "after": "互相试探",
                        },
                    },
                ],
                "summary_for_next_chapter": "第一章结束。",
                "status": "ready",
            },
        )
        write_json(
            delta_root / "ch002.json",
            {
                "schema_version": "2.0.0",
                "chapter_id": "ch002",
                "facts": [
                    {
                        "fact_id": "ch002:hook-added:001",
                        "fact_type": "hook_added",
                        "visibility": "public",
                        "merge_policy": "reject_on_conflict",
                        "payload": {"id": "hook_conflict", "content": "第二版冲突钩子。"},
                    },
                    {
                        "fact_id": "ch002:relationship:001",
                        "fact_type": "relationship_change",
                        "visibility": "public",
                        "merge_policy": "replace",
                        "payload": {
                            "source_id": "char_a",
                            "target_id": "char_b",
                            "after": "短暂并肩",
                        },
                    },
                ],
                "summary_for_next_chapter": "第二章结束。",
                "status": "ready",
            },
        )
        write_json(
            delta_root / "ch003.json",
            {
                "schema_version": "2.0.0",
                "chapter_id": "ch003",
                "facts": [
                    {
                        "fact_id": "ch003:hook-added:001",
                        "fact_type": "hook_added",
                        "visibility": "public",
                        "merge_policy": "supersede",
                        "supersedes": ["ch001:hook-added:001"],
                        "payload": {"id": "hook_conflict", "content": "第三版明确替换钩子。"},
                    },
                ],
                "summary_for_next_chapter": "第三章结束。",
                "status": "ready",
            },
        )
        analysis = analyze_runtime_fact_conflicts(project_root)
        hard_conflicts = analysis.get("hard_conflicts", [])
        rejected_fact_ids = analysis.get("rejected_fact_ids", [])
        applied_fact_ids = analysis.get("applied_fact_ids", [])
        relationship_applied = "ch002:relationship:001" in applied_fact_ids
        supersede_applied = "ch003:hook-added:001" in applied_fact_ids
        return {
            "passed": (
                len(hard_conflicts) == 1
                and "ch002:hook-added:001" in rejected_fact_ids
                and relationship_applied
                and supersede_applied
            ),
            "hard_conflict_count": len(hard_conflicts),
            "rejected_fact_ids": rejected_fact_ids,
            "applied_fact_ids": applied_fact_ids,
            "conflicts": hard_conflicts,
        }
    finally:
        _remove_project_if_exists(project_id, strict=False)


def _story_setup_proposal_probe() -> dict[str, Any]:
    project_id = prepare_regression_project_id("v200_story_setup_proposal_probe")
    try:
        project_root = _prepare_story_setup_probe_project(project_id)
        proposal_payload = read_json(project_root / "workflow/pending_confirmations/story_setup.json")
        proposed_paths = [str(item.get("path", "")) for item in proposal_payload.get("proposed_files", [])]
        target_paths = proposal_payload.get("target_paths", [])
        proposal_only = bool(proposed_paths) and all(path.startswith("source_assets/story_setup/") for path in proposed_paths)
        metadata_ready = bool(
            proposal_payload.get("proposal_id")
            and proposal_payload.get("proposal_scope") == "bundle"
            and proposal_payload.get("asset_type") == "story_setup"
            and isinstance(proposal_payload.get("asset_ids"), list)
            and isinstance(target_paths, list)
            and sorted(target_paths) == sorted(proposed_paths)
            and proposal_payload.get("requires_thread_resynthesis") is True
            and proposal_payload.get("requires_view_rebuild") is True
            and proposal_payload.get("requires_schema_validation") is True
            and proposal_payload.get("requires_workflow_update") is True
        )

        confirm_story_room(project_id, scope="bundle")
        readiness = read_json_if_exists(project_root / "workflow/view_readiness_report.json", {})
        current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
        story_view = read_json_if_exists(project_root / "published/effective_views/story_view.json", {})
        progression_view = read_json_if_exists(project_root / "published/effective_views/progression_view.json", {})
        readiness_status = readiness.get("overall_status", "missing")
        workflow_stage = current_stage.get("stage_id", "")
        confirmation_context = current_stage.get("confirmation_context", {})
        consumers_ready = (
            story_view.get("consumer_ready") is True
            and progression_view.get("consumer_ready") is True
            and readiness.get("effective_views", {}).get("story_view", {}).get("status") == "ready"
            and readiness.get("effective_views", {}).get("progression_view", {}).get("status") == "ready"
        )
        passed = (
            proposal_only
            and metadata_ready
            and readiness_status == "ready"
            and workflow_stage == "chapter_planning"
            and consumers_ready
            and confirmation_context.get("proposal_scope") == "bundle"
        )
        return {
            "passed": passed,
            "proposed_paths": proposed_paths,
            "proposal_id": proposal_payload.get("proposal_id", ""),
            "proposal_scope": proposal_payload.get("proposal_scope", "missing"),
            "asset_ids": proposal_payload.get("asset_ids", []),
            "readiness_status": readiness_status,
            "workflow_stage_after_confirm": workflow_stage,
            "consumers_ready": consumers_ready,
        }
    finally:
        _remove_project_if_exists(project_id, strict=False)


def _story_setup_confirm_failure_probe() -> dict[str, Any]:
    project_id = prepare_regression_project_id("v200_story_setup_confirm_fail_probe")
    try:
        project_root = _prepare_story_setup_probe_project(project_id)
        proposal_path = project_root / "workflow/pending_confirmations/story_setup.json"
        tracked_paths = [
            project_root / "source_assets/story_setup/story_core_asset.json",
            project_root / "source_assets/story_setup/story_thread_pack.json",
            project_root / "source_assets/story_setup/story_setup_manifest.json",
            project_root / "published/effective_views/story_view.json",
            project_root / "workflow/current_stage.json",
            project_root / "workflow/progress.json",
        ]
        before_hashes = {
            str(path.relative_to(project_root)): file_sha256(path)
            for path in tracked_paths
            if path.exists()
        }
        proposal_payload = read_json(proposal_path)
        for item in proposal_payload.get("proposed_files", []):
            if item.get("path") == "source_assets/story_setup/story_core_asset.json":
                item["content"] = {
                    "schema_version": item.get("content", {}).get("schema_version", "v2.0.0"),
                    "title_working": "损坏的故事立项资产",
                }
                break
        write_json(proposal_path, proposal_payload)

        error_message = ""
        failed = False
        try:
            confirm_story_room(project_id)
        except Exception as exc:
            failed = True
            error_message = str(exc)

        current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
        progress = read_json_if_exists(project_root / "workflow/progress.json", {})
        workflow_stage = canonical_stage_id(str(current_stage.get("stage_id", "")))
        progress_stage = canonical_stage_id(str(progress.get("current_stage_id", "")))
        blocked = workflow_stage != "chapter_planning" and progress_stage != "chapter_planning"
        after_hashes = {
            str(path.relative_to(project_root)): file_sha256(path)
            for path in tracked_paths
            if path.exists()
        }
        rolled_back = before_hashes == after_hashes
        pending_restored = proposal_path.exists()
        return {
            "passed": failed and blocked and rolled_back and pending_restored,
            "error": error_message,
            "workflow_stage_after_failure": workflow_stage,
            "progress_stage_after_failure": progress_stage,
            "rolled_back": rolled_back,
            "pending_restored": pending_restored,
        }
    finally:
        _remove_project_if_exists(project_id, strict=False)


def _story_setup_consumer_probe(chain_payload: dict[str, Any]) -> dict[str, Any]:
    project_root = Path(chain_payload.get("project_root", ""))
    execution_steps = {item.get("step"): item for item in chain_payload.get("step_results", [])}
    consumer_steps = {
        step: execution_steps.get(step, {}).get("status") == "passed"
        for step in [
            "story_room",
            "confirm_story_setup",
            "chapter_room",
            "confirm_chapter_planning",
            "scene_room",
            "confirm_scene_planning",
            "retrieve_assets",
            "compile_context",
        ]
    }
    retrieval_bundle = read_json_if_exists(project_root / "published/compiled/chapters/ch001/retrieval_bundle.json", {})
    context_pack = read_json_if_exists(project_root / "published/compiled/chapters/ch001/context_pack.json", {})
    story_view = read_json_if_exists(project_root / "published/effective_views/story_view.json", {})
    progression_view = read_json_if_exists(project_root / "published/effective_views/progression_view.json", {})
    chapter_room_consumer_source = _consumer_source(read_text(ENGINE_ROOT / "scripts/chapter_room.py"))
    scene_room_consumer_source = _consumer_source(read_text(ENGINE_ROOT / "scripts/scene_room.py"))
    story_view_contract_complete = _story_view_contract_complete(story_view)
    progression_view_contract_complete = _progression_view_contract_complete(progression_view)
    passed = (
        all(consumer_steps.values())
        and retrieval_bundle.get("status") == "ready"
        and context_pack.get("status") == "ready"
        and story_view.get("consumer_ready") is True
        and progression_view.get("consumer_ready") is True
        and chapter_room_consumer_source == "published_views"
        and scene_room_consumer_source == "published_views"
        and story_view_contract_complete
        and progression_view_contract_complete
    )
    return {
        "passed": passed,
        "consumer_steps": consumer_steps,
        "chapter_room_consumer_source": chapter_room_consumer_source,
        "scene_room_consumer_source": scene_room_consumer_source,
        "story_view_contract_complete": story_view_contract_complete,
        "progression_view_contract_complete": progression_view_contract_complete,
        "retrieval_status": retrieval_bundle.get("status", "missing"),
        "context_status": context_pack.get("status", "missing"),
    }


def _story_setup_scoped_publish_probe() -> dict[str, Any]:
    project_id = prepare_regression_project_id("v200_story_setup_scoped_publish_probe")
    try:
        project_root = _prepare_story_setup_probe_project(project_id)
        confirm_story_room(project_id, scope="bundle")
        setup_root = project_root / "source_assets/story_setup"

        character_manifest = read_json(setup_root / "character_cards/manifest.json")
        protagonist_card = read_json(setup_root / "character_cards/char_protagonist.json")
        protagonist_card["public_profile"] = {
            **protagonist_card.get("public_profile", {}),
            "state": "主动试探",
        }
        write_pending_confirmation(
            project_root,
            stage_id="story_setup",
            summary="角色卡增量提案：更新主角状态。",
            proposed_files=[
                {"path": "source_assets/story_setup/character_cards/manifest.json", "kind": "json", "content": character_manifest},
                {"path": "source_assets/story_setup/character_cards/char_protagonist.json", "kind": "json", "content": protagonist_card},
            ],
            proposal_id="story_setup:character-card:char_protagonist",
            proposal_scope="character-card",
            asset_type="character-card",
            asset_ids=["char_protagonist"],
            target_paths=[
                "source_assets/story_setup/character_cards/manifest.json",
                "source_assets/story_setup/character_cards/char_protagonist.json",
            ],
            lifecycle_transitions=[{"asset_id": "char_protagonist", "from": "active", "to": "active"}],
            requires_thread_resynthesis=True,
            requires_view_rebuild=True,
            requires_schema_validation=True,
            requires_workflow_update=True,
        )
        confirm_story_room(project_id, scope="character-card", asset_ids=["char_protagonist"])
        character_view = read_json_if_exists(project_root / "published/effective_views/character_view.json", {})
        protagonist_state = next(
            (
                item.get("public_profile", {}).get("state", "")
                for item in character_view.get("characters", [])
                if item.get("character_id") == "char_protagonist"
            ),
            "",
        )
        current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
        character_scope_passed = (
            protagonist_state == "主动试探"
            and current_stage.get("stage_id") == "chapter_planning"
            and current_stage.get("confirmation_context", {}).get("proposal_scope") == "character-card"
        )

        world_manifest = read_json(setup_root / "worldbook_entries/manifest.json")
        world_entry = read_json(setup_root / "worldbook_entries/world_public_city_order.json")
        world_entry["enabled"] = False
        write_pending_confirmation(
            project_root,
            stage_id="story_setup",
            summary="世界条目增量提案：停用城市表面秩序条目。",
            proposed_files=[
                {"path": "source_assets/story_setup/worldbook_entries/manifest.json", "kind": "json", "content": world_manifest},
                {"path": "source_assets/story_setup/worldbook_entries/world_public_city_order.json", "kind": "json", "content": world_entry},
            ],
            proposal_id="story_setup:worldbook-entry:world_public_city_order",
            proposal_scope="worldbook-entry",
            asset_type="worldbook-entry",
            asset_ids=["world_public_city_order"],
            target_paths=[
                "source_assets/story_setup/worldbook_entries/manifest.json",
                "source_assets/story_setup/worldbook_entries/world_public_city_order.json",
            ],
            lifecycle_transitions=[{"asset_id": "world_public_city_order", "from": "active", "to": "active"}],
            requires_thread_resynthesis=True,
            requires_view_rebuild=True,
            requires_schema_validation=True,
            requires_workflow_update=True,
        )
        confirm_story_room(project_id, scope="worldbook-entry", asset_ids=["world_public_city_order"])
        world_view = read_json_if_exists(project_root / "published/effective_views/world_view.json", {})
        entry_enabled = next(
            (
                item.get("enabled")
                for item in world_view.get("entries", [])
                if item.get("entry_id") == "world_public_city_order"
            ),
            None,
        )
        current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
        world_scope_passed = (
            entry_enabled is False
            and current_stage.get("stage_id") == "chapter_planning"
            and current_stage.get("confirmation_context", {}).get("proposal_scope") == "worldbook-entry"
        )
        return {
            "passed": character_scope_passed and world_scope_passed,
            "character_scope": "passed" if character_scope_passed else "failed",
            "world_scope": "passed" if world_scope_passed else "failed",
            "workflow_stage": current_stage.get("stage_id", "missing"),
        }
    finally:
        _remove_project_if_exists(project_id, strict=False)


def _story_setup_lifecycle_probe() -> dict[str, Any]:
    project_id = prepare_regression_project_id("v200_story_setup_lifecycle_probe")
    try:
        project_root = _prepare_story_setup_probe_project(project_id)
        confirm_story_room(project_id, scope="bundle")
        setup_root = project_root / "source_assets/story_setup"

        protagonist_card = read_json(setup_root / "character_cards/char_protagonist.json")
        protagonist_card["lifecycle_status"] = "inactive"
        write_pending_confirmation(
            project_root,
            stage_id="story_setup",
            summary="角色生命周期变更：主角转 inactive。",
            proposed_files=[
                {"path": "source_assets/story_setup/character_cards/char_protagonist.json", "kind": "json", "content": protagonist_card},
            ],
            proposal_id="story_setup:character-card:char_protagonist:lifecycle",
            proposal_scope="character-card",
            asset_type="character-card",
            asset_ids=["char_protagonist"],
            target_paths=["source_assets/story_setup/character_cards/char_protagonist.json"],
            lifecycle_transitions=[{"asset_id": "char_protagonist", "from": "active", "to": "inactive"}],
            requires_thread_resynthesis=True,
            requires_view_rebuild=True,
            requires_schema_validation=True,
            requires_workflow_update=True,
        )
        confirm_story_room(project_id, scope="character-card", asset_ids=["char_protagonist"])

        hidden_protagonist_link = read_json(setup_root / "worldbook_entries/world_hidden_protagonist_link.json")
        hidden_pursuit_rule = read_json(setup_root / "worldbook_entries/world_hidden_pursuit_rule.json")
        hidden_protagonist_link["lifecycle_status"] = "inactive"
        hidden_pursuit_rule["lifecycle_status"] = "inactive"
        write_pending_confirmation(
            project_root,
            stage_id="story_setup",
            summary="世界条目生命周期变更：两条 hidden entry 转 inactive。",
            proposed_files=[
                {"path": "source_assets/story_setup/worldbook_entries/world_hidden_protagonist_link.json", "kind": "json", "content": hidden_protagonist_link},
                {"path": "source_assets/story_setup/worldbook_entries/world_hidden_pursuit_rule.json", "kind": "json", "content": hidden_pursuit_rule},
            ],
            proposal_id="story_setup:worldbook-entry:hidden:lifecycle",
            proposal_scope="worldbook-entry",
            asset_type="worldbook-entry",
            asset_ids=["world_hidden_protagonist_link", "world_hidden_pursuit_rule"],
            target_paths=[
                "source_assets/story_setup/worldbook_entries/world_hidden_protagonist_link.json",
                "source_assets/story_setup/worldbook_entries/world_hidden_pursuit_rule.json",
            ],
            lifecycle_transitions=[
                {"asset_id": "world_hidden_protagonist_link", "from": "active", "to": "inactive"},
                {"asset_id": "world_hidden_pursuit_rule", "from": "active", "to": "inactive"},
            ],
            requires_thread_resynthesis=True,
            requires_view_rebuild=True,
            requires_schema_validation=True,
            requires_workflow_update=True,
        )
        confirm_story_room(
            project_id,
            scope="worldbook-entry",
            asset_ids=["world_hidden_protagonist_link", "world_hidden_pursuit_rule"],
        )

        character_manifest = read_json(setup_root / "character_cards/manifest.json")
        world_manifest = read_json(setup_root / "worldbook_entries/manifest.json")
        character_view = read_json_if_exists(project_root / "published/effective_views/character_view.json", {})
        world_view = read_json_if_exists(project_root / "published/effective_views/world_view.json", {})
        thread_pack = read_json(setup_root / "story_thread_pack.json")

        character_manifest_passed = (
            "char_protagonist" not in character_manifest.get("active_character_ids", [])
            and "char_protagonist" in character_manifest.get("inactive_character_ids", [])
        )
        world_manifest_passed = (
            "world_hidden_protagonist_link" not in world_manifest.get("active_entry_ids", [])
            and "world_hidden_pursuit_rule" not in world_manifest.get("active_entry_ids", [])
            and "world_hidden_protagonist_link" in world_manifest.get("inactive_entry_ids", [])
            and "world_hidden_pursuit_rule" in world_manifest.get("inactive_entry_ids", [])
        )
        character_view_passed = "char_protagonist" not in [
            item.get("character_id") for item in character_view.get("characters", [])
        ]
        world_view_passed = not any(
            item.get("entry_id") in {"world_hidden_protagonist_link", "world_hidden_pursuit_rule"}
            for item in world_view.get("entries", [])
        )
        thread_pack_passed = len(thread_pack.get("open_hooks", [])) == 2 and len(thread_pack.get("foreshadows", [])) == 0

        return {
            "passed": all([
                character_manifest_passed,
                world_manifest_passed,
                character_view_passed,
                world_view_passed,
                thread_pack_passed,
            ]),
            "character_manifest": {
                "active": character_manifest.get("active_character_ids", []),
                "inactive": character_manifest.get("inactive_character_ids", []),
            },
            "world_manifest": {
                "active": world_manifest.get("active_entry_ids", []),
                "inactive": world_manifest.get("inactive_entry_ids", []),
            },
            "published_character_ids": [item.get("character_id") for item in character_view.get("characters", [])],
            "published_world_entry_ids": [item.get("entry_id") for item in world_view.get("entries", [])],
            "hook_count": len(thread_pack.get("open_hooks", [])),
            "foreshadow_count": len(thread_pack.get("foreshadows", [])),
        }
    finally:
        _remove_project_if_exists(project_id, strict=False)


def _schema_drift_probe(chain_payload: dict[str, Any]) -> dict[str, Any]:
    project_root = Path(chain_payload.get("project_root", ""))
    project_id = project_root.name
    chapter_id = "ch099"
    chapter_dir = project_root / "chapters" / chapter_id
    chapter_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        chapter_dir / "context_query.json",
        {
            "chapter_id": chapter_id,
            "thread_ids": ["thread_core_mystery"],
            "character_invocations": [{"character_id": "char_protagonist"}],
            "world_invocations": [{"entry_id": "world_public_city_order"}],
            "hook_references": [{"hook_id": "hook_001"}],
        },
    )
    retrieve_assets(project_id, chapter_id)
    retrieval_bundle = read_json_if_exists(project_root / f"published/compiled/chapters/{chapter_id}/retrieval_bundle.json", {})
    retrieval_health = retrieval_bundle.get("retrieval_health", {})
    return {
        "passed": retrieval_bundle.get("status") == "schema_drift" and retrieval_health.get("status") == "schema_drift",
        "retrieval_status": retrieval_bundle.get("status", "missing"),
        "retrieval_health_status": retrieval_health.get("status", "missing"),
    }


def _v2_only_skill_probe(claude_audit: dict[str, Any]) -> dict[str, Any]:
    check_map = {item.get("id"): item.get("passed") for item in claude_audit.get("checks", [])}
    required_checks = [
        "skill.story-room.single_definition",
        "skill.story-room.v2_only",
        "skill.character-room.single_definition",
        "skill.character-room.v2_only",
        "skill.worldbook-room.single_definition",
        "skill.worldbook-room.v2_only",
        "skill.chapter-room.single_definition",
        "skill.chapter-room.v2_only",
        "skill.scene-room.single_definition",
        "skill.scene-room.v2_only",
        "skill.plan-revise.single_definition",
        "skill.plan-revise.v2_only",
    ]
    failing_checks = [check_id for check_id in required_checks if not check_map.get(check_id)]
    return {
        "passed": not failing_checks,
        "required_checks": required_checks,
        "failing_checks": failing_checks,
    }


def _discussion_contract_probe(claude_audit: dict[str, Any]) -> dict[str, Any]:
    check_map = {item.get("id"): item.get("passed") for item in claude_audit.get("checks", [])}
    required_checks = [
        "skills.required_set",
        "agents.required_set",
        "claude_md.v2_contract",
        "skill.story-room.routing",
        "skill.chapter-room.routing",
        "skill.scene-room.routing",
        "skill.plan-revise.routing",
        "skill.authoring-room.routing",
        "skill.booming.routing",
        "skill.same-goal-amplifier.routing",
        "skill.character-room.routing",
        "skill.worldbook-room.routing",
        "agent.orchestrator.routing",
        "agent.requirement-analyst.contract",
        "agent.story-architect.contract",
        "agent.character-designer.contract",
        "agent.worldbook-designer.contract",
        "agent.playbook-architect.contract",
        "agent.input-policy-designer.contract",
        "agent.output-contract-designer.contract",
        "agent.failure-mode-policy-designer.contract",
        "agent.branch-mode-designer.contract",
        "agent.asset-reviser.contract",
        "agent.chapter-requirement-analyst.contract",
        "agent.chapter-architect.contract",
        "agent.scene-architect.contract",
        "agent.beat-designer.contract",
        "agent.plan-reviser.contract",
    ]
    failing_checks = [check_id for check_id in required_checks if not check_map.get(check_id)]
    return {
        "passed": not failing_checks,
        "required_checks": required_checks,
        "failing_checks": failing_checks,
    }


def _authoring_prompt_trace_probe() -> dict[str, Any]:
    prompt_trace_text = read_text(ENGINE_ROOT / "scripts/prompt_trace.py")
    required = [
        'elif step_name == "authoring_room"',
        'elif step_name == "confirm_authoring_setup"',
        "authoring_view_contract_complete",
        "Authoring Contract",
        "Rewrite Not Rephrase",
        "authoring_contract",
    ]
    missing = [item for item in required if item not in prompt_trace_text]
    return {
        "passed": not missing,
        "required": required,
        "missing": missing,
    }


def _failure_mode_route_probe(chain_payload: dict[str, Any]) -> dict[str, Any]:
    project_root = Path(str(chain_payload.get("project_root", "")))
    review_report = read_json_if_exists(project_root / "chapters/ch001/review_report.json", {}) if project_root else {}
    finalize_report = read_json_if_exists(project_root / "chapters/ch001/finalize_report.json", {}) if project_root else {}
    context_pack = read_json_if_exists(project_root / "published/compiled/chapters/ch001/context_pack.json", {}) if project_root else {}
    prompt_pack = read_text(project_root / "published/compiled/chapters/ch001/prompt_pack_full.md") if project_root and (project_root / "published/compiled/chapters/ch001/prompt_pack_full.md").exists() else ""
    chapter_source = read_json_if_exists(project_root / "chapters/ch001/chapter_plan_source.json", {}) if project_root else {}
    scene_source = read_json_if_exists(project_root / "chapters/ch001/scene_plan_source.json", {}) if project_root else {}
    checks = {
        "context_authoring_contract": bool(context_pack.get("authoring_contract", {}).get("failure_mode_policy")),
        "prompt_authoring_contract": "Authoring Contract" in prompt_pack and "Rewrite Not Rephrase" in prompt_pack,
        "review_failure_mode": bool(
            review_report.get("reports", {}).get("failure_mode_review")
            or review_report.get("diagnostics", {}).get("failure_mode_review")
            or review_report.get("failure_mode_review")
        ),
        "finalize_failure_mode": bool(finalize_report.get("failure_mode_review")),
        "chapter_authoring_contract": bool(chapter_source.get("authoring_contract")),
        "scene_authoring_contract": bool(scene_source.get("authoring_contract")),
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
    }


def _branch_skill_contract_probe(
    claude_audit: dict[str, Any],
    skill_contract_regression: dict[str, Any],
) -> dict[str, Any]:
    check_map = {item.get("id"): item.get("passed") for item in claude_audit.get("checks", [])}
    regression_checks = {
        item.get("id"): item.get("passed")
        for item in read_json_if_exists(Path(skill_contract_regression.get("report_file", "")), {}).get("checks", [])
    }
    required_checks = [
        "skill.booming.contract",
        "skill.booming.routing",
        "skill.same-goal-amplifier.contract",
        "skill.same-goal-amplifier.routing",
        "agent.branch-mode-designer.contract",
        "v201.skill.branch",
        "v201.skill.same_goal_branch",
    ]
    failing_checks = [
        check_id
        for check_id in required_checks
        if not (check_map.get(check_id) or regression_checks.get(check_id))
    ]
    return {
        "passed": not failing_checks,
        "required_checks": required_checks,
        "failing_checks": failing_checks,
    }


def _consumer_source(file_text: str) -> str:
    if "story_setup_root(" in file_text or "source_assets/story_setup" in file_text:
        return "source_assets"
    if "published_effective_views_root(" in file_text:
        return "published_views"
    return "unknown"


def _story_view_contract_complete(story_view: dict[str, Any]) -> bool:
    story_core = story_view.get("story_core", {}) if isinstance(story_view.get("story_core"), dict) else {}
    required_keys = [
        "one_line_hook",
        "main_drive",
        "platform_promise",
        "reader_payoff_cycle",
        "long_arc_mystery",
        "power_growth_track",
        "relationship_mainline",
        "world_rule_pressure",
        "forbidden_drift",
        "reader_emotion_target",
        "consumer_routes",
    ]
    return all(key in story_core for key in required_keys)


def _progression_view_contract_complete(progression_view: dict[str, Any]) -> bool:
    progression = progression_view.get("progression", {}) if isinstance(progression_view.get("progression"), dict) else {}
    return all(
        key in progression for key in ["current_arc", "arc_goal", "progression_baseline"]
    ) and isinstance(progression_view.get("payoff_windows"), list)


def _prepare_story_setup_probe_project(project_id: str) -> Path:
    bootstrap_project(
        project_id=project_id,
        title="Story setup probe",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="异常戒指第一次在普通人的日常里发热。",
    )
    project_root = get_project_root(project_id)
    _seed_reference(project_root)
    analyze_reference(project_id)
    build_dna(project_id)
    story_room(
        project_id,
        title="灰境回声",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="一枚戒指让主角第一次听见异常世界在现实里开口。",
        main_drive="主角被迫踏入现境之外的危险秩序，在求生中逼近更大的灾厄真相。",
    )
    return project_root


def _render_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Novel Engine v2.0.0 Focused Regressions",
        "",
        f"- Overall: {'passed' if payload['passed'] else 'failed'}",
        f"- Project: {payload.get('project_id', '')}",
        f"- Project root: {payload.get('project_root', '')}",
        f"- Snapshot: {payload.get('snapshot_dir', '')}",
        f"- Rewrite recovery: {'yes' if payload.get('review_recovered_by_rewrite') else 'no'}",
        "",
        "## Checks",
    ]
    for item in payload.get("checks", []):
        lines.append(
            f"- [{'x' if item['passed'] else ' '}] {item['id']} {item['description']} | {item['evidence']}"
        )
    lines.extend(["", "## Runtime issues"])
    if payload.get("issues"):
        for item in payload["issues"]:
            lines.append(
                f"- [{item.get('severity', 'medium')}] {item.get('stage', 'unknown')}: {item.get('message', '')}"
            )
    else:
        lines.append("- No runtime issues.")
    lines.extend(["", "## Artifacts"])
    for item in payload.get("artifacts", []):
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)
