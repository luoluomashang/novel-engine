from __future__ import annotations

import argparse

from scripts.common import allow_regression_content, canonical_stage_id
from scripts.analyze_reference import analyze_reference
from scripts.annotate_chunks import annotate_chunks
from scripts.audit_claude_code_setup import audit_claude_code_setup
from scripts.audit_v2_paths import audit_v2_paths
from scripts.authoring_room import authoring_room, confirm_authoring_setup
from scripts.build_permission_pack import build_permission_pack
from scripts.build_rewrite_plan import build_rewrite_plan
from scripts.build_dna import build_dna
from scripts.bootstrap_project import bootstrap_project
from scripts.chapter_room import chapter_room, confirm_chapter_room
from scripts.compile_context import compile_context
from scripts.draft_chapter import draft_chapter
from scripts.ensure_prereq import ensure_prerequisites
from scripts.export_prompt_pack import export_prompt_pack
from scripts.finalize_chapter import finalize_chapter
from scripts.fix_local_continuity import fix_local_continuity
from scripts.migrate_v2_layout import migrate_v2_layout
from scripts.planning_branch_merge import merge_planning_branch
from scripts.planning_branch_planner import create_booming, create_same_goal_amplifier
from scripts.production.run_v200_production_acceptance import run_v200_production_acceptance
from scripts.retrieve_assets import retrieve_assets
from scripts.regression.run_v200_acceptance_test import run_v200_acceptance_test
from scripts.regression.run_v200_focused_regressions import run_v200_focused_regressions
from scripts.regression.run_v201_skill_contract_regression import run_v201_skill_contract_regression
from scripts.run_acceptance import run_acceptance
from scripts.run_real_chain_test import run_real_chain_test
from scripts.run_v114_acceptance_test import run_v114_acceptance_test
from scripts.run_v114_focused_regressions import run_v114_focused_regressions
from scripts.run_v112_prompt_trace_test import run_v112_prompt_trace_test
from scripts.run_v115_focused_regressions import run_v115_focused_regressions
from scripts.run_v116_focused_regressions import run_v116_focused_regressions
from scripts.run_v115_prompt_trace_test import run_v115_prompt_trace_test
from scripts.review_chapter import review_chapter
from scripts.rewrite_chunk import rewrite_chunk
from scripts.scene_room import confirm_scene_room, scene_room
from scripts.story_room import confirm_story_room, story_room
from scripts.update_canon import update_canon
from scripts.validate_stage_schemas import validate_stage_schemas
from scripts.validate_ai_style import validate_ai_style
from scripts.validate_consistency import validate_consistency
from scripts.validate_spoiler import validate_spoiler


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Novel Engine v2.0.0 命令行入口（兼容 legacy 回归命令）"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    bootstrap_parser = subparsers.add_parser(
        "bootstrap", help="初始化一个新的小说项目"
    )
    bootstrap_parser.add_argument("project_id", help="项目目录名")
    bootstrap_parser.add_argument("--title", default="临时书名", help="书名")
    bootstrap_parser.add_argument(
        "--genre", default="未定类型", help="题材，例如 都市高武"
    )
    bootstrap_parser.add_argument(
        "--platform-target", default="未定平台", help="目标平台"
    )
    bootstrap_parser.add_argument("--hook", default="", help="一句话卖点")
    bootstrap_parser.set_defaults(handler=handle_bootstrap)

    prereq_parser = subparsers.add_parser(
        "ensure-prereq", help="检查指定阶段的前置条件"
    )
    prereq_parser.add_argument("project_id", help="项目目录名")
    prereq_parser.add_argument("stage_id", help="阶段 id")
    prereq_parser.add_argument(
        "--chapter-id", default="ch001", help="需要检查的章节 id"
    )
    prereq_parser.set_defaults(handler=handle_prereq)

    confirm_parser = subparsers.add_parser(
        "confirm-stage", help="确认待确认阶段并推进 workflow"
    )
    confirm_parser.add_argument("project_id", help="项目目录名")
    confirm_parser.add_argument("stage_id", help="待确认阶段 id")
    confirm_parser.add_argument(
        "--chapter-id", default="ch001", help="章节类阶段对应的章节 id"
    )
    confirm_parser.add_argument(
        "--scope",
        choices=[
            "bundle",
            "character-card",
            "worldbook-entry",
            "alignment",
            "outline-patch",
            "beat-patch",
            "playbook",
            "input-policy",
            "output-policy",
            "failure-mode-policy",
            "branch-registry",
        ],
        default="bundle",
        help="confirm-stage 的确认粒度；story_setup / chapter_planning / scene_planning 按各自支持的 scope 校验",
    )
    confirm_parser.add_argument(
        "--asset-id",
        action="append",
        default=[],
        help="story_setup asset-level publish 的目标 asset id，可重复传入",
    )
    confirm_parser.set_defaults(handler=handle_confirm_stage)

    analyze_parser = subparsers.add_parser(
        "analyze-reference", help="拆解参考作品"
    )
    analyze_parser.add_argument("project_id", help="项目目录名")
    analyze_parser.set_defaults(handler=handle_analyze_reference)

    dna_parser = subparsers.add_parser(
        "build-dna", help="根据参考拆解结果生成创作 DNA"
    )
    dna_parser.add_argument("project_id", help="项目目录名")
    dna_parser.set_defaults(handler=handle_build_dna)

    story_parser = subparsers.add_parser(
        "story-room", help="生成 story setup source assets 并准备 published views"
    )
    story_parser.add_argument("project_id", help="项目目录名")
    story_parser.add_argument("--title", default=None, help="覆盖书名")
    story_parser.add_argument("--genre", default=None, help="覆盖题材")
    story_parser.add_argument(
        "--platform-target", default=None, help="覆盖目标平台"
    )
    story_parser.add_argument("--hook", default=None, help="覆盖一句话卖点")
    story_parser.add_argument(
        "--main-drive", default=None, help="覆盖主线驱动"
    )
    story_parser.set_defaults(handler=handle_story_room)

    authoring_parser = subparsers.add_parser(
        "authoring-room", help="生成 authoring_setup source assets 提案"
    )
    authoring_parser.add_argument("project_id", help="项目目录名")
    authoring_parser.add_argument(
        "--scope",
        choices=["bundle", "playbook", "input-policy", "output-policy", "failure-mode-policy", "branch-registry"],
        default="bundle",
        help="authoring_setup proposal 范围",
    )
    authoring_parser.set_defaults(handler=handle_authoring_room)

    chapter_parser = subparsers.add_parser(
        "chapter-room", help="基于 effective progression 生成章节对齐卡、目标与章纲"
    )
    chapter_parser.add_argument("project_id", help="项目目录名")
    chapter_parser.add_argument(
        "--chapter-id", default="ch001", help="需要规划的章节 id"
    )
    chapter_parser.add_argument(
        "--brief", default="", help="本章额外要求或目标"
    )
    chapter_parser.add_argument(
        "--plan-source", default=None, help="可选，章节规划源 JSON 路径"
    )
    chapter_parser.add_argument(
        "--proposal-scope",
        choices=["alignment", "bundle", "outline-patch"],
        default="bundle",
        help="章节规划 proposal 范围，默认 bundle",
    )
    chapter_parser.add_argument(
        "--discussion-ref",
        default=None,
        help="可选，本轮讨论或 revision 的引用标识",
    )
    chapter_parser.set_defaults(handler=handle_chapter_room)

    booming_parser = subparsers.add_parser(
        "booming", help="生成高烈度改局 planning branch proposal"
    )
    booming_parser.add_argument("project_id", help="项目目录名")
    booming_parser.add_argument("--chapter-id", default="ch001", help="目标章节 id")
    booming_parser.add_argument("--brief", default="", help="分支强化要求")
    booming_parser.set_defaults(handler=handle_booming)

    amplifier_parser = subparsers.add_parser(
        "same-goal-amplifier", help="生成同终点加戏 planning branch proposal"
    )
    amplifier_parser.add_argument("project_id", help="项目目录名")
    amplifier_parser.add_argument("--chapter-id", default="ch001", help="目标章节 id")
    amplifier_parser.add_argument("--brief", default="", help="分支强化要求")
    amplifier_parser.set_defaults(handler=handle_same_goal_amplifier)

    branch_merge_parser = subparsers.add_parser(
        "merge-planning-branch", help="把 planning branch proposal 收束为 chapter_planning proposal"
    )
    branch_merge_parser.add_argument("project_id", help="项目目录名")
    branch_merge_parser.add_argument("--chapter-id", default="ch001", help="目标章节 id")
    branch_merge_parser.add_argument("--branch-file", required=True, help="branch proposal JSON 路径或文件名")
    branch_merge_parser.set_defaults(handler=handle_merge_planning_branch)

    scene_parser = subparsers.add_parser(
        "scene-room", help="基于 effective views 生成 scene beats、权限源文件与查询条件"
    )
    scene_parser.add_argument("project_id", help="项目目录名")
    scene_parser.add_argument(
        "--chapter-id", default="ch001", help="需要规划的章节 id"
    )
    scene_parser.add_argument(
        "--beat-count", type=int, default=5, help="目标 beats 数量"
    )
    scene_parser.add_argument(
        "--plan-source", default=None, help="可选，场景规划源 JSON 路径"
    )
    scene_parser.add_argument(
        "--proposal-scope",
        choices=["bundle", "beat-patch"],
        default=None,
        help="场景规划 proposal 范围；与 --revision-mode 二选一或保持一致",
    )
    scene_parser.add_argument(
        "--revision-mode",
        choices=["bundle", "beat-patch"],
        default=None,
        help="场景规划 revision 模式；语义上等价于 proposal scope",
    )
    scene_parser.add_argument(
        "--discussion-ref",
        default=None,
        help="可选，本轮讨论或 revision 的引用标识",
    )
    scene_parser.set_defaults(handler=handle_scene_room)

    retrieve_parser = subparsers.add_parser(
        "retrieve-assets", help="从 effective views 与章节归档构建 retrieval bundle"
    )
    retrieve_parser.add_argument("project_id", help="项目目录名")
    retrieve_parser.add_argument(
        "--chapter-id", default="ch001", help="需要检索的章节 id"
    )
    retrieve_parser.set_defaults(handler=handle_retrieve_assets)

    permission_parser = subparsers.add_parser(
        "build-permission-pack", help="从 context_permission_source 生成章节 permission pack"
    )
    permission_parser.add_argument("project_id", help="项目目录名")
    permission_parser.add_argument(
        "--chapter-id", default="ch001", help="需要生成的章节 id"
    )
    permission_parser.set_defaults(handler=handle_build_permission_pack)

    compile_parser = subparsers.add_parser(
        "compile-context", help="编译章节 context pack 并写入 published compiled packs"
    )
    compile_parser.add_argument("project_id", help="项目目录名")
    compile_parser.add_argument(
        "--chapter-id", default="ch001", help="需要编译的章节 id"
    )
    compile_parser.set_defaults(handler=handle_compile_context)

    draft_parser = subparsers.add_parser(
        "draft-chapter", help="按模式生成试写或整章正文"
    )
    draft_parser.add_argument("project_id", help="项目目录名")
    draft_parser.add_argument(
        "--chapter-id", default="ch001", help="需要生成的章节 id"
    )
    draft_parser.add_argument(
        "--mode",
        choices=["trial", "full"],
        default="trial",
        help="trial 生成试写，full 生成整章",
    )
    draft_parser.add_argument(
        "--allow-regression-content",
        action="store_true",
        help="仅在回归/验收场景下使用，允许执行模板化正文脚本",
    )
    draft_parser.set_defaults(handler=handle_draft_chapter)

    consistency_parser = subparsers.add_parser(
        "validate-consistency", help="检查时间线、关系和设定冲突"
    )
    consistency_parser.add_argument("project_id", help="项目目录名")
    consistency_parser.add_argument(
        "--chapter-id", default="ch001", help="需要检查的章节 id"
    )
    consistency_parser.add_argument(
        "--text-file", default=None, help="可选，自定义待检查文本路径"
    )
    consistency_parser.set_defaults(handler=handle_validate_consistency)

    spoiler_parser = subparsers.add_parser(
        "validate-spoiler", help="检查越权揭示与剧透风险"
    )
    spoiler_parser.add_argument("project_id", help="项目目录名")
    spoiler_parser.add_argument(
        "--chapter-id", default="ch001", help="需要检查的章节 id"
    )
    spoiler_parser.add_argument(
        "--text-file", default=None, help="可选，自定义待检查文本路径"
    )
    spoiler_parser.set_defaults(handler=handle_validate_spoiler)

    ai_style_parser = subparsers.add_parser(
        "validate-ai-style", help="检查总结腔、解释腔和模板化表达"
    )
    ai_style_parser.add_argument("project_id", help="项目目录名")
    ai_style_parser.add_argument(
        "--chapter-id", default="ch001", help="需要检查的章节 id"
    )
    ai_style_parser.add_argument(
        "--text-file", default=None, help="可选，自定义待检查文本路径"
    )
    ai_style_parser.set_defaults(handler=handle_validate_ai_style)

    annotate_parser = subparsers.add_parser(
        "annotate-chunks", help="将正文切成 chunk 并生成标注"
    )
    annotate_parser.add_argument("project_id", help="项目目录名")
    annotate_parser.add_argument(
        "--chapter-id", default="ch001", help="需要标注的章节 id"
    )
    annotate_parser.set_defaults(handler=handle_annotate_chunks)

    review_parser = subparsers.add_parser(
        "review-chapter", help="执行 guard 审查并生成 canonical review_report 与 chunk 标注"
    )
    review_parser.add_argument("project_id", help="项目目录名")
    review_parser.add_argument(
        "--chapter-id", default="ch001", help="需要审阅的章节 id"
    )
    review_parser.add_argument(
        "--allow-regression-content",
        action="store_true",
        help="仅在回归/验收场景下使用，允许执行模板化正文脚本",
    )
    review_parser.set_defaults(handler=handle_review_chapter)

    rewrite_plan_parser = subparsers.add_parser(
        "build-rewrite-plan", help="根据标注生成定向重写计划"
    )
    rewrite_plan_parser.add_argument("project_id", help="项目目录名")
    rewrite_plan_parser.add_argument(
        "--chapter-id", default="ch001", help="目标章节 id"
    )
    rewrite_plan_parser.add_argument(
        "--mode", choices=["auto", "manual"], default="auto", help="auto 自动挑选问题 chunk，manual 只生成指定 chunk"
    )
    rewrite_plan_parser.add_argument(
        "--chunk-id", default=None, help="manual 模式下的目标 chunk id"
    )
    rewrite_plan_parser.add_argument(
        "--action", default="rewrite", help="manual 模式下的动作类型"
    )
    rewrite_plan_parser.add_argument(
        "--instruction", default=None, help="manual 模式下的重写指令"
    )
    rewrite_plan_parser.set_defaults(handler=handle_build_rewrite_plan)

    rewrite_parser = subparsers.add_parser(
        "rewrite-chunk", help="执行 rewrite plan 中的局部重写"
    )
    rewrite_parser.add_argument("project_id", help="项目目录名")
    rewrite_parser.add_argument(
        "--chapter-id", default="ch001", help="目标章节 id"
    )
    rewrite_parser.add_argument(
        "--allow-regression-content",
        action="store_true",
        help="仅在回归/验收场景下使用，允许执行模板化正文脚本",
    )
    rewrite_parser.set_defaults(handler=handle_rewrite_chunk)

    continuity_parser = subparsers.add_parser(
        "fix-local-continuity", help="修补局部重写后的前后衔接"
    )
    continuity_parser.add_argument("project_id", help="项目目录名")
    continuity_parser.add_argument(
        "--chapter-id", default="ch001", help="目标章节 id"
    )
    continuity_parser.set_defaults(handler=handle_fix_local_continuity)

    finalize_parser = subparsers.add_parser(
        "finalize-chapter", help="根据审阅结果输出 final.md、runtime facts 与 view change evidence"
    )
    finalize_parser.add_argument("project_id", help="项目目录名")
    finalize_parser.add_argument(
        "--chapter-id", default="ch001", help="目标章节 id"
    )
    finalize_parser.add_argument(
        "--allow-regression-content",
        action="store_true",
        help="仅在回归/验收场景下使用，允许执行模板化正文脚本",
    )
    finalize_parser.set_defaults(handler=handle_finalize_chapter)

    export_parser = subparsers.add_parser(
        "export-prompt-pack", help="导出当前章节的 prompt 包"
    )
    export_parser.add_argument("project_id", help="项目目录名")
    export_parser.add_argument(
        "--chapter-id", default="ch001", help="目标章节 id"
    )
    export_parser.add_argument(
        "--mode", choices=["trial", "full"], default="full", help="导出试写或整章模式 prompt"
    )
    export_parser.set_defaults(handler=handle_export_prompt_pack)

    v200_focused_parser = subparsers.add_parser(
        "run-v200-focused-regressions",
        help="运行当前 v2 主 focused regressions，重建 clean fixture 并把结果输出到 test/v2.0.0-test/",
    )
    v200_focused_parser.set_defaults(handler=handle_run_v200_focused_regressions)

    v200_acceptance_parser = subparsers.add_parser(
        "run-v200-acceptance-test",
        help="运行当前 v2 主 acceptance，输出 clean fixture、focused regression 和 legacy 归档报告到 test/v2.0.0-test/",
    )
    v200_acceptance_parser.set_defaults(handler=handle_run_v200_acceptance_test)

    v201_skill_contract_parser = subparsers.add_parser(
        "run-v201-skill-contract-regression",
        help="运行 v2.0.1 skill / agent / docs contract 回归",
    )
    v201_skill_contract_parser.set_defaults(handler=handle_run_v201_skill_contract_regression)

    production_acceptance_parser = subparsers.add_parser(
        "run-v200-production-acceptance",
        help="在 projects/<project_id>/ 下执行三章生产验收，并把提示词与问题记录写入项目 logs/production_acceptance/",
    )
    production_acceptance_parser.add_argument(
        "--project-id",
        default="v200_prod_first_acceptance",
        help="生产验收项目目录名",
    )
    production_acceptance_parser.add_argument(
        "--chapter-count",
        type=int,
        default=3,
        help="本轮验收要完成的章节数",
    )
    production_acceptance_parser.add_argument(
        "--keep-project",
        action="store_true",
        help="保留已有项目并从当前状态继续，不重建项目目录",
    )
    production_acceptance_parser.set_defaults(handler=handle_run_v200_production_acceptance)

    acceptance_parser = subparsers.add_parser(
        "run-acceptance", help="运行 legacy 完整验收并把结果输出到工作区根目录的 test/"
    )
    acceptance_parser.set_defaults(handler=handle_run_acceptance)

    real_test_parser = subparsers.add_parser(
        "run-real-chain-test",
        help="运行 legacy v1.1.1 完整链路测试，并把结果输出到 test/v1.1.1-test/",
    )
    real_test_parser.set_defaults(handler=handle_run_real_chain_test)

    v112_test_parser = subparsers.add_parser(
        "run-v112-prompt-trace-test",
        help="运行 legacy v1.1.2 prompt trace 测试，并把结果输出到 test/v1.1.2-test/",
    )
    v112_test_parser.set_defaults(handler=handle_run_v112_prompt_trace_test)

    v115_test_parser = subparsers.add_parser(
        "run-v115-prompt-trace-test",
        help="运行 legacy v1.1.5 prompt trace 测试，并把结果输出到 test/v1.1.5-test/",
    )
    v115_test_parser.set_defaults(handler=handle_run_v115_prompt_trace_test)

    v115_focused_parser = subparsers.add_parser(
        "run-v115-focused-regressions",
        help="运行 legacy v1.1.5 的正文污染与骨架 focused regressions，并把结果输出到 test/v1.1.5-test/",
    )
    v115_focused_parser.set_defaults(handler=handle_run_v115_focused_regressions)

    v116_focused_parser = subparsers.add_parser(
        "run-v116-focused-regressions",
        help="运行 legacy v1.1.6 的 schema drift、workflow 与 confirmation focused regressions，并把结果输出到 test/v1.1.6-test/",
    )
    v116_focused_parser.set_defaults(handler=handle_run_v116_focused_regressions)

    v114_focused_parser = subparsers.add_parser(
        "run-v114-focused-regressions",
        help="运行 legacy v1.1.4 的脏输入回归与功能级 focused regressions，并把结果输出到 test/v1.1.4-test/",
    )
    v114_focused_parser.set_defaults(handler=handle_run_v114_focused_regressions)

    v114_acceptance_parser = subparsers.add_parser(
        "run-v114-acceptance-test",
        help="运行 legacy v1.1.4 真实链路验收，输出 15 项主线映射、最小实施单元统计和新增产物清单到 test/v1.1.4-test/",
    )
    v114_acceptance_parser.set_defaults(handler=handle_run_v114_acceptance_test)

    audit_parser = subparsers.add_parser(
        "audit-claude-code-setup",
        help="检查 .claude/skills、.claude/agents 与默认 orchestrator 配置是否合规",
    )
    audit_parser.add_argument(
        "--output-file",
        default=None,
        help="可选，把审计结果写入指定 JSON 文件",
    )
    audit_parser.set_defaults(handler=handle_audit_claude_code_setup)

    audit_v2_parser = subparsers.add_parser(
        "audit-v2-paths",
        help="扫描项目内的旧版 analysis/canon、单文件角色卡/世界书与 legacy compiled mirror 残留",
    )
    audit_v2_parser.add_argument("project_id", help="项目目录名")
    audit_v2_parser.add_argument(
        "--output-file",
        default=None,
        help="可选，把 v2 路径审计结果写入指定 JSON 文件",
    )
    audit_v2_parser.set_defaults(handler=handle_audit_v2_paths)

    migrate_v2_parser = subparsers.add_parser(
        "migrate-v2-layout",
        help="把 legacy 单文件 story setup 产物迁移到 v2 目录化 contract；默认 dry-run",
    )
    migrate_v2_parser.add_argument("project_id", help="项目目录名")
    migrate_v2_parser.add_argument(
        "--apply",
        action="store_true",
        help="真正写入迁移结果；默认仅输出 dry-run 计划",
    )
    migrate_v2_parser.add_argument(
        "--output-file",
        default=None,
        help="可选，把迁移结果写入指定 JSON 文件",
    )
    migrate_v2_parser.set_defaults(handler=handle_migrate_v2_layout)

    schema_parser = subparsers.add_parser(
        "validate-stage-schemas",
        help="校验关键阶段产物的 schema 契约，并输出 schema 文档与报告",
    )
    schema_parser.add_argument("project_id", help="项目目录名")
    schema_parser.add_argument(
        "--chapter-id", default="ch001", help="需要校验的章节 id"
    )
    schema_parser.add_argument(
        "--output-file",
        default=None,
        help="可选，把 schema 校验结果写入指定 JSON 文件",
    )
    schema_parser.set_defaults(handler=handle_validate_stage_schemas)

    canon_parser = subparsers.add_parser(
        "update-canon", help="根据 runtime facts 与 evidence 刷新 effective views、workflow 与章节归档"
    )
    canon_parser.add_argument("project_id", help="项目目录名")
    canon_parser.add_argument(
        "--chapter-id", default="ch001", help="需要回写的章节 id"
    )
    canon_parser.set_defaults(handler=handle_update_canon)

    return parser


