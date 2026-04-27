# v2 Stage Schema Contracts

## source_assets
第一类 source assets 正式 contract。

- source_assets/reference_analysis/reference_manifest.json: schema_version, asset_bundle_id, generated_at, producer_stage, source_files, content_hashes, depends_on, status
- source_assets/reference_analysis/reference_summary.json: schema_version, reference_count, generated_at, references, structured_field_coverage, summary_zh
- source_assets/dna/dna_manifest.json: schema_version, asset_bundle_id, generated_at, producer_stage, source_files, content_hashes, depends_on, status
- source_assets/dna/style_dna.json: schema_version, generated_at, reference_count, style_tags, prompt_constraint_bundle, summary_zh
- source_assets/dna/scene_formulas.json: schema_version, formulae, summary_zh
- source_assets/dna/reader_hook_map.json: schema_version, hooks, summary_zh
- source_assets/dna/banned_patterns.json: schema_version, patterns, summary_zh
- source_assets/dna/prose_constraints.json: schema_version, sentence_style, dialogue_ratio_target, show_not_tell, summary_zh
- source_assets/story_setup/story_setup_brief.json: schema_version, project_id, title_candidates, genre, target_platform, core_hook, main_drive, target_reader_fantasy, must_have_elements, must_avoid_elements, tone_preferences, world_complexity_target, character_complexity_target, spoiler_boundaries, discussion_summary, user_confirmed_constraints
- source_assets/story_setup/story_core_asset.json: schema_version, title_working, genre, platform_target, one_line_hook, main_drive, platform_promise, reader_payoff_cycle, long_arc_mystery, power_growth_track, relationship_mainline, world_rule_pressure, forbidden_drift, reader_emotion_target, consumer_routes, compile_hints, source_notes
- source_assets/story_setup/character_cards/manifest.json: schema_version, asset_type, active_character_ids, inactive_character_ids, archived_character_ids, default_cast, updated_at
- source_assets/story_setup/character_cards/<character_id>.json: schema_version, character_id, lifecycle_status, name, role, public_profile, hidden_profile, personality_core, voice_profile, behavior_rules, motivation_stack, fear_trigger, desire_trigger, relationship_edges, dialogue_samples, knowledge_boundary, world_bindings, thread_bindings, spoiler_policy, projection_targets, source_discussion_ref
- source_assets/story_setup/worldbook_entries/manifest.json: schema_version, asset_type, active_entry_ids, inactive_entry_ids, archived_entry_ids, default_enabled_sets, updated_at
- source_assets/story_setup/worldbook_entries/<entry_id>.json: schema_version, entry_id, lifecycle_status, title, entry_type, visibility, content, keys, secondary_keys, binding_scope, binding_targets, insertion_phase, priority, enabled, activation_terms, related_characters, related_threads, reveal_policy, retrieval_weight, projection_targets, source_discussion_ref
- source_assets/story_setup/story_thread_pack.json: schema_version, threads, open_hooks, foreshadows, progression_baseline, payoff_windows, summary_zh
- source_assets/story_setup/story_setup_manifest.json: schema_version, asset_bundle_id, generated_at, producer_stage, source_files, content_hashes, depends_on, status, projection_targets, published_view_targets, consumer_contracts, compile_hints
- source_assets/authoring_setup/project_playbook_asset.json: schema_version, project_id, platform_target, target_reader_profile, genre_stack, core_payoff_loop, protagonist_bias_policy, pov_default, tone_baseline, dialogue_density_target, must_have, must_avoid, pruning_rules, branch_mode_preferences, spoiler_boundary, consumer_routes, source_discussion_ref
- source_assets/authoring_setup/input_interpretation_policy.json: schema_version, user_agency_mode, dialogue_integration_mode, action_attempt_translation, decision_boundary, auto_action_forbidden_types, implicit_expansion_rules, ooc_filter_rules, retry_when_ambiguous, projection_targets, source_discussion_ref
- source_assets/authoring_setup/output_sidecar_contract.json: schema_version, summary_policy, state_delta_policy, option_policy, display_block_policy, trigger_rules, meta_leak_forbidden, writer_visible_only_blocks, chapter_end_policy, projection_targets, source_discussion_ref
- source_assets/authoring_setup/failure_mode_policy.json: schema_version, planning_blacklist, draft_blacklist, final_review_blacklist, hard_banned_patterns, rewrite_not_rephrase_rules, allowlist_exceptions, stage_bindings, severity_levels, review_routes, source_discussion_ref
- source_assets/authoring_setup/planning_branch_registry.json: schema_version, modes, modes[].mode_id, modes[].mode_name, modes[].stage_scope, modes[].target_effect, modes[].can_change_end_goal, modes[].requires_user_confirm, modes[].forbidden_changes, modes[].output_contract, summary_zh
- source_assets/authoring_setup/authoring_setup_manifest.json: schema_version, asset_bundle_id, generated_at, producer_stage, source_files, content_hashes, projection_targets, consumer_contracts, compile_hints

