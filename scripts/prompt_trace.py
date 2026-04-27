from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.common import (
    ENGINE_ROOT,
    current_timestamp,
    ensure_directory,
    excerpt,
    read_json_if_exists,
    read_text,
    split_paragraphs,
    write_json,
    write_text,
)


class PromptTraceRecorder:
    def __init__(
        self,
        project_id: str,
        project_root: Path,
        test_root: Path,
        reference_file: Path,
        chapter_id: str = "ch001",
    ) -> None:
        self.project_id = project_id
        self.project_root = project_root
        self.test_root = test_root
        self.reference_file = reference_file
        self.chapter_id = chapter_id
        self.prompt_root = test_root / "prompt_trace"
        ensure_directory(self.prompt_root)
        self.records: list[dict[str, Any]] = []

    def record(
        self,
        step_name: str,
        runtime_inputs: dict[str, Any] | None = None,
        result: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = _build_step_prompt_payload(
            step_name=step_name,
            project_id=self.project_id,
            project_root=self.project_root,
            test_root=self.test_root,
            reference_file=self.reference_file,
            chapter_id=self.chapter_id,
            runtime_inputs=runtime_inputs or {},
            result=result or {},
        )
        index = len(self.records) + 1
        stem = f"{index:02d}_{step_name}"
        json_path = self.prompt_root / f"{stem}.json"
        markdown_path = self.prompt_root / f"{stem}.md"
        payload.update(
            {
                "index": index,
                "step_name": step_name,
                "generated_at": current_timestamp(),
            }
        )
        write_json(json_path, payload)
        write_text(markdown_path, _render_prompt_markdown(payload))

        record = {
            "index": index,
            "step_name": step_name,
            "title": payload["title"],
            "prompt_type": payload["prompt_type"],
            "markdown_file": str(markdown_path),
            "json_file": str(json_path),
            "execution_summary": payload.get("execution_summary", ""),
        }
        self.records.append(record)
        return record

    def finalize(self, required_steps: list[str]) -> dict[str, Any]:
        recorded_steps = [item["step_name"] for item in self.records]
        missing_steps = [step for step in required_steps if step not in recorded_steps]
        broken_files = [
            item["step_name"]
            for item in self.records
            if not Path(item["markdown_file"]).exists() or not Path(item["json_file"]).exists()
        ]
        manifest = {
            "project_id": self.project_id,
            "reference_file": str(self.reference_file),
            "prompt_root": str(self.prompt_root),
            "generated_at": current_timestamp(),
            "prompt_count": len(self.records),
            "required_step_count": len(required_steps),
            "missing_steps": missing_steps,
            "broken_files": broken_files,
            "complete": not missing_steps and not broken_files,
            "steps": self.records,
        }
        write_json(self.test_root / "prompt_trace_manifest.json", manifest)
        write_text(self.test_root / "prompt_trace_index.md", _render_prompt_index(manifest))
        write_text(self.test_root / "prompt_trace_all.md", _render_combined_prompt_trace(self.records))
        return manifest


def _build_step_prompt_payload(
    step_name: str,
    project_id: str,
    project_root: Path,
    test_root: Path,
    reference_file: Path,
    chapter_id: str,
    runtime_inputs: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, Any]:
    prompt_type = "generation_prompt"
    title = step_name
    goal = "记录本环节的执行提示词。"
    input_snapshot: dict[str, Any] = {}
    expected_outputs: list[str] = []
    constraints: list[str] = []
    prompt_text = f"请执行步骤 {step_name}。"

    if step_name == "bootstrap":
        title = "初始化项目"
        goal = "初始化新的测试项目骨架、workflow、source assets、published、runtime_facts 和 ch001 目录。"
        input_snapshot = runtime_inputs
        expected_outputs = [
            f"projects/{project_id}/source_assets/story_setup/story_core_asset.json",
            f"projects/{project_id}/workflow/current_stage.json",
            f"projects/{project_id}/chapters/{chapter_id}/chapter_goal.json",
        ]
        constraints = ["只创建骨架和初始文件", "不要在此阶段生成正文"]
        prompt_text = (
            f"你是 Novel Engine 初始化器。请在 `projects/{project_id}/` 下创建新的项目骨架。\n"
            f"输入参数：{json.dumps(runtime_inputs, ensure_ascii=False, indent=2)}\n"
            "要求：创建 references、source_assets、published、runtime_facts、assets、compiled、workflow、logs 和章节目录，"
            "并写入最小可执行的初始 JSON/Markdown 文件。"
        )
    elif step_name == "import_reference":
        title = "导入真实参考文本"
        goal = "把《天启预报》导入测试项目，并生成 reference_info。"
        input_snapshot = {
            "reference_file": str(reference_file),
            "target_path": f"projects/{project_id}/references/raw/{reference_file.name}",
        }
        expected_outputs = [
            f"projects/{project_id}/references/raw/{reference_file.name}",
            f"test/{Path(runtime_inputs.get('test_dir_name', '')).name}/reference_info.json" if runtime_inputs.get("test_dir_name") else "reference_info.json",
        ]
        constraints = ["保留原始参考文本", "补充来源和字符数信息"]
        prompt_text = (
            "请将真实参考文本复制到项目的 `references/raw/` 目录，"
            "并生成包含源文件名、文件大小、中文字符数和头部摘录的 `reference_info.json`。"
        )
    elif step_name.startswith("prereq_"):
        stage_id = runtime_inputs.get("stage_id") or step_name.replace("prereq_", "")
        prompt_type = "check_prompt"
        title = f"前置检查：{stage_id}"
        goal = "检查当前阶段的前置文件是否完整。"
        input_snapshot = {
            "stage_id": stage_id,
            "chapter_id": runtime_inputs.get("chapter_id", chapter_id),
        }
        expected_outputs = ["缺失项列表", "通过/不通过结论"]
        constraints = ["只做检查，不生成内容"]
        prompt_text = (
            f"请检查项目 `{project_id}` 在阶段 `{stage_id}` 的前置条件是否完整。\n"
            "输出要求：列出所有缺失文件或空文件，并返回通过/不通过结论；不要补写任何内容。"
        )
    elif step_name == "analyze_reference":
        title = "拆解参考书"
        goal = "对《天启预报》做结构化对标拆解，提炼可直接驱动生成的约束层。"
        input_snapshot = {
            "reference_segments": _reference_segments(reference_file),
            "raw_reference_path": f"projects/{project_id}/references/raw/{reference_file.name}",
        }
        expected_outputs = [
            f"projects/{project_id}/source_assets/reference_analysis/reports/{reference_file.stem}.json",
            f"projects/{project_id}/source_assets/reference_analysis/reference_summary.json",
            f"projects/{project_id}/source_assets/reference_analysis/reference_manifest.json",
        ]
        constraints = ["先清洗站点声明和上传前缀", "覆盖前段/中段/后段采样", "输出结构化约束与清洗说明", "输出说明统一中文"]
        prompt_text = (
            "你是参考拆解器。请基于导入的真实参考文本《天启预报》完成 benchmark 分析。\n"
            "要求：\n"
            "1. 先剔除站点声明、上传说明、版权前缀。\n"
            "2. 覆盖前段、中段、后段多个样本，不要只读开头。\n"
            "3. 提取开篇方式、冲突升压、信息释放节奏、对白密度、段尾钩子、叙述距离、解释占比、动作/心理比和禁用表达。\n"
            "4. 输出 cleaning_report，并沉淀 8 到 12 条可执行约束。\n"
            f"输入摘录：\n{_reference_segments(reference_file)}"
        )
    elif step_name == "build_dna":
        title = "编译创作 DNA"
        goal = "基于结构化参考拆解结果编译下游可直接消费的 DNA 约束。"
        input_snapshot = {
            "reference_summary": _safe_json(project_root / "source_assets/reference_analysis/reference_summary.json", {}),
        }
        expected_outputs = [
            f"projects/{project_id}/source_assets/dna/style_dna.json",
            f"projects/{project_id}/source_assets/dna/scene_formulas.json",
            f"projects/{project_id}/source_assets/dna/reader_hook_map.json",
            f"projects/{project_id}/source_assets/dna/banned_patterns.json",
            f"projects/{project_id}/source_assets/dna/prose_constraints.json",
        ]
        constraints = ["结论必须能约束后续写作", "把结构化分析字段映射为 prompt 可读约束", "避免宽泛评价"]
        prompt_text = (
            "请根据参考拆解结果编译创作 DNA。\n"
            "输出必须包含：style_dna、scene_formulas、reader_hook_map、banned_patterns、prose_constraints。\n"
            "其中 style_dna 必须提供 prompt_constraint_bundle，供 export_prompt_pack 直接消费。\n"
            f"输入摘要：\n{json.dumps(_safe_json(project_root / 'source_assets/reference_analysis/reference_summary.json', {}), ensure_ascii=False, indent=2)}"
        )
    elif step_name == "story_room":
        title = "故事立项"
        goal = "根据用户意图和可选 DNA 摘要生成 story setup proposal，并为 confirm-stage 准备目录化 source assets。"
        input_snapshot = {
            "runtime_inputs": runtime_inputs,
            "story_setup_brief": _safe_json(project_root / "source_assets/story_setup/story_setup_brief.json", {}),
            "style_dna": _safe_json(project_root / "source_assets/dna/style_dna.json", {}),
            "prose_constraints": _safe_json(project_root / "source_assets/dna/prose_constraints.json", {}),
        }
        expected_outputs = [
            f"projects/{project_id}/workflow/pending_confirmations/story_setup.json",
        ]
        constraints = ["只写 proposal，不直接落正式 source assets 或 effective views", "不得提前说破暗线", "proposal 内必须显式写出 chapter_room / scene_room / compile_context 的消费字段"]
        prompt_text = (
            "你是故事立项器。请根据用户意图、平台目标和可选 DNA 摘要，生成 story setup proposal。\n"
            "proposal 必须挂到 `workflow/pending_confirmations/story_setup.json`，其 proposed_files 指向目录化 story setup source assets。\n"
            "story_core_asset 必须包含 platform_promise、reader_payoff_cycle、long_arc_mystery、power_growth_track、relationship_mainline、world_rule_pressure，以及 chapter_room / scene_room / compile_context 的消费映射。\n"
            f"运行输入：{json.dumps(runtime_inputs, ensure_ascii=False, indent=2)}\n"
            f"DNA 摘要：\n{json.dumps(_safe_json(project_root / 'source_assets/dna/style_dna.json', {}), ensure_ascii=False, indent=2)}"
        )
    elif step_name == "confirm_story_setup":
        prompt_type = "confirm_prompt"
        title = "确认故事立项"
        goal = "读取 story setup proposal 并将其下沉为正式 source assets。"
        proposal = _safe_json(project_root / "workflow/pending_confirmations/story_setup.json", {})
        input_snapshot = {
            "proposal": proposal,
            "story_setup_publish_scope": proposal.get("proposal_scope", "bundle"),
            "story_setup_target_asset_ids": proposal.get("asset_ids", []),
        }
        expected_outputs = [
            f"projects/{project_id}/source_assets/story_setup/story_setup_brief.json",
            f"projects/{project_id}/source_assets/story_setup/story_core_asset.json",
            f"projects/{project_id}/source_assets/story_setup/character_cards/manifest.json",
            f"projects/{project_id}/source_assets/story_setup/worldbook_entries/manifest.json",
            f"projects/{project_id}/source_assets/story_setup/story_thread_pack.json",
            f"projects/{project_id}/source_assets/story_setup/story_setup_manifest.json",
        ]
        constraints = ["确认前只读取 proposal", "确认后才能落正式 source assets", "确认后 published views 必须进入可消费态", "story_setup proposal 必须显式带上 proposal_scope 和 asset_ids"]
        prompt_text = (
            "请读取 `workflow/pending_confirmations/story_setup.json` 并确认其内容。\n"
            "只有在确认 proposal 可作为正式故事立项结果后，才允许执行 confirm-stage，把 story setup 正式落盘并进入 bridge 消费态。"
        )
    elif step_name == "authoring_room":
        title = "Authoring Setup"
        goal = "生成 authoring_setup proposal，准备 scoped publish 到写作交互预设与工作流 contract。"
        authoring_view = _safe_json(project_root / "published/effective_views/authoring_view.json", {})
        input_snapshot = {
            "runtime_inputs": runtime_inputs,
            "story_setup_brief": _safe_json(project_root / "source_assets/story_setup/story_setup_brief.json", {}),
            "story_core_asset": _safe_json(project_root / "source_assets/story_setup/story_core_asset.json", {}),
            "authoring_view": authoring_view,
            "authoring_view_contract_complete": _authoring_view_contract_complete(authoring_view),
        }
        expected_outputs = [
            f"projects/{project_id}/workflow/pending_confirmations/authoring_setup.json",
        ]
        constraints = [
            "只写 authoring_setup proposal，不直接落正式 source assets",
            "scope 必须是 bundle|playbook|input-policy|output-policy|failure-mode-policy|branch-registry",
            "proposal 只允许影响 authoring contract，不得改正文、章纲、beats 或 final",
        ]
        prompt_text = (
            "请生成 authoring_setup proposal。\n"
            "输出必须挂到 `workflow/pending_confirmations/authoring_setup.json`，并显式写明 proposal_scope、target_paths、requires_view_rebuild 与 requires_schema_validation。\n"
            "proposal 内容覆盖 project_playbook、input_policy、output_policy、failure_mode_policy、planning_branch_modes 的目标 scope。\n"
            f"运行输入：{json.dumps(runtime_inputs, ensure_ascii=False, indent=2)}\n"
            f"当前 authoring_view：\n{json.dumps(authoring_view, ensure_ascii=False, indent=2)}"
        )
    elif step_name == "confirm_authoring_setup":
        prompt_type = "confirm_prompt"
        title = "确认 Authoring Setup"
        goal = "读取 authoring_setup proposal，将其下沉为正式 authoring source assets，并重建 authoring_view。"
        proposal = _safe_json(project_root / "workflow/pending_confirmations/authoring_setup.json", {})
        input_snapshot = {
            "proposal": proposal,
            "authoring_publish_scope": proposal.get("proposal_scope", "bundle"),
            "target_paths": proposal.get("target_paths", []),
        }
        expected_outputs = [
            f"projects/{project_id}/source_assets/authoring_setup/project_playbook_asset.json",
            f"projects/{project_id}/source_assets/authoring_setup/input_interpretation_policy.json",
            f"projects/{project_id}/source_assets/authoring_setup/output_sidecar_contract.json",
            f"projects/{project_id}/source_assets/authoring_setup/failure_mode_policy.json",
            f"projects/{project_id}/source_assets/authoring_setup/planning_branch_registry.json",
            f"projects/{project_id}/source_assets/authoring_setup/authoring_setup_manifest.json",
            f"projects/{project_id}/published/effective_views/authoring_view.json",
        ]
        constraints = [
            "确认前只读取 pending proposal",
            "确认后必须重建 published views 与 view readiness",
            "schema validation 失败时必须回滚，不得推进 workflow",
        ]
        prompt_text = (
            "请读取 `workflow/pending_confirmations/authoring_setup.json` 并确认其内容。\n"
            "只有在确认 proposal 可作为正式 authoring setup 后，才允许执行 confirm-stage，把 authoring source assets 正式落盘并重建 authoring_view。"
        )
    elif step_name == "story_setup_bridge_rebuild":
        prompt_type = "check_prompt"
        title = "故事立项 bridge 重建"
        goal = "确认 story setup source assets 已成功投影为 base/effective views，并生成 build report 与 freshness。"
        active_counts = _story_setup_active_counts(project_root)
        input_snapshot = {
            "story_setup_manifest": _safe_json(project_root / "source_assets/story_setup/story_setup_manifest.json", {}),
            "latest_view_build_report": _safe_json(project_root / "published/build_reports/latest_view_build_report.json", {}),
            "view_freshness": _safe_json(project_root / "published/view_freshness.json", {}),
            "story_setup_publish_scope": _safe_json(project_root / "workflow/current_stage.json", {}).get("confirmation_context", {}).get("proposal_scope", "bundle"),
            "story_setup_active_character_count": active_counts["active_character_count"],
            "story_setup_active_world_entry_count": active_counts["active_world_entry_count"],
            "runtime_inputs": runtime_inputs,
        }
        expected_outputs = [
            f"projects/{project_id}/published/base_views/story_view.json",
            f"projects/{project_id}/published/effective_views/story_view.json",
            f"projects/{project_id}/published/build_reports/latest_view_build_report.json",
            f"projects/{project_id}/published/view_freshness.json",
        ]
        constraints = ["只检查 bridge 重建结果", "build report 必须 ready", "base/effective views 必须进入 ready"]
        prompt_text = (
            "请在确认故事立项后检查 bridge 重建结果。\n"
            "重点：story_setup_manifest 是否已正式落盘，latest_view_build_report.status 是否为 ready，"
            "published/view_freshness.json 中 base_views 与 effective_views 是否均已 ready。"
        )
    elif step_name == "story_setup_readiness":
        prompt_type = "check_prompt"
        title = "故事立项 readiness 校验"
        goal = "确认 story setup 的 readiness、capability 与 schema validation 已到位，并可推进到章节规划。"
        active_counts = _story_setup_active_counts(project_root)
        input_snapshot = {
            "view_readiness_report": _safe_json(project_root / "workflow/view_readiness_report.json", {}),
            "capability_status": _safe_json(project_root / "workflow/capability_status.json", {}),
            "current_stage": _safe_json(project_root / "workflow/current_stage.json", {}),
            "schema_validation": _safe_json(project_root / f"logs/schema_validation_{chapter_id}.json", {}),
            "story_setup_publish_scope": _safe_json(project_root / "workflow/current_stage.json", {}).get("confirmation_context", {}).get("proposal_scope", "bundle"),
            "story_setup_active_character_count": active_counts["active_character_count"],
            "story_setup_active_world_entry_count": active_counts["active_world_entry_count"],
            "runtime_inputs": runtime_inputs,
        }
        expected_outputs = [
            f"projects/{project_id}/workflow/view_readiness_report.json",
            f"projects/{project_id}/workflow/capability_status.json",
            f"projects/{project_id}/workflow/current_stage.json",
            f"projects/{project_id}/logs/schema_validation_{chapter_id}.json",
        ]
        constraints = ["只读取控制平面与 schema 校验结果", "effective story/progression view 必须 consumer-ready", "workflow 必须推进到 chapter_planning"]
        prompt_text = (
            "请检查故事立项确认后的 readiness 状态。\n"
            "重点：workflow/view_readiness_report.json 是否 overall_status=ready，"
            "workflow/capability_status.json 中 story_setup 与 chapter_planning 是否 ready，"
            f"logs/schema_validation_{chapter_id}.json 是否通过，以及 workflow/current_stage.json 是否已推进到 chapter_planning。"
        )
    elif step_name == "chapter_room":
        title = "章节规划"
        goal = "先确认章节对齐卡，再生成 chapter_goal 和 chapter_outline。"
        story_view = _safe_json(project_root / "published/effective_views/story_view.json", {})
        progression_view = _safe_json(project_root / "published/effective_views/progression_view.json", {})
        authoring_view = _safe_json(project_root / "published/effective_views/authoring_view.json", {})
        chapter_plan_source = _safe_json(project_root / f"chapters/{chapter_id}/chapter_plan_source.json", {})
        input_snapshot = {
            "story_view": story_view,
            "progression_view": progression_view,
            "authoring_view": authoring_view,
            "authoring_view_contract_complete": _authoring_view_contract_complete(authoring_view),
            "recent_summary": _safe_text(project_root / "logs/recent_summary.md"),
            "chapter_plan_source": chapter_plan_source,
            "chapter_plan_source_ready": bool(chapter_plan_source),
            "chapter_projector_primary_source": _planning_primary_source(chapter_plan_source),
            "chapter_template_fallback_used": _planning_fallback_used(chapter_plan_source),
            "chapter_room_consumer_source": "published_views",
            "story_view_contract_complete": _story_view_contract_complete(story_view),
            "progression_view_contract_complete": _progression_view_contract_complete(progression_view),
            "runtime_inputs": runtime_inputs,
        }
        expected_outputs = [
            f"projects/{project_id}/chapters/{chapter_id}/planning_manifest.json",
            f"projects/{project_id}/chapters/{chapter_id}/chapter_plan_source.json",
            f"projects/{project_id}/chapters/{chapter_id}/chapter_goal.json",
            f"projects/{project_id}/chapters/{chapter_id}/chapter_alignment_card.json",
            f"projects/{project_id}/chapters/{chapter_id}/chapter_outline.json",
        ]
        constraints = ["只读取 published/effective_views/story_view.json、progression_view.json 与 authoring_view.json", "本章目标必须服务当前卷", "先确认对齐卡再落正式章纲", "保留段尾追更钩子", "遵守 authoring_view.failure_mode_policy.planning_blacklist"]
        prompt_text = (
            "请作为章节规划器，先输出 chapter_alignment_card.json，再基于确认结果生成 chapter_goal.json 和 chapter_outline.json。\n"
            f"运行输入：{json.dumps(runtime_inputs, ensure_ascii=False, indent=2)}\n"
            f"story_view：\n{json.dumps(story_view, ensure_ascii=False, indent=2)}\n"
            f"authoring_view：\n{json.dumps(authoring_view, ensure_ascii=False, indent=2)}\n"
            f"最近摘要：\n{_safe_text(project_root / 'logs/recent_summary.md')}"
        )
    elif step_name == "confirm_chapter_planning":
        prompt_type = "confirm_prompt"
        title = "确认章节规划"
        goal = "读取章节 proposal 并将章节合同正式落盘。"
        input_snapshot = {
            "proposal": _safe_json(project_root / f"workflow/pending_confirmations/chapter_planning_{chapter_id}.json", {}),
        }
        expected_outputs = [
            f"projects/{project_id}/chapters/{chapter_id}/chapter_alignment_card.json",
            f"projects/{project_id}/chapters/{chapter_id}/chapter_goal.json",
            f"projects/{project_id}/chapters/{chapter_id}/chapter_outline.json",
        ]
        constraints = ["先确认 alignment card，再落正式章纲", "确认后 chapter contract 才算正式态"]
        prompt_text = (
            f"请读取 `workflow/pending_confirmations/chapter_planning_{chapter_id}.json` 并确认本章规划。\n"
            "确认内容至少包括 chapter_alignment_card、chapter_goal 和 chapter_outline；确认后才允许执行 confirm-stage 正式落盘。"
        )
    elif step_name == "scene_room":
        title = "场景规划"
        goal = "把章纲压成 scene beats、权限边界和查询条件。"
        story_view = _safe_json(project_root / "published/effective_views/story_view.json", {})
        authoring_view = _safe_json(project_root / "published/effective_views/authoring_view.json", {})
        thread_view = _safe_json(project_root / "published/effective_views/thread_view.json", {})
        character_view = _safe_json(project_root / "published/effective_views/character_view.json", {})
        world_view = _safe_json(project_root / "published/effective_views/world_view.json", {})
        scene_plan_source = _safe_json(project_root / f"chapters/{chapter_id}/scene_plan_source.json", {})
        input_snapshot = {
            "chapter_goal": _safe_json(project_root / f"chapters/{chapter_id}/chapter_goal.json", {}),
            "chapter_outline": _safe_json(project_root / f"chapters/{chapter_id}/chapter_outline.json", {}),
            "story_view": story_view,
            "authoring_view": authoring_view,
            "authoring_view_contract_complete": _authoring_view_contract_complete(authoring_view),
            "thread_view": thread_view,
            "character_view": character_view,
            "world_view": world_view,
            "scene_plan_source": scene_plan_source,
            "scene_plan_source_ready": bool(scene_plan_source),
            "scene_projector_primary_source": _planning_primary_source(scene_plan_source),
            "scene_template_fallback_used": _planning_fallback_used(scene_plan_source),
            "scene_room_consumer_source": "published_views",
            "story_view_contract_complete": _story_view_contract_complete(story_view),
            "runtime_inputs": runtime_inputs,
        }
        expected_outputs = [
            f"projects/{project_id}/chapters/{chapter_id}/planning_manifest.json",
            f"projects/{project_id}/chapters/{chapter_id}/scene_plan_source.json",
            f"projects/{project_id}/chapters/{chapter_id}/scene_beats.json",
            f"projects/{project_id}/chapters/{chapter_id}/context_permission_source.json",
            f"projects/{project_id}/chapters/{chapter_id}/context_query.json",
        ]
        constraints = ["只读取 published/effective_views/story_view.json、authoring_view.json、thread_view.json、character_view.json、world_view.json", "每个 beat 明确放与藏", "每个 beat 升级为场景合同", "禁止把章纲 title 写成正文", "遵守 authoring_view.output_policy 与 failure_mode_policy"]
        prompt_text = (
            "请根据 chapter_goal 和 chapter_outline 生成 scene beats。\n"
            "要求：每个 beat 说明 beat_goal、beat_conflict、visible_action、relationship_shift、information_drop、emotion_curve、micro_hook、exit_state 和 reveal_limit；"
            "同时产出 context_permission_source.json 与 context_query.json。\n"
            f"authoring_view：\n{json.dumps(authoring_view, ensure_ascii=False, indent=2)}\n"
            f"章纲：\n{json.dumps(_safe_json(project_root / f'chapters/{chapter_id}/chapter_outline.json', {}), ensure_ascii=False, indent=2)}"
        )
    elif step_name == "confirm_scene_planning":
        prompt_type = "confirm_prompt"
        title = "确认场景规划"
        goal = "读取 scene proposal 并将 beats、权限边界和查询条件正式落盘。"
        input_snapshot = {
            "proposal": _safe_json(project_root / f"workflow/pending_confirmations/scene_planning_{chapter_id}.json", {}),
        }
        expected_outputs = [
            f"projects/{project_id}/chapters/{chapter_id}/scene_beats.json",
            f"projects/{project_id}/chapters/{chapter_id}/context_permission_source.json",
            f"projects/{project_id}/chapters/{chapter_id}/context_query.json",
        ]
        constraints = ["确认后才能进入 compiled pack 阶段", "beats 与权限边界必须一起确认"]
        prompt_text = (
            f"请读取 `workflow/pending_confirmations/scene_planning_{chapter_id}.json` 并确认场景规划。\n"
            "只有在 beats、权限边界和 context_query 一致可用时，才允许执行 confirm-stage 正式落盘。"
        )
    elif step_name == "build_permission_pack":
        title = "生成权限包"
        goal = "将章节权限源文件整理成 published compiled permission_pack.json。"
        input_snapshot = {
            "context_permission_source": _safe_json(project_root / f"chapters/{chapter_id}/context_permission_source.json", {}),
        }
        expected_outputs = [f"projects/{project_id}/published/compiled/chapters/{chapter_id}/permission_pack.json"]
        constraints = ["保持章节权限边界不变", "标记 stage_id/status/generated_at"]
        prompt_text = (
            "请根据本章 `context_permission_source.json` 生成 `published/compiled/chapters/<chapter_id>/permission_pack.json`。\n"
            "要求：原样保留线程权限、角色知情边界和 forbidden_topics，并补上 stage_id、stage_name、status、generated_at。"
        )
    elif step_name == "retrieve_assets":
        title = "召回相关资产"
        goal = "根据 context_query 召回本章相关角色、世界信息和开放钩子。"
        input_snapshot = {
            "context_query": _safe_json(project_root / f"chapters/{chapter_id}/context_query.json", {}),
            "story_view": _safe_json(project_root / "published/effective_views/story_view.json", {}),
        }
        expected_outputs = [f"projects/{project_id}/published/compiled/chapters/{chapter_id}/retrieval_bundle.json"]
        constraints = ["只召回当前章相关资产", "优先 thread_ids 和 character_ids"]
        prompt_text = (
            "请根据 `context_query.json` 从 effective views 和章节归档中召回当前章节最相关的内容。\n"
            f"查询条件：\n{json.dumps(_safe_json(project_root / f'chapters/{chapter_id}/context_query.json', {}), ensure_ascii=False, indent=2)}"
        )
    elif step_name == "compile_context":
        title = "编译上下文包"
        goal = "将有效故事视图、卷状态、召回结果、scene beats 和权限包压成章节 context_pack。"
        authoring_view = _safe_json(project_root / "published/effective_views/authoring_view.json", {})
        input_snapshot = {
            "story_view": _safe_json(project_root / "published/effective_views/story_view.json", {}),
            "progression_view": _safe_json(project_root / "published/effective_views/progression_view.json", {}),
            "authoring_view": authoring_view,
            "authoring_view_contract_complete": _authoring_view_contract_complete(authoring_view),
            "retrieval_bundle": _safe_json(project_root / f"published/compiled/chapters/{chapter_id}/retrieval_bundle.json", {}),
            "permission_pack": _safe_json(project_root / f"published/compiled/chapters/{chapter_id}/permission_pack.json", {}),
        }
        expected_outputs = [
            f"projects/{project_id}/published/compiled/chapters/{chapter_id}/context_pack.json",
            f"projects/{project_id}/published/compiled/chapters/{chapter_id}/context_pack.md",
        ]
        constraints = ["只保留当前章最小必要上下文", "标记来源优先级和来源说明", "禁止越权泄漏 hidden canon", "把 authoring contract 写入 context_pack 并列入 source_priority"]
        prompt_text = (
            "请编译当前章节上下文包。\n"
            "输出必须包含 story_core、arc_summary、recent_summary、relevant_characters、relevant_world_info、"
            "relevant_hooks、scene_beats、voice_constraints、banned_patterns、authoring_contract、permission_pack、context_source_priority、source_notes 和 retrieval_boundary。\n"
            f"authoring_view：\n{json.dumps(authoring_view, ensure_ascii=False, indent=2)}\n"
            f"检索结果：\n{json.dumps(_safe_json(project_root / f'published/compiled/chapters/{chapter_id}/retrieval_bundle.json', {}), ensure_ascii=False, indent=2)}"
        )
    elif step_name.startswith("export_prompt_pack_"):
        mode = "trial" if "trial" in step_name else "full"
        title = f"导出 {mode} prompt pack"
        goal = "为正文生成导出可直接执行的 prompt pack。"
        pack_path = project_root / f"published/compiled/chapters/{chapter_id}/prompt_pack_{mode}.md"
        context_pack = _safe_json(project_root / f"published/compiled/chapters/{chapter_id}/context_pack.json", {})
        input_snapshot = {
            "pack_path": str(pack_path),
            "pack_exists": pack_path.exists(),
            "authoring_contract": context_pack.get("authoring_contract", {}),
            "authoring_contract_ready": bool(context_pack.get("authoring_contract")),
        }
        expected_outputs = [
            f"projects/{project_id}/published/compiled/chapters/{chapter_id}/prompt_pack_{mode}.md",
            f"projects/{project_id}/published/compiled/chapters/{chapter_id}/prompt_pack.json",
        ]
        constraints = ["只允许使用上下文包和权限包", "写清模式验收和失败示例", "不得触碰 hidden canon", "输出必须显式带上 Authoring Contract 与 Rewrite Not Rephrase"]
        prompt_text = _safe_text(pack_path) or "当前步骤未生成 prompt pack 文件。"
    elif step_name.startswith("draft_"):
        mode = "trial" if "trial" in step_name else "full"
        title = f"生成 {mode} 正文"
        goal = "根据已导出的 prompt pack 生成试写或整章正文。"
        pack_path = project_root / f"published/compiled/chapters/{chapter_id}/prompt_pack_{mode}.md"
        input_snapshot = {
            "prompt_pack": str(pack_path),
            "draft_target": f"projects/{project_id}/chapters/{chapter_id}/{'trial.md' if mode == 'trial' else 'draft.md'}",
        }
        expected_outputs = [f"projects/{project_id}/chapters/{chapter_id}/{'trial.md' if mode == 'trial' else 'draft.md'}"]
        expected_outputs.append(
            f"projects/{project_id}/logs/draft_metrics_{chapter_id}_{mode}.json"
        )
        if mode == "trial":
            input_snapshot["trial_report_target"] = f"projects/{project_id}/chapters/{chapter_id}/trial_report.json"
            expected_outputs.append(f"projects/{project_id}/chapters/{chapter_id}/trial_report.json")
        else:
            expected_outputs.append(f"projects/{project_id}/logs/draft_metrics_{chapter_id}.json")
        constraints = ["只根据 prompt pack 写作", "按 beat_type 分发场景策略", "不得自行扩展未授权真相"]
        prompt_text = (
            f"请根据以下 prompt pack 生成 {mode} 正文：\n\n"
            f"{_safe_text(pack_path) or '未找到已导出的 prompt pack。'}"
        )
    elif step_name.startswith("review_"):
        title = "章节审阅"
        goal = "运行一致性、剧透和 AI 风格检查，并输出 chunk 标注。"
        input_snapshot = {
            "draft_excerpt": _draft_excerpt(project_root, chapter_id),
            "permission_pack": _safe_json(project_root / f"published/compiled/chapters/{chapter_id}/permission_pack.json", {}),
            "draft_metrics": _safe_json(project_root / f"logs/draft_metrics_{chapter_id}.json", {}),
        }
        expected_outputs = [
            f"projects/{project_id}/chapters/{chapter_id}/review_report.json",
            f"projects/{project_id}/chapters/{chapter_id}/review_annotations.json",
        ]
        constraints = ["阻塞问题来自一致性和剧透", "AI 风格问题作为非阻塞优化项"]
        prompt_text = (
            "请审阅当前章节正文。\n"
            "步骤：先检查一致性，再检查剧透越权，再检查 AI 风格风险，最后按 chunk 输出 review_annotations.json。\n"
            f"正文摘录：\n{_draft_excerpt(project_root, chapter_id)}"
        )
    elif step_name == "build_rewrite_plan":
        title = "生成重写计划"
        goal = "根据 review_annotations 自动生成 rewrite_plan。"
        input_snapshot = {
            "review_annotations": _annotation_sample(project_root, chapter_id),
        }
        expected_outputs = [f"projects/{project_id}/chapters/{chapter_id}/rewrite_plan.json"]
        constraints = ["优先修 AI 风格和 rewrite_risk", "保留 must_keep 关键词"]
        prompt_text = (
            "请根据 `review_annotations.json` 生成自动 rewrite plan。\n"
            "要求：对存在 ai_risk、rewrite_risk 或 optional_adjust 的 chunk 生成任务；"
            "每个任务包含 chunk_id、instruction、must_keep 和 neighbour_fix。\n"
            f"标注样本：\n{json.dumps(_annotation_sample(project_root, chapter_id), ensure_ascii=False, indent=2)}"
        )
    elif step_name == "rewrite_chunk":
        title = "执行局部重写"
        goal = "按照 rewrite_plan 定向改写 draft 中的目标 chunk，并修补邻接连续性。"
        input_snapshot = {
            "rewrite_plan": _safe_json(project_root / f"chapters/{chapter_id}/rewrite_plan.json", {}),
            "draft_excerpt": _draft_excerpt(project_root, chapter_id),
        }
        expected_outputs = [
            f"projects/{project_id}/chapters/{chapter_id}/draft.md",
            f"projects/{project_id}/logs/rewrite_{chapter_id}.json",
        ]
        constraints = ["只改计划中的 chunk", "不得整章推倒重写", "重写后修补邻接衔接"]
        prompt_text = (
            "请根据 `rewrite_plan.json` 局部改写正文。\n"
            "要求：只处理目标 chunk，保留 must_keep 内容，避免提前揭示暗线；"
            "改完后修补前后段衔接。\n"
            f"当前计划：\n{json.dumps(_safe_json(project_root / f'chapters/{chapter_id}/rewrite_plan.json', {}), ensure_ascii=False, indent=2)}"
        )
    elif step_name == "finalize_chapter":
        title = "章节定稿"
        goal = "在审阅通过后生成 final.md、runtime facts 和 view change evidence。"
        input_snapshot = {
            "review_report": _safe_json(project_root / f"chapters/{chapter_id}/review_report.json", {}),
            "draft_excerpt": _draft_excerpt(project_root, chapter_id),
        }
        expected_outputs = [
            f"projects/{project_id}/chapters/{chapter_id}/final.md",
            f"projects/{project_id}/runtime_facts/chapter_deltas/{chapter_id}.json",
            f"projects/{project_id}/runtime_facts/view_change_evidence/{chapter_id}.json",
            f"projects/{project_id}/chapters/{chapter_id}/finalize_report.json",
        ]
        constraints = ["阻塞问题未清零时禁止定稿", "runtime facts 只记录本章事实级变化", "evidence 必须来自正文锚点"]
        prompt_text = (
            "请将当前 draft 定稿为 final，并生成 runtime facts 与 view change evidence。\n"
            "要求：只有在 blocking_issue_count 为 0 时允许执行；"
            "runtime chapter_delta 需要包含 facts、field_changes、summary_for_next_chapter；evidence 需要包含可追溯正文锚点。"
        )
    elif step_name == "update_canon":
        title = "回写真相层"
        goal = "根据 final、runtime facts 和 evidence 刷新 effective views、workflow 和章节归档。"
        input_snapshot = {
            "chapter_delta": _safe_json(project_root / f"runtime_facts/chapter_deltas/{chapter_id}.json", {}),
            "view_change_evidence": _safe_json(project_root / f"runtime_facts/view_change_evidence/{chapter_id}.json", {}),
            "final_excerpt": _safe_text(project_root / f"chapters/{chapter_id}/final.md"),
        }
        expected_outputs = [
            f"projects/{project_id}/logs/recent_summary.md",
            f"projects/{project_id}/workflow/current_stage.json",
            f"projects/{project_id}/assets/chapter_archive/{chapter_id}.md",
            f"projects/{project_id}/runtime_facts/apply_reports/{chapter_id}.json",
        ]
        constraints = ["当前有效状态只通过 runtime facts 重建到 effective views", "章节正文归档到 assets/chapter_archive", "禁止无出处回写"]
        prompt_text = (
            "请根据 `final.md`、`runtime_facts/chapter_deltas/<chapter_id>.json` 和 `view_change_evidence` 回写真相层。\n"
            "更新项：effective views、apply report、recent_summary、workflow 状态和章节归档。"
        )
    elif step_name == "audit_claude_code_setup":
        prompt_type = "audit_prompt"
        title = "Claude Code 配置审计"
        goal = "检查默认 orchestrator、skills 和 agents frontmatter 是否完整。"
        input_snapshot = {
            "settings": _safe_json(ENGINE_ROOT / ".claude/settings.json", {}),
            "skill_dirs": _list_children(ENGINE_ROOT / ".claude/skills"),
            "agent_files": _list_children(ENGINE_ROOT / ".claude/agents"),
        }
        expected_outputs = ["claude_code_audit.json", "claude_code_audit.md"]
        constraints = ["name 必须与目录或文件名一致", "默认 agent 必须指向 orchestrator"]
        prompt_text = (
            "请审计当前仓库的 Claude Code 配置。\n"
            "检查项：`.claude/settings.json`、全部 skill frontmatter、全部 agent frontmatter、"
            "orchestrator 与 worker agents 的 wiring。"
        )
    elif step_name == "validate_stage_schemas":
        prompt_type = "schema_validation_prompt"
        title = "阶段 Schema 校验"
        goal = "对当前章节的 v2 目录契约做 schema 校验。"
        input_snapshot = {
            "chapter_id": chapter_id,
            "current_stage": _safe_json(project_root / "workflow/current_stage.json", {}),
        }
        expected_outputs = [
            f"projects/{project_id}/logs/schema_validation_{chapter_id}.json",
            f"projects/{project_id}/logs/schema_validation_{chapter_id}.md",
            f"projects/{project_id}/logs/stage_schema_contracts_{chapter_id}.md",
        ]
        constraints = ["只做契约校验，不补写业务内容", "source_assets/published/runtime_facts/workflow 必须一起校验"]
        prompt_text = (
            "请校验当前章节关键产物的 v2 schema 契约。\n"
            "检查范围：source_assets、published views、compiled packs、runtime_facts、results、workflow。"
        )
    elif step_name.startswith("validate_consistency"):
        prompt_type = "validation_prompt"
        title = "一致性校验"
        goal = "检查时间线、关系状态和占位词冲突。"
        target = _validation_target_text(step_name, project_root, chapter_id, test_root)
        input_snapshot = {"target_excerpt": target}
        expected_outputs = [f"projects/{project_id}/logs/validate_consistency_{chapter_id}.json"]
        constraints = ["多日期冲突必须报错", "关系为试探/敌意时不能出现完全信任"]
        prompt_text = (
            "请检查正文的一致性。\n"
            "重点：时间线、占位词、关系状态与正文表达是否冲突。\n"
            f"待检查文本摘录：\n{target}"
        )
    elif step_name.startswith("validate_spoiler"):
        prompt_type = "validation_prompt"
        title = "剧透权限校验"
        goal = "检查 forbidden_topics、cannot_reveal 和角色越权知情。"
        target = _validation_target_text(step_name, project_root, chapter_id, test_root)
        input_snapshot = {
            "target_excerpt": target,
            "permission_pack": _safe_json(project_root / f"published/compiled/chapters/{chapter_id}/permission_pack.json", {}),
        }
        expected_outputs = [f"projects/{project_id}/logs/validate_spoiler_{chapter_id}.json"]
        constraints = ["不能直接写 cannot_reveal", "不能让角色知道 cannot_know 内容"]
        prompt_text = (
            "请执行剧透权限检查。\n"
            "重点：cannot_reveal、forbidden_topics、foreshadow hidden_truth 和 character knowledge limit。\n"
            f"待检查文本摘录：\n{target}"
        )
    elif step_name.startswith("validate_ai_style"):
        prompt_type = "validation_prompt"
        title = "AI 风格校验"
        goal = "检查总结腔、解释腔和过长无对话段落。"
        target = _validation_target_text(step_name, project_root, chapter_id, test_root)
        input_snapshot = {"target_excerpt": target}
        expected_outputs = [f"projects/{project_id}/logs/validate_ai_style_{chapter_id}.json"]
        constraints = ["拦截风险短语", "拦截过长且缺少对话的说明段"]
        prompt_text = (
            "请执行 AI 风格检查。\n"
            "重点：总结腔短语、解释腔、长段无对话说明。\n"
            f"待检查文本摘录：\n{target}"
        )

    return {
        "project_id": project_id,
        "title": title,
        "prompt_type": prompt_type,
        "goal": goal,
        "input_snapshot": input_snapshot,
        "expected_outputs": expected_outputs,
        "constraints": constraints,
        "prompt_text": prompt_text,
        "execution_summary": result.get("summary", result.get("message", "")),
        "execution_status": result.get("status", "captured"),
    }


def _render_prompt_markdown(payload: dict[str, Any]) -> str:
    sections = [
        f"# {payload['title']} 提示词记录",
        "",
        f"- step_name: {payload['step_name']}",
        f"- prompt_type: {payload['prompt_type']}",
        f"- generated_at: {payload['generated_at']}",
        f"- execution_status: {payload.get('execution_status', 'captured')}",
    ]
    if payload.get("execution_summary"):
        sections.append(f"- execution_summary: {payload['execution_summary']}")
    sections.extend(
        [
            "",
            "## Goal",
            payload["goal"],
            "",
            "## Inputs Snapshot",
            json.dumps(payload.get("input_snapshot", {}), ensure_ascii=False, indent=2),
            "",
            "## Constraints",
        ]
    )
    if payload.get("constraints"):
        sections.extend([f"- {item}" for item in payload["constraints"]])
    else:
        sections.append("- 无额外约束。")
    sections.extend(["", "## Expected Outputs"])
    if payload.get("expected_outputs"):
        sections.extend([f"- {item}" for item in payload["expected_outputs"]])
    else:
        sections.append("- 无固定输出文件。")
    sections.extend(["", "## Prompt", payload["prompt_text"], ""])
    return "\n".join(sections)


def _render_prompt_index(manifest: dict[str, Any]) -> str:
    lines = [
        "# 提示词追踪索引",
        "",
        f"- 项目：{manifest['project_id']}",
        f"- 参考文本：{manifest['reference_file']}",
        f"- 提示词总数：{manifest['prompt_count']}",
        f"- 完整性：{'通过' if manifest['complete'] else '未通过'}",
        "",
        "## 步骤列表",
    ]
    for item in manifest["steps"]:
        lines.append(
            f"- {item['index']:02d}. {item['step_name']} -> {item['markdown_file']}"
        )
    if manifest.get("missing_steps"):
        lines.extend(["", "## 缺失步骤"])
        lines.extend([f"- {item}" for item in manifest["missing_steps"]])
    if manifest.get("broken_files"):
        lines.extend(["", "## 缺失文件"])
        lines.extend([f"- {item}" for item in manifest["broken_files"]])
    lines.append("")
    return "\n".join(lines)


def _render_combined_prompt_trace(records: list[dict[str, Any]]) -> str:
    sections = ["# 全链路提示词汇总", ""]
    for item in records:
        sections.append(f"## {item['index']:02d}. {item['title']}")
        sections.append("")
        sections.append(read_text(Path(item["markdown_file"])).strip())
        sections.append("")
    return "\n".join(sections)


def _reference_segments(reference_file: Path) -> dict[str, str]:
    if not reference_file.exists():
        return {"head": "", "middle": "", "tail": ""}
    text = read_text(reference_file)
    if not text:
        return {"head": "", "middle": "", "tail": ""}
    midpoint = len(text) // 2
    head = excerpt(text[:800], 180)
    middle = excerpt(text[max(0, midpoint - 400) : midpoint + 400], 180)
    tail = excerpt(text[-800:], 180)
    return {"head": head, "middle": middle, "tail": tail}


def _draft_excerpt(project_root: Path, chapter_id: str) -> str:
    draft_path = project_root / f"chapters/{chapter_id}/draft.md"
    return excerpt(_safe_text(draft_path), 260)


def _story_setup_active_counts(project_root: Path) -> dict[str, int]:
    character_manifest = _safe_json(project_root / "source_assets/story_setup/character_cards/manifest.json", {})
    worldbook_manifest = _safe_json(project_root / "source_assets/story_setup/worldbook_entries/manifest.json", {})
    return {
        "active_character_count": len(character_manifest.get("active_character_ids", [])),
        "active_world_entry_count": len(worldbook_manifest.get("active_entry_ids", [])),
    }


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


def _authoring_view_contract_complete(authoring_view: dict[str, Any]) -> bool:
    if not isinstance(authoring_view, dict):
        return False
    required_sections = [
        "project_playbook",
        "input_policy",
        "output_policy",
        "failure_mode_policy",
        "planning_branch_modes",
    ]
    return all(isinstance(authoring_view.get(section), (dict, list)) for section in required_sections)


def _planning_primary_source(plan_source: dict[str, Any]) -> str:
    if not isinstance(plan_source, dict):
        return "missing"
    trace = plan_source.get("planning_trace", {})
    if not isinstance(trace, dict):
        return "missing"
    return str(trace.get("primary_source") or "missing")


def _planning_fallback_used(plan_source: dict[str, Any]) -> bool:
    if not isinstance(plan_source, dict):
        return False
    trace = plan_source.get("planning_trace", {})
    if not isinstance(trace, dict):
        return False
    return bool(trace.get("fallback_used", False))


def _annotation_sample(project_root: Path, chapter_id: str) -> list[dict[str, Any]]:
    annotations = _safe_json(project_root / f"chapters/{chapter_id}/review_annotations.json", {}).get("chunks", [])
    return annotations[:2]


def _validation_target_text(step_name: str, project_root: Path, chapter_id: str, test_root: Path) -> str:
    if step_name.endswith("fail_case"):
        if "consistency" in step_name:
            return excerpt(_safe_text(test_root / "validator_failures" / "consistency_fail.md"), 240)
        if "spoiler" in step_name:
            return excerpt(_safe_text(test_root / "validator_failures" / "spoiler_fail.md"), 240)
        if "ai_style" in step_name:
            return excerpt(_safe_text(test_root / "validator_failures" / "ai_style_fail.md"), 240)
    return excerpt(_safe_text(project_root / f"chapters/{chapter_id}/draft.md"), 240)


def _safe_json(path: Path, default: Any) -> Any:
    return read_json_if_exists(path, default)


def _safe_text(path: Path) -> str:
    if not path.exists():
        return ""
    return read_text(path)


def _list_children(path: Path) -> list[str]:
    if not path.exists():
        return []
    return sorted(item.name for item in path.iterdir())