def handle_bootstrap(args: argparse.Namespace) -> int:
    result = bootstrap_project(
        project_id=args.project_id,
        title=args.title,
        genre=args.genre,
        platform_target=args.platform_target,
        one_line_hook=args.hook,
    )
    print(result["summary"])
    print(f"项目路径: {result['project_root']}")
    return 0


def handle_prereq(args: argparse.Namespace) -> int:
    result = ensure_prerequisites(
        project_id=args.project_id,
        stage_id=args.stage_id,
        chapter_id=args.chapter_id,
    )
    print(result["summary"])
    if result["missing_requirements"]:
        print("缺失项:")
        for item in result["missing_requirements"]:
            print(f"- {item}")
        return 1
    return 0


def handle_confirm_stage(args: argparse.Namespace) -> int:
    stage_id = canonical_stage_id(args.stage_id)
    if stage_id == "story_setup":
        if args.scope not in {"bundle", "character-card", "worldbook-entry"}:
            raise ValueError("story_setup 仅支持 --scope bundle|character-card|worldbook-entry。")
        result = confirm_story_room(
            args.project_id,
            scope=args.scope,
            asset_ids=args.asset_id,
        )
    elif stage_id == "authoring_setup":
        if args.scope not in {"bundle", "playbook", "input-policy", "output-policy", "failure-mode-policy", "branch-registry"}:
            raise ValueError("authoring_setup 仅支持 --scope bundle|playbook|input-policy|output-policy|failure-mode-policy|branch-registry。")
        if args.asset_id:
            raise ValueError("authoring_setup 不支持 --asset-id。")
        result = confirm_authoring_setup(args.project_id, scope=args.scope)
    elif stage_id == "chapter_planning":
        if args.scope not in {"alignment", "bundle", "outline-patch"}:
            raise ValueError("chapter_planning 仅支持 --scope alignment|bundle|outline-patch。")
        if args.asset_id:
            raise ValueError("chapter_planning 不支持 --asset-id。")
        result = confirm_chapter_room(args.project_id, args.chapter_id, scope=args.scope)
    elif stage_id == "scene_planning":
        if args.scope not in {"bundle", "beat-patch"}:
            raise ValueError("scene_planning 仅支持 --scope bundle|beat-patch。")
        if args.asset_id:
            raise ValueError("scene_planning 不支持 --asset-id。")
        result = confirm_scene_room(args.project_id, args.chapter_id, scope=args.scope)
    else:
        raise ValueError("confirm-stage 当前只支持 story_setup、authoring_setup、chapter_planning、scene_planning。")
    print(result["summary"])
    return 0