## published_views
桥接层正式发布契约。

- published/published_view_registry.json: schema_version, generated_at, base_views, effective_views, compiled_packs
- published/view_freshness.json: schema_version, generated_at, base_views, effective_views, compiled_packs
- published/build_reports/latest_view_build_report.json: schema_version, build_id, generated_at, status, base_views, effective_views, compiled_packs, conflicts, errors
- published/base_views/base_view_manifest.json: schema_version, view_ids, source_asset_refs, schema_refs, generated_at, build_id
- published/effective_views/effective_view_manifest.json: schema_version, base_build_id, applied_fact_ids, conflict_count, generated_at, consumer_ready
- published/effective_views/story_view.json: schema_version, view_id, layer, build_id, generated_at, story_core.title_working, story_core.genre, story_core.platform_target, story_core.one_line_hook, story_core.main_drive, story_core.platform_promise, story_core.reader_payoff_cycle, story_core.long_arc_mystery, story_core.power_growth_track, story_core.relationship_mainline, story_core.world_rule_pressure, story_core.forbidden_drift, story_core.reader_emotion_target, story_core.consumer_routes
- published/effective_views/character_view.json: schema_version, view_id, layer, build_id, generated_at, characters, characters[].character_id, characters[].name, characters[].role, characters[].public_profile, characters[].hidden_profile, characters[].voice_profile, characters[].behavior_rules, characters[].relationship_edges, characters[].knowledge_boundary, characters[].world_bindings, characters[].thread_bindings
- published/effective_views/world_view.json: schema_version, view_id, layer, build_id, generated_at, entries, entries[].entry_id, entries[].title, entries[].entry_type, entries[].visibility, entries[].content, entries[].keys, entries[].binding_scope, entries[].binding_targets, entries[].related_characters, entries[].related_threads, entries[].reveal_policy, entries[].enabled
- published/effective_views/relationship_view.json: schema_version, view_id, layer, build_id, generated_at, relationships
- published/effective_views/thread_view.json: schema_version, view_id, layer, build_id, generated_at, threads, open_hooks, foreshadows, payoff_windows
- published/effective_views/progression_view.json: schema_version, view_id, layer, build_id, generated_at, progression.current_arc, progression.arc_goal, progression.progression_baseline, payoff_windows
- published/effective_views/authoring_view.json: schema_version, view_id, layer, build_id, generated_at, project_playbook, project_playbook.core_payoff_loop, project_playbook.must_have, project_playbook.must_avoid, input_policy, output_policy, failure_mode_policy, failure_mode_policy.planning_blacklist, failure_mode_policy.draft_blacklist, planning_branch_modes, planning_branch_modes[].mode_id, planning_branch_modes[].output_contract
- published/compiled/chapters/{chapter_id}/retrieval_bundle.json: schema_version, chapter_id, status
- published/compiled/chapters/{chapter_id}/permission_pack.json: schema_version, chapter_id, status
- published/compiled/chapters/{chapter_id}/context_pack.json: schema_version, chapter_id, status
- published/compiled/chapters/{chapter_id}/prompt_pack.json: schema_version, chapter_id, status
- published/compiled/chapters/{chapter_id}/compiled_pack_manifest.json: schema_version, chapter_id, dependencies, status, consumer_ready