def handle_analyze_reference(args: argparse.Namespace) -> int:
    result = analyze_reference(project_id=args.project_id)
    print(result["summary"])
    return 0


def handle_build_dna(args: argparse.Namespace) -> int:
    result = build_dna(project_id=args.project_id)
    print(result["summary"])
    return 0


def handle_story_room(args: argparse.Namespace) -> int:
    result = story_room(
        project_id=args.project_id,
        title=args.title,
        genre=args.genre,
        platform_target=args.platform_target,
        one_line_hook=args.hook,
        main_drive=args.main_drive,
    )
    print(result["summary"])
    return 0


def handle_authoring_room(args: argparse.Namespace) -> int:
    result = authoring_room(
        project_id=args.project_id,
        scope=args.scope,
    )
    print(result["summary"])
    return 0


def handle_chapter_room(args: argparse.Namespace) -> int:
    result = chapter_room(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        brief=args.brief,
        plan_source=args.plan_source,
        proposal_scope=args.proposal_scope,
        discussion_ref=args.discussion_ref,
    )
    print(result["summary"])
    return 0


def handle_booming(args: argparse.Namespace) -> int:
    result = create_booming(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        brief=args.brief,
    )
    print(result["summary"])
    print(f"分支文件: {result['branch_file']}")
    return 0


def handle_same_goal_amplifier(args: argparse.Namespace) -> int:
    result = create_same_goal_amplifier(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        brief=args.brief,
    )
    print(result["summary"])
    print(f"分支文件: {result['branch_file']}")
    return 0


def handle_merge_planning_branch(args: argparse.Namespace) -> int:
    result = merge_planning_branch(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        branch_file=args.branch_file,
    )
    print(result["summary"])
    return 0


def handle_scene_room(args: argparse.Namespace) -> int:
    if args.proposal_scope and args.revision_mode and args.proposal_scope != args.revision_mode:
        raise ValueError("scene-room 的 --proposal-scope 与 --revision-mode 不能冲突。")
    proposal_scope = args.proposal_scope or args.revision_mode or "bundle"
    result = scene_room(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        beat_count=args.beat_count,
        plan_source=args.plan_source,
        proposal_scope=proposal_scope,
        discussion_ref=args.discussion_ref,
    )
    print(result["summary"])
    return 0


def handle_retrieve_assets(args: argparse.Namespace) -> int:
    result = retrieve_assets(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
    )
    print(result["summary"])
    return 0


def handle_build_permission_pack(args: argparse.Namespace) -> int:
    result = build_permission_pack(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
    )
    print(result["summary"])
    return 0


def handle_compile_context(args: argparse.Namespace) -> int:
    result = compile_context(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
    )
    print(result["summary"])
    return 0