## planning
章节与场景规划 contract。

- chapters/{chapter_id}/planning_manifest.json: schema_version, chapter_id, chapter_plan_source_id, scene_plan_source_id, latest_chapter_proposal_id, latest_scene_proposal_id, latest_confirmed_chapter_proposal_id, latest_confirmed_scene_proposal_id, status, updated_at
- chapters/{chapter_id}/chapter_plan_source.json: schema_version, plan_id, chapter_id, discussion_summary, user_intent_summary, chapter_role_options, must_hit_events, must_keep_constraints, relationship_focus.pair, information_release_budget.surface_truths, ending_hook_options, candidate_scene_axes, source_discussion_ref
- chapters/{chapter_id}/chapter_goal.json: chapter_id, chapter_role, chapter_function, plot_progress.chapter_task, plot_progress.arc_task, relationship_progress.pair, information_release.surface_truths, reader_hook_target.hook_type, ending_question, must_achieve, forbidden, target_reader_effect, summary
- chapters/{chapter_id}/chapter_outline.json: chapter_id, outline, outline[].scene_id, outline[].title, outline[].goal, outline[].conflict, outline[].turn, outline[].exit_hook, contract_validation.passed, summary
- chapters/{chapter_id}/scene_plan_source.json: schema_version, plan_id, chapter_id, discussion_summary, beat_count_target, beat_strategy, beat_candidates, reveal_budget.max_reveal_level, permission_intent.thread_permissions, query_focus.keyword_queries, source_discussion_ref
- chapters/{chapter_id}/scene_beats.json: chapter_id, beats, beats[].beat_id, beats[].beat_type, beats[].beat_goal, beats[].beat_conflict, beats[].visible_action, beats[].relationship_shift, beats[].information_drop, beats[].emotion_curve, beats[].micro_hook, beats[].exit_state, coverage_validation.passed, draft_consumption_map, story_promise_inputs, summary
- chapters/{chapter_id}/planning_branches/<branch_id>.json: schema_version, branch_id, mode_id, chapter_id, status, requires_user_confirm, forbidden_changes, output_contract

## runtime_facts
运行态事实与 evidence contract。

- runtime_facts/runtime_fact_manifest.json: schema_version, generated_at, covered_chapters, fact_event_count, status
- runtime_facts/chapter_deltas/{chapter_id}.json: schema_version, chapter_id, facts, summary_for_next_chapter, status
- runtime_facts/view_change_evidence/{chapter_id}.json: schema_version, chapter_id, evidence, status
- runtime_facts/runtime_fact_log/{chapter_id}.json: schema_version, chapter_id, events, status
- runtime_facts/apply_reports/{chapter_id}.json: schema_version, chapter_id, applied, rejected, conflicted, status

## results
章节结果物 contract。

- chapters/{chapter_id}/review_report.json: chapter_id, passed, issues
- chapters/{chapter_id}/review_annotations.json: chapter_id, chunks
- chapters/{chapter_id}/rewrite_plan.json: chapter_id, tasks
- chapters/{chapter_id}/finalize_report.json: chapter_id, passed, issues

## control_plane
控制平面正式 contract。

- workflow/progress.json: schema_version, project_id, current_stage_id, current_stage_name, completed_stages, pending_user_confirmation, updated_at
- workflow/capability_status.json: schema_version, generated_at, stages
- workflow/view_readiness_report.json: schema_version, generated_at, overall_status, base_views, effective_views, compiled_packs
- workflow/freshness_report.json: schema_version, generated_at, overall_status, blocking_items, base_views, effective_views, compiled_packs
- workflow/evidence_completeness_report.json: schema_version, generated_at, chapter_id, status, checks
- workflow/runtime_conflict_report.json: schema_version, generated_at, chapter_id, status, conflicted_fact_ids, conflicts