def handle_draft_chapter(args: argparse.Namespace) -> int:
    if args.allow_regression_content:
        with allow_regression_content():
            result = draft_chapter(
                project_id=args.project_id,
                chapter_id=args.chapter_id,
                mode=args.mode,
            )
    else:
        result = draft_chapter(
            project_id=args.project_id,
            chapter_id=args.chapter_id,
            mode=args.mode,
        )
    print(result["summary"])
    return 0


def handle_validate_consistency(args: argparse.Namespace) -> int:
    result = validate_consistency(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        text_file=args.text_file,
    )
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_validate_spoiler(args: argparse.Namespace) -> int:
    result = validate_spoiler(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        text_file=args.text_file,
    )
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_validate_ai_style(args: argparse.Namespace) -> int:
    result = validate_ai_style(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        text_file=args.text_file,
    )
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_annotate_chunks(args: argparse.Namespace) -> int:
    result = annotate_chunks(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
    )
    print(result["summary"])
    return 0


def handle_review_chapter(args: argparse.Namespace) -> int:
    if args.allow_regression_content:
        with allow_regression_content():
            result = review_chapter(
                project_id=args.project_id,
                chapter_id=args.chapter_id,
            )
    else:
        result = review_chapter(
            project_id=args.project_id,
            chapter_id=args.chapter_id,
        )
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_build_rewrite_plan(args: argparse.Namespace) -> int:
    result = build_rewrite_plan(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        mode=args.mode,
        chunk_id=args.chunk_id,
        action=args.action,
        instruction=args.instruction,
    )
    print(result["summary"])
    return 0


def handle_rewrite_chunk(args: argparse.Namespace) -> int:
    if args.allow_regression_content:
        with allow_regression_content():
            result = rewrite_chunk(
                project_id=args.project_id,
                chapter_id=args.chapter_id,
            )
    else:
        result = rewrite_chunk(
            project_id=args.project_id,
            chapter_id=args.chapter_id,
        )
    print(result["summary"])
    return 0


def handle_fix_local_continuity(args: argparse.Namespace) -> int:
    result = fix_local_continuity(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
    )
    print(result["summary"])
    return 0


def handle_finalize_chapter(args: argparse.Namespace) -> int:
    if args.allow_regression_content:
        with allow_regression_content():
            result = finalize_chapter(
                project_id=args.project_id,
                chapter_id=args.chapter_id,
            )
    else:
        result = finalize_chapter(
            project_id=args.project_id,
            chapter_id=args.chapter_id,
        )
    print(result["summary"])
    return 0


def handle_export_prompt_pack(args: argparse.Namespace) -> int:
    result = export_prompt_pack(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        mode=args.mode,
    )
    print(result["summary"])
    return 0


def handle_run_acceptance(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_acceptance()
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_run_real_chain_test(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_real_chain_test()
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_run_v200_focused_regressions(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v200_focused_regressions()
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_run_v200_acceptance_test(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v200_acceptance_test()
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_run_v201_skill_contract_regression(_: argparse.Namespace) -> int:
    result = run_v201_skill_contract_regression()
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_run_v200_production_acceptance(args: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v200_production_acceptance(
            project_id=args.project_id,
            chapter_count=args.chapter_count,
            reset_project=not args.keep_project,
        )
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_run_v112_prompt_trace_test(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v112_prompt_trace_test()
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_run_v115_prompt_trace_test(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v115_prompt_trace_test()
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_run_v115_focused_regressions(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v115_focused_regressions()
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_run_v116_focused_regressions(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v116_focused_regressions()
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_run_v114_focused_regressions(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v114_focused_regressions()
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_run_v114_acceptance_test(_: argparse.Namespace) -> int:
    with allow_regression_content():
        result = run_v114_acceptance_test()
    print(result["summary"])
    return 0 if result["passed"] else 1


def handle_audit_claude_code_setup(args: argparse.Namespace) -> int:
    result = audit_claude_code_setup(args.output_file)
    print(result["summary"])
    if args.output_file:
        print(f"审计结果文件: {args.output_file}")
    return 0 if result["passed"] else 1


def handle_audit_v2_paths(args: argparse.Namespace) -> int:
    result = audit_v2_paths(
        project_id=args.project_id,
        output_file=args.output_file,
    )
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_migrate_v2_layout(args: argparse.Namespace) -> int:
    result = migrate_v2_layout(
        project_id=args.project_id,
        apply=args.apply,
        output_file=args.output_file,
    )
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    return 0 if result["passed"] else 1


def handle_validate_stage_schemas(args: argparse.Namespace) -> int:
    result = validate_stage_schemas(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
        output_file=args.output_file,
    )
    print(result["summary"])
    print(f"报告文件: {result['report_file']}")
    print(f"合同文档: {result['contract_doc']}")
    return 0 if result["passed"] else 1


def handle_update_canon(args: argparse.Namespace) -> int:
    result = update_canon(
        project_id=args.project_id,
        chapter_id=args.chapter_id,
    )
    print(result["summary"])
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
