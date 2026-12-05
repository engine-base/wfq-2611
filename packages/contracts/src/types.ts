// 生成物（scripts/ci/contract.mjs gen ← 08_api/types.ts ← openapi.yaml）。手で直さない。openapi:63675b0b17bc3eb2
export type ApiResponse<T> = { data: T; meta?: { cursor?: string; limit?: number; total?: number } };
export type ApiError = { error: string; code?: string; message?: string; details?: Array<{ field: string; message: string }>; retry_after_sec?: number };

export type Tenants = { name?: string; plan_id?: string | null; status_id?: string | null; live_at?: string | null; live_by?: string | null; billing_contact?: unknown | null; stopped_at?: string | null; stop_on?: string | null; stop_reason_key?: string | null; stop_noticed_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; client_visibility_default?: string; created_by?: string | null; deleted_at?: string | null; deletion_requested_at?: string | null; half_made_at?: string | null; logo_ref?: string | null; request_routing?: string | null; session_idle_hours?: number; session_max_days?: number; stop_notice?: string | null; updated_by?: string | null; who_billing?: string; who_delete_workspace?: string };
export type TenantsInput = { name?: string; plan_id?: string | null; status_id?: string | null; live_at?: string | null; live_by?: string | null; billing_contact?: unknown | null; stopped_at?: string | null; stop_on?: string | null; stop_reason_key?: string | null; stop_noticed_at?: string | null };
export type Scopes = { parent_id?: string | null; layer_id?: string | null; name?: string; ticket_prefix?: string | null; next_ticket_no?: number; color?: string | null; position?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ScopesInput = { parent_id?: string | null; layer_id?: string | null; name?: string; ticket_prefix?: string | null; next_ticket_no?: number; color?: string | null; position?: number };
export type MemberKinds = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type MemberKindsInput = { key?: string; label?: string };
export type Members = { kind_id?: string; display_name?: string; role_id?: string | null; manager_member_id?: string | null; auth_user_id?: string | null; setup_step?: number; agent_permission_mode?: string; agent_model?: string | null; agent_effort?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; avatar_ref?: string | null; call_name?: string | null; created_by?: string | null; deleted_at?: string | null; language?: string; scope_id?: string; setup_dismissed_at?: string | null; setup_skipped_keys?: string[]; suspended_at?: string | null; suspended_by?: string | null; theme?: string; timezone?: string; updated_by?: string | null; week_start?: number };
export type MembersInput = { kind_id?: string; display_name?: string; role_id?: string | null; manager_member_id?: string | null; auth_user_id?: string | null; setup_step?: number; agent_permission_mode?: string; agent_model?: string | null; agent_effort?: string | null };
export type SetupSteps = { n?: number; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type SetupStepsInput = { n?: number; label?: string };
export type Clones = { owner_member_id?: string | null; persona?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; auto_memory?: boolean; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ClonesInput = { owner_member_id?: string | null; persona?: string | null };
export type AiEmployees = { member_id?: string | null; provisioning_id?: string | null; template_ref?: string | null; paused_at?: string | null; paused_reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type AiEmployeesInput = { member_id?: string | null; provisioning_id?: string | null; template_ref?: string | null; paused_at?: string | null; paused_reason?: string | null };
export type GoalKinds = { key?: string; label?: string; progress_strategy?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type GoalKindsInput = { key?: string; label?: string; progress_strategy?: string | null };
export type Units = { key?: string; label?: string; symbol?: string | null; value_type_id?: string | null; decimals?: number | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type UnitsInput = { key?: string; label?: string; symbol?: string | null; value_type_id?: string | null; decimals?: number | null };
export type RollupKinds = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type RollupKindsInput = { key?: string; label?: string };
export type Goals = { ended_at?: string | null; parent_id?: string | null; rollup_kind_id?: string | null; rollup_spec?: unknown | null; kind_id?: string | null; period_start?: string | null; period_end?: string | null; target_value?: string | null; unit_id?: string | null; origin_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null; version?: number };
export type GoalsInput = { ended_at?: string | null; parent_id?: string | null; rollup_kind_id?: string | null; rollup_spec?: unknown | null; kind_id?: string | null; period_start?: string | null; period_end?: string | null; target_value?: string | null; unit_id?: string | null; origin_id?: string | null };
export type GoalAllocations = { goal_id?: string | null; assignee_member_id?: string | null; allocated_value?: string | null; agreement_status_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type GoalAllocationsInput = { goal_id?: string | null; assignee_member_id?: string | null; allocated_value?: string | null; agreement_status_id?: string | null };
export type GoalContributions = { child_goal_id?: string | null; parent_goal_id?: string | null; hypothesis_id?: string | null; verdict_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type GoalContributionsInput = { child_goal_id?: string | null; parent_goal_id?: string | null; hypothesis_id?: string | null; verdict_id?: string | null };
export type GoalVersions = { goal_id?: string | null; version?: number; name?: string | null; snapshot?: unknown | null; changed_at?: string | null; changed_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type GoalVersionsInput = { goal_id?: string | null; name?: string | null; snapshot?: unknown | null; changed_at?: string | null; changed_by?: string | null };
export type Hypotheses = { goal_id?: string | null; statement?: string | null; evidence?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type HypothesesInput = { goal_id?: string | null; statement?: string | null; evidence?: string | null };
export type Measures = { hypothesis_id?: string | null; statement?: string | null; expected_effect?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type MeasuresInput = { hypothesis_id?: string | null; statement?: string | null; expected_effect?: string | null };
export type Validations = { measure_id?: string | null; measured_value?: string | null; verdict_id?: string | null; measured_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ValidationsInput = { measure_id?: string | null; measured_value?: string | null; verdict_id?: string | null; measured_at?: string | null };
export type LedgerDefinitions = { kind_id?: string | null; name?: string | null; json_schema?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null; version?: number };
export type LedgerDefinitionsInput = { kind_id?: string | null; name?: string | null; json_schema?: unknown | null };
export type LedgerFields = { definition_id?: string | null; key?: string; label?: string; data_type_id?: string | null; required?: boolean | null; options_master_id?: string | null; order_no?: number | null; is_filterable?: boolean | null; is_sortable?: boolean | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type LedgerFieldsInput = { definition_id?: string | null; key?: string; label?: string; data_type_id?: string | null; required?: boolean | null; options_master_id?: string | null; order_no?: number | null; is_filterable?: boolean | null; is_sortable?: boolean | null };
export type LedgerStages = { definition_id?: string | null; key?: string; label?: string; order_no?: number | null; rules?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type LedgerStagesInput = { definition_id?: string | null; key?: string; label?: string; order_no?: number | null; rules?: unknown | null };
export type LedgerViews = { definition_id?: string | null; kind_id?: string | null; filters?: unknown | null; sorts?: unknown | null; columns?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type LedgerViewsInput = { definition_id?: string | null; kind_id?: string | null; filters?: unknown | null; sorts?: unknown | null; columns?: unknown | null };
export type LedgerRecords = { definition_id?: string | null; stage_id?: string | null; amount?: string | null; occurred_on?: string | null; assignee_id?: string | null; goal_id?: string | null; measure_id?: string | null; data?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type LedgerRecordsInput = { definition_id?: string | null; stage_id?: string | null; amount?: string | null; occurred_on?: string | null; assignee_id?: string | null; goal_id?: string | null; measure_id?: string | null; data?: unknown | null };
export type Duties = { ai_employee_id?: string | null; name?: string | null; definition_md?: string | null; constraints?: unknown | null; visibility_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null; version?: number };
export type DutiesInput = { ai_employee_id?: string | null; name?: string | null; definition_md?: string | null; constraints?: unknown | null; visibility_id?: string | null };
export type DutyVersions = { duty_id?: string | null; version?: number; snapshot?: unknown | null; changed_by?: string | null; change_reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type DutyVersionsInput = { duty_id?: string | null; snapshot?: unknown | null; changed_by?: string | null; change_reason?: string | null };
export type LearnedProcedures = { duty_id?: string | null; target_service_id?: string | null; status_id?: string | null; run_count?: number | null; avg_ms?: number | null; fail_count?: number | null; last_verified_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type LearnedProceduresInput = { duty_id?: string | null; target_service_id?: string | null; status_id?: string | null; run_count?: number | null; avg_ms?: number | null; fail_count?: number | null; last_verified_at?: string | null };
export type ProcedureSteps = { procedure_id?: string | null; order_no?: number | null; intent_ja?: string | null; locator?: unknown | null; is_variable?: boolean | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ProcedureStepsInput = { procedure_id?: string | null; order_no?: number | null; intent_ja?: string | null; is_variable?: boolean | null };
export type MemoryKinds = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type MemoryKindsInput = { key?: string; label?: string };
export type Memories = { kind_id?: string | null; owner_member_id?: string | null; title?: string | null; body?: string | null; confidence?: string | null; source_type_id?: string | null; source_ref_id?: string | null; approved_by?: string | null; approved_at?: string | null; digest_id?: string | null; superseded_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; auto?: boolean; created_by?: string | null; deleted_at?: string | null; embedding?: string[] | null; last_used_at?: string | null; scope_id?: string; updated_by?: string | null; use_count?: number; visibility?: string };
export type MemoriesInput = { kind_id?: string | null; owner_member_id?: string | null; title?: string | null; body?: string | null; confidence?: string | null; source_type_id?: string | null; source_ref_id?: string | null; approved_by?: string | null; approved_at?: string | null; digest_id?: string | null; superseded_by?: string | null };
export type MemoryDigests = { member_id?: string | null; from_on?: string | null; to_on?: string | null; conversation_count?: number | null; state_id?: string | null; result?: unknown | null; bridge_job_id?: string | null; started_at?: string | null; finished_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type MemoryDigestsInput = { member_id?: string | null; from_on?: string | null; to_on?: string | null; conversation_count?: number | null; state_id?: string | null; result?: unknown | null; bridge_job_id?: string | null; started_at?: string | null; finished_at?: string | null };
export type MemoryProposals = { memory_id?: string | null; target_scope_id?: string | null; proposer_member_id?: string | null; reviewer_member_id?: string | null; state_id?: string | null; conflict_group_id?: string | null; evidence?: unknown | null; decided_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type MemoryProposalsInput = { memory_id?: string | null; target_scope_id?: string | null; proposer_member_id?: string | null; reviewer_member_id?: string | null; state_id?: string | null; conflict_group_id?: string | null; evidence?: unknown | null; decided_at?: string | null };
export type EmbeddingModels = { key?: string; label?: string; dim?: number; state_id?: string; artifact_url?: string; sha256?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type EmbeddingModelsInput = { key?: string; label?: string; dim?: number; state_id?: string; artifact_url?: string; sha256?: string };
export type SearchEmbeddings = { target_type_id?: string; target_id?: string; model_id?: string; chunk_no?: string; content_hash?: string; embedding?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type SearchEmbeddingsInput = { target_type_id?: string; target_id?: string; model_id?: string; chunk_no?: string };
export type Tasks = { parent_task_id?: string; goal_id?: string | null; measure_id?: string | null; assignee_member_id?: string | null; status_id?: string | null; due_on?: string | null; title?: string | null; origin_id?: string | null; goal_changed_at?: string | null; next_action?: string | null; estimate_minutes?: number | null; actual_minutes?: number | null; planned_for?: string | null; blocked_reason_id?: string | null; blocked_since?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type TasksInput = { parent_task_id?: string; goal_id?: string | null; measure_id?: string | null; assignee_member_id?: string | null; status_id?: string | null; due_on?: string | null; title?: string | null; origin_id?: string | null; goal_changed_at?: string | null; next_action?: string | null; estimate_minutes?: number | null; actual_minutes?: number | null; planned_for?: string | null; blocked_reason_id?: string | null; blocked_since?: string | null };
export type TaskHandovers = { task_id?: string | null; from_member_id?: string | null; to_member_id?: string | null; mode_id?: string | null; agreement_status_id?: string | null; reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TaskHandoversInput = { task_id?: string | null; from_member_id?: string | null; to_member_id?: string | null; mode_id?: string | null; agreement_status_id?: string | null; reason?: string | null };
export type DailyPlans = { member_id?: string | null; plan_date?: string | null; capacity_minutes?: number | null; committed_at?: string | null; closed_at?: string | null; carry_over?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type DailyPlansInput = { member_id?: string | null; plan_date?: string | null; capacity_minutes?: number | null; committed_at?: string | null; closed_at?: string | null; carry_over?: unknown | null };
export type Triggers = { kind_id?: string | null; cron_expr?: string | null; timezone?: string | null; on_missed_id?: string | null; ttl_minutes?: number | null; enabled?: boolean | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type TriggersInput = { kind_id?: string | null; cron_expr?: string | null; timezone?: string | null; on_missed_id?: string | null; ttl_minutes?: number | null; enabled?: boolean | null };
export type Policies = { subject_kind_id?: string | null; action_kind_id?: string | null; mode_id?: string | null; params?: unknown | null; is_locked?: boolean | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; applies_to?: string; client_id?: string | null; created_by?: string | null; deleted_at?: string | null; escalate_to?: string | null; escalate_when?: unknown | null; exception_approval_id?: string | null; exception_of_policy_id?: string | null; kind?: string; kind_id?: string | null; last_used_at?: string | null; paused_at?: string | null; scope_id?: string; source_ref?: unknown | null; text?: string | null; updated_by?: string | null; use_count?: number; version?: number };
export type PoliciesInput = { subject_kind_id?: string | null; action_kind_id?: string | null; mode_id?: string | null; params?: unknown | null; is_locked?: boolean | null };
export type Approvals = { action_run_id?: string | null; requested_by?: string | null; approver_member_id?: string | null; status_id?: string | null; resolved_at?: string | null; note?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; bulk_batch_id?: string | null; created_by?: string | null; decided_at?: string | null; decision?: string | null; deleted_at?: string | null; escalated_by_policy_id?: string | null; human_checks?: unknown; irreversible?: boolean; kind?: string; level?: number; memory_candidate?: boolean; next_actor?: string | null; parent_approval_id?: string | null; return_reason?: string | null; return_targets?: unknown | null; scope_id?: string; step_up_at?: string | null; subject_id?: string | null; subject_type?: string | null; ticket_id?: string | null; updated_by?: string | null; withdrawn_at?: string | null };
export type ApprovalsInput = { action_run_id?: string | null; requested_by?: string | null; approver_member_id?: string | null; status_id?: string | null; resolved_at?: string | null; note?: string | null };
export type ActionRuns = { task_id?: string | null; action_kind_id?: string | null; choke_point_id?: string | null; service_id?: string | null; procedure_id?: string | null; status_id?: string | null; phase?: string | null; started_at?: string | null; finished_at?: string | null; tokens_in?: number | null; tokens_out?: number | null; cost?: string | null; error_summary?: string | null; ai_employee_id?: string | null; duty_id?: string | null; mode_id?: string | null; bridge_job_id?: string | null; taken_over_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; approval_id?: string | null; created_by?: string | null; deleted_at?: string | null; scope_id?: string; ticket_id?: string | null; updated_by?: string | null };
export type ActionRunsInput = { task_id?: string | null; action_kind_id?: string | null; choke_point_id?: string | null; service_id?: string | null; procedure_id?: string | null; status_id?: string | null; phase?: string | null; started_at?: string | null; finished_at?: string | null; tokens_in?: number | null; tokens_out?: number | null; cost?: string | null; error_summary?: string | null; ai_employee_id?: string | null; duty_id?: string | null; mode_id?: string | null; bridge_job_id?: string | null; taken_over_at?: string | null };
export type ServiceRegistry = { name?: string | null; domain?: string | null; automation_verdict_id?: string | null; notes?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ServiceRegistryInput = { name?: string | null; domain?: string | null; automation_verdict_id?: string | null; notes?: string | null };
export type CredentialKinds = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type CredentialKindsInput = { key?: string; label?: string };
export type Credentials = { name?: string; description?: string | null; layer?: string; service_id?: string | null; service_name?: string | null; service_domain?: string | null; kind_id?: string | null; provider_id?: string; vault_ref?: string | null; owner_member_id?: string | null; revoked_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; client_id?: string | null; created_by?: string | null; deleted_at?: string | null; destinations?: string[]; expires_at?: string | null; last_used_at?: string | null; login_check_at?: string | null; login_check_detail?: string | null; login_check_state?: string | null; purpose?: string | null; read_only?: boolean; scope_id?: string; two_factor_id?: string; updated_by?: string | null; use_count?: number };
export type CredentialsInput = { name?: string; description?: string | null; layer?: string; service_id?: string | null; service_name?: string | null; service_domain?: string | null; kind_id?: string | null; provider_id?: string; owner_member_id?: string | null; revoked_at?: string | null };
export type Conversations = { title?: string | null; participant_member_ids?: string[] | null; area?: string | null; subject_type?: string | null; parent_conversation_id?: string | null; agent_session_id?: string | null; branched_from_message_id?: string | null; owner_member_id?: string | null; closed_at?: string | null; title_auto?: boolean; starred_at?: string | null; incognito?: boolean; last_read_at?: string | null; talk_kind?: string; ticket_id?: string | null; deleted_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; scope_id?: string; updated_by?: string | null };
export type ConversationsInput = { title?: string | null; participant_member_ids?: string[] | null; area?: string | null; subject_type?: string | null; parent_conversation_id?: string | null; agent_session_id?: string | null; branched_from_message_id?: string | null; owner_member_id?: string | null; closed_at?: string | null; title_auto?: boolean; starred_at?: string | null; incognito?: boolean; last_read_at?: string | null; talk_kind?: string; ticket_id?: string | null };
export type BridgeJobs = { member_id?: string; conversation_id?: string | null; state_id?: string; prompt?: string; agent_session_id?: string | null; result?: string | null; partial?: string | null; stopped_reason?: string | null; sweep_failed_at?: string | null; sweep_error_code?: string | null; permission_mode?: string; model?: string | null; effort?: string | null; tools?: string[] | null; attachment_ids?: string[] | null; steer_seq?: number; tool_token_hash?: string | null; browser?: string | null; started_at?: string | null; finished_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; client_request_id?: string | null; created_by?: string | null; credential_id?: string | null; deleted_at?: string | null; kind?: string; resume_session_id?: string | null; scope_id?: string | null; stop_requested_at?: string | null; taken_session_id?: string | null; target_session_id?: string | null; updated_by?: string | null };
export type BridgeJobsInput = { member_id?: string; conversation_id?: string | null; state_id?: string; prompt?: string; agent_session_id?: string | null; result?: string | null; partial?: string | null; stopped_reason?: string | null; sweep_failed_at?: string | null; sweep_error_code?: string | null; permission_mode?: string; model?: string | null; effort?: string | null; tools?: string[] | null; attachment_ids?: string[] | null; steer_seq?: number; tool_token_hash?: string | null; browser?: string | null; started_at?: string | null; finished_at?: string | null };
export type BridgeJobStates = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type BridgeJobStatesInput = { key?: string; label?: string };
export type BridgeJobEvents = { member_id?: string; job_id?: string; kind?: string; seq?: number; request_id?: string | null; payload?: unknown; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string | null; updated_by?: string | null };
export type BridgeJobEventsInput = { member_id?: string; job_id?: string; kind?: string; seq?: number; request_id?: string | null; payload?: unknown };
export type PermissionRules = { member_id?: string | null; tool?: string | null; target_pattern?: string | null; decision_id?: string | null; bridge_job_event_id?: string | null; revoked_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type PermissionRulesInput = { member_id?: string | null; tool?: string | null; target_pattern?: string | null; decision_id?: string | null; bridge_job_event_id?: string | null; revoked_at?: string | null };
export type AgentUsageSnapshots = { member_id?: string | null; window_id?: string | null; utilization?: string | null; resets_at?: string | null; observed_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type AgentUsageSnapshotsInput = { member_id?: string | null; window_id?: string | null; utilization?: string | null; resets_at?: string | null; observed_at?: string | null };
export type Messages = { conversation_id?: string | null; sender_member_id?: string | null; body?: string | null; attachments?: unknown | null; action_run_id?: string | null; kind?: string | null; options?: unknown | null; confidence?: string | null; citations?: unknown | null; parent_message_id?: string | null; quote?: unknown | null; work?: unknown | null; send_state?: string | null; transcript_uuid?: string | null; undo_action_run_id?: string | null; read_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; author_name?: string | null; created_by?: string | null; deleted_at?: string | null; job_id?: string | null; updated_by?: string | null; visibility?: string };
export type MessagesInput = { conversation_id?: string | null; sender_member_id?: string | null; body?: string | null; attachments?: unknown | null; action_run_id?: string | null; kind?: string | null; options?: unknown | null; confidence?: string | null; citations?: unknown | null; parent_message_id?: string | null; quote?: unknown | null; work?: unknown | null; send_state?: string | null; transcript_uuid?: string | null; undo_action_run_id?: string | null; read_at?: string | null };
export type Artifacts = { task_id?: string | null; format_id?: string | null; storage_ref?: string | null; template_id?: string | null; approved_by?: string | null; source_message_id?: string | null; title?: string | null; owner_member_id?: string | null; current_version?: number | null; source_conversation_id?: string | null; source_job_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type ArtifactsInput = { task_id?: string | null; format_id?: string | null; template_id?: string | null; approved_by?: string | null; source_message_id?: string | null; title?: string | null; owner_member_id?: string | null; current_version?: number | null; source_conversation_id?: string | null; source_job_id?: string | null };
export type ArtifactVersions = { artifact_id?: string; version?: number; storage_ref?: string; size_bytes?: string | null; owner_member_id?: string | null; reverted_from?: number | null; note?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type ArtifactVersionsInput = { artifact_id?: string; size_bytes?: string | null; owner_member_id?: string | null; reverted_from?: number | null; note?: string | null };
export type AuditEvents = { entries?: string[]; next_cursor?: string | null; scope?: string; scan_capped?: boolean };
export type AuditEventsInput = { actor_member_id?: string | null; actor_role?: string; action?: string; target_type?: string; target_id?: string | null; choke_point_id?: string | null; payload?: unknown; occurred_at?: string };
export type SessionKinds = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type SessionKindsInput = { key?: string; label?: string };
export type RevokeReasons = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type RevokeReasonsInput = { key?: string; label?: string };
export type Layers = { key?: string; label?: string; order_no?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type LayersInput = { key?: string; label?: string; order_no?: number };
export type TargetKinds = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type TargetKindsInput = { key?: string; label?: string };
export type Abilities = { key?: string; label?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type AbilitiesInput = { key?: string; label?: string };
export type Permissions = { grantee_member_id?: string; target_kind_id?: string; scope_id?: string | null; ability_id?: string; granted_by?: string | null; revoked_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; bundle_role?: string | null; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type PermissionsInput = { grantee_member_id?: string; target_kind_id?: string; ability_id?: string; granted_by?: string | null; revoked_at?: string | null };
export type AccountEvents = { kind_id?: string | null; subject_type?: string | null; subject_id?: string | null; requested_by?: string | null; status_id?: string | null; resolved_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type AccountEventsInput = { kind_id?: string | null; subject_type?: string | null; subject_id?: string | null; requested_by?: string | null; status_id?: string | null; resolved_at?: string | null };
export type AccountEventItems = { event_id?: string | null; object_kind?: string | null; disposition_id?: string | null; target_ref?: string | null; decided_by?: string | null; done_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type AccountEventItemsInput = { event_id?: string | null; object_kind?: string | null; disposition_id?: string | null; target_ref?: string | null; decided_by?: string | null; done_at?: string | null };
export type Sessions = { member_id?: string; kind_id?: string; auth_session_id?: string | null; device_label?: string | null; ip_region?: string | null; issued_at?: string; last_seen_at?: string; revoked_at?: string | null; revoke_reason_id?: string | null; device_token_hash?: string | null; alive_at?: string | null; bridge_version?: string | null; machine_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; browser?: string; cli_model?: string | null; country?: string | null; created_by?: string | null; deleted_at?: string | null; device?: string | null; health?: unknown | null; health_at?: string | null; last_ip?: string | null; login_kind?: string | null; mfa_pending?: boolean; step_up_at?: string | null; terms_pending?: boolean; updated_by?: string | null };
export type SessionsInput = { member_id?: string; kind_id?: string; auth_session_id?: string | null; device_label?: string | null; ip_region?: string | null; issued_at?: string; last_seen_at?: string; revoked_at?: string | null; revoke_reason_id?: string | null; device_token_hash?: string | null; alive_at?: string | null; bridge_version?: string | null; machine_id?: string | null };
export type SupportAccessGrants = { granted_by_member_id?: string | null; scope?: string; expires_at?: string; revoked_at?: string | null; ops_member_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; closed_at?: string | null; created_by?: string | null; deleted_at?: string | null; inquiry_id?: string | null; reason?: string | null; updated_by?: string | null };
export type SupportAccessGrantsInput = { granted_by_member_id?: string | null; scope?: string; expires_at?: string; revoked_at?: string | null; ops_member_id?: string | null };
export type RetentionHolds = { record_type?: string | null; record_ref?: string | null; retain_until?: string | null; legal_basis?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type RetentionHoldsInput = { record_type?: string | null; record_ref?: string | null; retain_until?: string | null; legal_basis?: string | null };
export type ErasureCertificates = { issued_at?: string | null; content_hash?: string | null; sent_to?: string | null; storage_ref?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ErasureCertificatesInput = { issued_at?: string | null; sent_to?: string | null };
export type Distributions = { kind_id?: string | null; key?: string; name?: string | null; current_version?: number | null; plan_ids?: string[] | null; is_locked?: boolean | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type DistributionsInput = { kind_id?: string | null; key?: string; name?: string | null; current_version?: number | null; plan_ids?: string[] | null; is_locked?: boolean | null };
export type DistributionVersions = { distribution_id?: string | null; version?: number; snapshot?: unknown | null; released_at?: string | null; released_by?: string | null; change_reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type DistributionVersionsInput = { distribution_id?: string | null; snapshot?: unknown | null; released_at?: string | null; released_by?: string | null; change_reason?: string | null };
export type TenantDistributions = { distribution_id?: string | null; version_in_use?: number | null; enabled?: boolean | null; override?: unknown | null; disabled_by?: string | null; offered_version?: number | null; offered_at?: string | null; chosen?: string | null; chosen_at?: string | null; chosen_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TenantDistributionsInput = { distribution_id?: string | null; version_in_use?: number | null; enabled?: boolean | null; override?: unknown | null; disabled_by?: string | null; offered_version?: number | null; offered_at?: string | null; chosen?: string | null; chosen_at?: string | null; chosen_by?: string | null };
export type ServiceRegistryVersions = { service_id?: string | null; version?: number; automation_verdict_id?: string | null; reason?: string | null; released_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ServiceRegistryVersionsInput = { service_id?: string | null; automation_verdict_id?: string | null; reason?: string | null; released_at?: string | null };
export type ServiceRequests = { service_name?: string | null; url?: string | null; requested_by?: string | null; verdict_id?: string | null; decided_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ServiceRequestsInput = { service_name?: string | null; url?: string | null; requested_by?: string | null; verdict_id?: string | null; decided_at?: string | null };
export type ReviewRequests = { subject_type?: string | null; subject_id?: string | null; anonymization_check?: unknown | null; status_id?: string | null; reviewer_ops_member_id?: string | null; decided_at?: string | null; reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ReviewRequestsInput = { subject_type?: string | null; subject_id?: string | null; anonymization_check?: unknown | null; status_id?: string | null; reviewer_ops_member_id?: string | null; decided_at?: string | null; reason?: string | null };
export type OpsMembers = { member_id?: string | null; ops_role_id?: string | null; revoked_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; caps?: string[]; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type OpsMembersInput = { member_id?: string | null; ops_role_id?: string | null; revoked_at?: string | null };
export type OpsAuditEvents = { ops_member_id?: string | null; target_tenant_id?: string; action?: string; target_type?: string; target_id?: string | null; grant_id?: string | null; payload?: unknown; occurred_at?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type OpsAuditEventsInput = { ops_member_id?: string | null; target_tenant_id?: string; action?: string; target_type?: string; target_id?: string | null; grant_id?: string | null; payload?: unknown; occurred_at?: string };
export type SecurityEvents = { kind_id?: string; step_up?: string; step_up_failed?: string; member_id?: string | null; ip_region?: string | null; detail?: unknown; occurred_at?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type SecurityEventsInput = { kind_id?: string; step_up?: string; step_up_failed?: string; member_id?: string | null; ip_region?: string | null; detail?: unknown; occurred_at?: string };
export type Inquiries = { opened_by_member_id?: string | null; title?: string | null; topic_key?: string | null; state?: string; asker_read_at?: string | null; last_message_at?: string | null; conversation_id?: string | null; assignee_ops_member_id?: string | null; ai_first_answered_at?: string | null; kind_id?: string | null; status_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; context?: unknown; created_by?: string | null; deleted_at?: string | null; later_until?: string | null; updated_by?: string | null };
export type InquiriesInput = { opened_by_member_id?: string | null; title?: string | null; topic_key?: string | null; state?: string; asker_read_at?: string | null; last_message_at?: string | null; conversation_id?: string | null; assignee_ops_member_id?: string | null; ai_first_answered_at?: string | null; kind_id?: string | null; status_id?: string | null };
export type Notices = { kind_id?: string | null; title?: string | null; body?: string | null; target_plan_ids?: string[] | null; target_tenant_id?: string | null; publish_at?: string | null; published_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; admins_only?: boolean; affects?: unknown; created_by?: string | null; deleted_at?: string | null; emailed_admins_at?: string | null; impact?: string | null; maintenance_from?: string | null; maintenance_to?: string | null; placements?: string[]; state?: string; target_tenant_ids?: string[] | null; updated_by?: string | null };
export type NoticesInput = { kind_id?: string | null; title?: string | null; body?: string | null; target_plan_ids?: string[] | null; target_tenant_id?: string | null; publish_at?: string | null; published_by?: string | null };
export type NoticeDeliveries = { notice_id?: string | null; member_id?: string | null; delivered_at?: string | null; read_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type NoticeDeliveriesInput = { notice_id?: string | null; member_id?: string | null; delivered_at?: string | null; read_at?: string | null };
export type NoticeUpdates = { notice_id?: string; state?: string; body?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type NoticeUpdatesInput = { notice_id?: string; state?: string; body?: string };
export type StatusIncidents = { component_id?: string | null; service_id?: string | null; state_id?: string | null; started_at?: string | null; resolved_at?: string | null; note?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; body?: string | null; created_by?: string | null; deleted_at?: string | null; notice_id?: string | null; state?: string; updated_by?: string | null };
export type StatusIncidentsInput = { component_id?: string | null; service_id?: string | null; state_id?: string | null; started_at?: string | null; resolved_at?: string | null; note?: string | null };
export type NotificationPreferences = { member_id?: string | null; event_kind_id?: string | null; channel_id?: string | null; enabled?: boolean | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type NotificationPreferencesInput = { member_id?: string | null; event_kind_id?: string | null; channel_id?: string | null; enabled?: boolean | null };
export type Notifications = { member_id?: string | null; channel_id?: string | null; event_kind_id?: string | null; payload?: unknown | null; dedupe_key?: string | null; sent_at?: string | null; failed_at?: string | null; read_at?: string | null; retry_count?: number | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type NotificationsInput = { member_id?: string | null; channel_id?: string | null; event_kind_id?: string | null; payload?: unknown | null; sent_at?: string | null; failed_at?: string | null; read_at?: string | null; retry_count?: number | null };
export type Plans = { key?: string; name?: string | null; price_monthly?: string | null; limits?: unknown | null; current_version?: number | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type PlansInput = { key?: string; name?: string | null; price_monthly?: string | null; limits?: unknown | null; current_version?: number | null };
export type PlanVersions = { plan_id?: string | null; version?: number; snapshot?: unknown | null; released_at?: string | null; price_monthly?: number | null; member_limit?: number | null; new_from?: string | null; existing_from?: string | null; proposal_id?: string | null; decided_by?: string | null; trial_days?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type PlanVersionsInput = { plan_id?: string | null; snapshot?: unknown | null; released_at?: string | null; price_monthly?: number | null; member_limit?: number | null; new_from?: string | null; existing_from?: string | null; proposal_id?: string | null; decided_by?: string | null; trial_days?: number };
export type Subscriptions = { plan_id?: string | null; status_id?: string | null; started_at?: string | null; suspended_at?: string | null; ended_at?: string | null; billing_contact?: unknown | null; payment_method_id?: string; stripe_customer_ref?: string; stripe_subscription_ref?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type SubscriptionsInput = { plan_id?: string | null; status_id?: string | null; started_at?: string | null; suspended_at?: string | null; ended_at?: string | null; billing_contact?: unknown | null; payment_method_id?: string; stripe_customer_ref?: string; stripe_subscription_ref?: string };
export type PlanChangeRequests = { from_plan_id?: string | null; to_plan_id?: string | null; requested_by?: string | null; status_id?: string | null; dependencies_event_id?: string | null; decided_by_ops_member_id?: string | null; decided_at?: string | null; effective_from?: string | null; prorated_amount?: number | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type PlanChangeRequestsInput = { from_plan_id?: string | null; to_plan_id?: string | null; requested_by?: string | null; status_id?: string | null; dependencies_event_id?: string | null; decided_by_ops_member_id?: string | null; decided_at?: string | null; effective_from?: string | null; prorated_amount?: number | null };
export type UsageMeters = { meter_key?: string | null; period_start?: string | null; value?: string | null; limit_value?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type UsageMetersInput = { meter_key?: string | null; period_start?: string | null; value?: string | null; limit_value?: string | null };
export type Invoices = { subscription_id?: string | null; period_start?: string | null; period_end?: string | null; amount?: string | null; issued_at?: string | null; due_on?: string | null; status_id?: string | null; pdf_ref?: string | null; plan_name?: string | null; price_amount?: number | null; tax_amount?: number | null; prorated_amount?: number | null; overdue_noticed_at?: string | null; overdue_week_noticed_at?: string | null; stripe_invoice_ref?: string; hosted_url?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type InvoicesInput = { subscription_id?: string | null; period_start?: string | null; period_end?: string | null; amount?: string | null; issued_at?: string | null; due_on?: string | null; status_id?: string | null; pdf_ref?: string | null; plan_name?: string | null; price_amount?: number | null; tax_amount?: number | null; prorated_amount?: number | null; overdue_noticed_at?: string | null; overdue_week_noticed_at?: string | null; stripe_invoice_ref?: string; hosted_url?: string };
export type OpsInvoiceTemplates = { company?: string; address?: string; reg_no?: string; contact?: string; payee?: string; note?: string; version?: number; updated_by?: string | null; updated_at?: string; id: string; tenant_id?: string; created_at?: string };
export type OpsInvoiceTemplatesInput = { company?: string; address?: string; reg_no?: string; contact?: string; payee?: string; note?: string };
export type Payments = { invoice_id?: string | null; paid_on?: string | null; amount?: string | null; method_id?: string | null; recorded_by_ops_member_id?: string | null; stripe_payment_ref?: string; payer_name?: string | null; reverses_payment_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type PaymentsInput = { invoice_id?: string | null; paid_on?: string | null; amount?: string | null; method_id?: string | null; recorded_by_ops_member_id?: string | null; stripe_payment_ref?: string; payer_name?: string | null; reverses_payment_id?: string | null };
export type ErrorEvents = { error_code?: string; member_id?: string | null; screen_id?: string | null; context?: unknown; shown_at?: string; next_action_taken_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ErrorEventsInput = { error_code?: string; member_id?: string | null; screen_id?: string | null; context?: unknown; shown_at?: string; next_action_taken_at?: string | null };
export type Imports = { file_ref?: string | null; detected_kind_id?: string | null; proposal?: unknown | null; status_id?: string | null; applied_at?: string | null; applied_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type ImportsInput = { file_ref?: string | null; detected_kind_id?: string | null; proposal?: unknown | null; status_id?: string | null; applied_at?: string | null; applied_by?: string | null };
export type Integrations = { service_id?: string | null; kind_id?: string | null; credential_id?: string | null; scopes?: string[] | null; status_id?: string | null; connected_at?: string | null; revoked_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type IntegrationsInput = { service_id?: string | null; kind_id?: string | null; credential_id?: string | null; scopes?: string[] | null; status_id?: string | null; connected_at?: string | null; revoked_at?: string | null };
export type Invitations = { email?: string | null; scope_id?: string | null; role_id?: string | null; permission_preset?: unknown; token_hash?: string; expires_at?: string; accepted_member_id?: string | null; revoked_at?: string | null; message?: string | null; resend_requested_at?: string | null; guest_group_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; resent_at?: string | null; updated_by?: string | null };
export type InvitationsInput = { email?: string | null; role_id?: string | null; permission_preset?: unknown; expires_at?: string; accepted_member_id?: string | null; revoked_at?: string | null; message?: string | null; resend_requested_at?: string | null; guest_group_id?: string | null };
export type PendingSignup = { email?: string; name?: string; company_name?: string; pw_iv?: string; token_hash?: string; expires_at?: string; sent_at?: string; send_error?: string; consumed_at?: string; pwned_acked_at?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type PendingSignupInput = { email?: string; name?: string; company_name?: string; pw_iv?: string; expires_at?: string; sent_at?: string; send_error?: string; consumed_at?: string; pwned_acked_at?: string };
export type ExportJobs = { requested_by?: string | null; kind_id?: string; storage_ref?: string | null; status_id?: string; expires_at?: string | null; downloaded_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ExportJobsInput = { requested_by?: string | null; kind_id?: string; status_id?: string; expires_at?: string | null; downloaded_at?: string | null };
export type Attachments = { owner_type?: string | null; owner_id?: string | null; storage_ref?: string | null; mime?: string | null; size?: string | null; name?: string | null; uploaded_by?: string | null; scanned_at?: string | null; upload_token_hash?: string | null; upload_expires_at?: string | null; upload_ref?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type AttachmentsInput = { owner_type?: string | null; owner_id?: string | null; mime?: string | null; size?: string | null; name?: string | null; uploaded_by?: string | null; scanned_at?: string | null };
export type Skills = { kind_id?: string | null; key?: string; name?: string | null; purpose?: string | null; current_version?: number | null; plan_ids?: string[] | null; visibility_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; owner_member_id?: string | null; scope_id?: string | null; updated_by?: string | null };
export type SkillsInput = { kind_id?: string | null; key?: string; name?: string | null; purpose?: string | null; current_version?: number | null; plan_ids?: string[] | null; visibility_id?: string | null };
export type SkillVersions = { skill_id?: string | null; version?: number; package_ref?: string | null; changelog?: string | null; tested_at?: string | null; test_result?: unknown | null; released_at?: string | null; released_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; checked?: unknown | null; fields?: unknown; state?: string };
export type SkillVersionsInput = { skill_id?: string | null; changelog?: string | null; tested_at?: string | null; test_result?: unknown | null; released_at?: string | null; released_by?: string | null };
export type SkillTestRuns = { skill_version_id?: string | null; ops_member_id?: string | null; mode?: string | null; started_at?: string | null; finished_at?: string | null; result?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type SkillTestRunsInput = { skill_version_id?: string | null; ops_member_id?: string | null; mode?: string | null; started_at?: string | null; finished_at?: string | null; result?: unknown | null };
export type SkillAttachments = { skill_id?: string | null; version_in_use?: number | null; target_type?: string | null; target_id?: string | null; enabled?: boolean | null; disabled_by?: string | null; attached_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type SkillAttachmentsInput = { skill_id?: string | null; version_in_use?: number | null; target_type?: string | null; target_id?: string | null; enabled?: boolean | null; disabled_by?: string | null; attached_at?: string | null };
export type PaymentMethods = { kind_id?: string | null; stripe_customer_ref?: string | null; brand?: string | null; last4?: string | null; expires_on?: string | null; registered_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type PaymentMethodsInput = { kind_id?: string | null; stripe_customer_ref?: string | null; brand?: string | null; last4?: string | null; expires_on?: string | null; registered_at?: string | null };
export type BillingEvents = { stripe_event_ref?: string | null; kind?: string | null; payload?: unknown | null; received_at?: string | null; processed_at?: string | null; signature_ok?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type BillingEventsInput = { stripe_event_ref?: string | null; kind?: string | null; payload?: unknown | null; received_at?: string | null; processed_at?: string | null; signature_ok?: string | null };
export type LlmRoutes = { default_kind_id?: string | null; offline_kind_id?: string | null; provider_id?: string | null; credential_id?: string | null; managed_allowed_by_ops_member_id?: string | null; managed_allowed_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type LlmRoutesInput = { default_kind_id?: string | null; offline_kind_id?: string | null; provider_id?: string | null; credential_id?: string | null; managed_allowed_by_ops_member_id?: string | null; managed_allowed_at?: string | null };
export type LlmCapabilities = { key?: string; label?: string; provider_id?: string | null; capability_id?: string | null; supported?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type LlmCapabilitiesInput = { key?: string; label?: string; provider_id?: string | null; capability_id?: string | null; supported?: string | null };
export type PushDevices = { member_id?: string | null; platform_id?: string | null; token_ref?: string | null; app_version?: number | null; last_seen_at?: string | null; revoked_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type PushDevicesInput = { member_id?: string | null; platform_id?: string | null; token_ref?: string | null; app_version?: number | null; last_seen_at?: string | null; revoked_at?: string | null };
export type DisclosureVersions = { version?: number | null; generated_at?: string | null; content_hash?: string | null; pdf_ref?: string | null; dpa_ref?: string | null; released_by?: string | null; notice_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type DisclosureVersionsInput = { generated_at?: string | null; pdf_ref?: string | null; dpa_ref?: string | null; released_by?: string | null; notice_id?: string | null };
export type Subprocessors = { name?: string | null; purpose?: string | null; region?: string | null; data_kinds?: string[] | null; effective_from?: string | null; announced_at?: string | null; retired_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type SubprocessorsInput = { name?: string | null; purpose?: string | null; region?: string | null; data_kinds?: string[] | null; effective_from?: string | null; announced_at?: string | null; retired_at?: string | null };
export type Tickets = { number?: string; kind_id?: string; stage_id?: string; title?: string; assignee_member_id?: string | null; completed_at?: string | null; completed_by?: string | null; delegated_to_clone?: boolean; client_id?: string | null; parent_ticket_id?: string | null; derived_from_ticket_id?: string | null; start_on?: string | null; due_on?: string | null; priority?: string; milestone_id?: string | null; estimate_minutes?: number | null; actual_minutes?: number | null; work_type_id?: string | null; work_type_version?: number | null; hold_reason?: string | null; resume_condition?: string | null; priority_reason?: string | null; deleted_by?: string | null; created_by?: string | null; draft_import_id?: string | null; no_spec_reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; client_share?: unknown; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type TicketsInput = { number?: string; kind_id?: string; stage_id?: string; title?: string; assignee_member_id?: string | null; completed_at?: string | null; completed_by?: string | null; delegated_to_clone?: boolean; client_id?: string | null; parent_ticket_id?: string | null; derived_from_ticket_id?: string | null; start_on?: string | null; due_on?: string | null; priority?: string; milestone_id?: string | null; estimate_minutes?: number | null; actual_minutes?: number | null; work_type_id?: string | null; work_type_version?: number | null; hold_reason?: string | null; resume_condition?: string | null; priority_reason?: string | null; deleted_by?: string | null; draft_import_id?: string | null; no_spec_reason?: string | null };
export type TicketSections = { ticket_id?: string; section_key?: string; position?: number; body?: unknown; version?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketSectionsInput = { ticket_id?: string; section_key?: string; position?: number; body?: unknown };
export type TicketSectionVersions = { ticket_id?: string; section_id?: string; version?: number; body?: unknown; edited_by?: string | null; edited_at?: string; edited_by_clone?: boolean; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; restored_from?: number | null; updated_by?: string | null };
export type TicketSectionVersionsInput = { ticket_id?: string; section_id?: string; body?: unknown; edited_by?: string | null; edited_at?: string; edited_by_clone?: boolean };
export type TicketKinds = { name?: string; color?: string | null; color_key?: string | null; position?: number; is_builtin?: boolean; body_template?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; description?: string | null; template_hash?: string | null; template_key?: string | null; updated_by?: string | null };
export type TicketKindsInput = { name?: string; color?: string | null; color_key?: string | null; position?: number; is_builtin?: boolean; body_template?: unknown | null };
export type KindSections = { kind_id?: string; section_key?: string; label?: string; mode?: string; position?: number; default_test_specs?: unknown | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; client_visible?: boolean; content_type?: string; created_by?: string | null; deleted_at?: string | null; hint?: string | null; updated_by?: string | null; used_for_acceptance?: boolean };
export type KindSectionsInput = { kind_id?: string; section_key?: string; label?: string; mode?: string; position?: number; default_test_specs?: unknown | null };
export type TicketStages = { key?: string | null; name?: string; color_key?: string; position?: number; is_fixed?: boolean; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; template_hash?: string | null; template_key?: string | null; updated_by?: string | null };
export type TicketStagesInput = { key?: string | null; name?: string; color_key?: string; position?: number; is_fixed?: boolean };
export type TicketPriorities = { key?: string; name?: string; color_key?: string; dir?: string; reason_required?: boolean; position?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketPrioritiesInput = { key?: string; name?: string; color_key?: string; dir?: string; reason_required?: boolean; position?: number };
export type TicketMilestones = { name?: string; due_on?: string; description?: string | null; position?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketMilestonesInput = { name?: string; due_on?: string; description?: string | null; position?: number };
export type ClassAxes = { key?: string; name?: string; is_builtin?: boolean; position?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ClassAxesInput = { key?: string; name?: string; is_builtin?: boolean; position?: number };
export type ClassValues = { axis_id?: string; label?: string; color?: string | null; position?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ClassValuesInput = { axis_id?: string; label?: string; color?: string | null; position?: number };
export type TicketClassValues = { ticket_id?: string; value_id?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketClassValuesInput = { ticket_id?: string; value_id?: string };
export type CustomFields = { name?: string; field_type?: string; required?: boolean; description?: string | null; options?: unknown; position?: number; template_key?: string | null; template_hash?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type CustomFieldsInput = { name?: string; field_type?: string; required?: boolean; description?: string | null; options?: unknown; position?: number; template_key?: string | null; template_hash?: string | null };
export type CustomFieldKinds = { field_id?: string; kind_id?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type CustomFieldKindsInput = { field_id?: string; kind_id?: string };
export type TicketFieldValues = { ticket_id?: string; field_id?: string; value?: unknown; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketFieldValuesInput = { ticket_id?: string; field_id?: string; value?: unknown };
export type HandoverRules = { target?: string; axis_id?: string | null; mode?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type HandoverRulesInput = { target?: string; axis_id?: string | null; mode?: string };
export type TestSpecs = { ticket_id?: string; check_kind?: string | null; title?: string; judge_type?: string | null; params?: unknown; version?: number; off_reason?: string | null; checked_at?: string | null; checked_by_member_id?: string | null; checked_by_ai?: boolean; checked_basis?: string | null; source?: string; source_ref_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TestSpecsInput = { ticket_id?: string; check_kind?: string | null; title?: string; judge_type?: string | null; params?: unknown; off_reason?: string | null; checked_at?: string | null; checked_by_member_id?: string | null; checked_by_ai?: boolean; checked_basis?: string | null; source?: string; source_ref_id?: string | null };
export type Checks = { ticket_id?: string; test_spec_id?: string; spec_version?: number; artifact_version_id?: string | null; attempt?: number; result?: string; evidence?: unknown; runner?: string; checked_by_member_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ChecksInput = { ticket_id?: string; test_spec_id?: string; spec_version?: number; artifact_version_id?: string | null; attempt?: number; result?: string; evidence?: unknown; runner?: string; checked_by_member_id?: string | null };
export type TicketDecisions = { ticket_id?: string; text?: string; reason?: string | null; decided_by?: string | null; decided_at?: string; source_message_id?: string | null; superseded_by_id?: string | null; promoted_to?: string; decided_note?: string | null; cancelled_at?: string | null; cancelled_by?: string | null; cancel_reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; decided_by_ai_of?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketDecisionsInput = { ticket_id?: string; text?: string; reason?: string | null; decided_by?: string | null; decided_at?: string; source_message_id?: string | null; superseded_by_id?: string | null; promoted_to?: string; decided_note?: string | null; cancelled_at?: string | null; cancelled_by?: string | null; cancel_reason?: string | null };
export type TicketMessages = { ticket_id?: string; author_member_id?: string | null; kind?: string; body?: string | null; mentions?: string[]; changes?: unknown | null; quote_of_id?: string | null; reactions?: unknown; notify_member_ids?: string[]; quote_text?: string | null; edited_at?: string | null; deleted_by?: string | null; guest_visible?: boolean; from_request?: boolean; actor_kind?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketMessagesInput = { ticket_id?: string; author_member_id?: string | null; kind?: string; body?: string | null; mentions?: string[]; changes?: unknown | null; quote_of_id?: string | null; reactions?: unknown; notify_member_ids?: string[]; quote_text?: string | null; edited_at?: string | null; deleted_by?: string | null; guest_visible?: boolean; from_request?: boolean; actor_kind?: string };
export type ReferenceLogs = { ticket_id?: string | null; action_run_id?: string | null; member_id?: string | null; bridge_job_id?: string | null; ref_type?: string; ref_id?: string | null; url?: string | null; title?: string | null; seen_at?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ReferenceLogsInput = { ticket_id?: string | null; action_run_id?: string | null; member_id?: string | null; bridge_job_id?: string | null; ref_type?: string; ref_id?: string | null; url?: string | null; title?: string | null; seen_at?: string };
export type KnowledgePages = { is_personal?: boolean; parent_page_id?: string | null; title?: string; summary?: string; is_must?: boolean; copied_from_page_id?: string | null; folder_id?: string | null; position?: number; owner_member_id?: string; state?: string; verify_interval_days?: number | null; verified_at?: string | null; verify_due_on?: string | null; topics?: string[]; current_version?: number; form?: string; archived_at?: string | null; archived_to_page_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type KnowledgePagesInput = { is_personal?: boolean; parent_page_id?: string | null; title?: string; summary?: string; is_must?: boolean; copied_from_page_id?: string | null; folder_id?: string | null; position?: number; owner_member_id?: string; state?: string; verify_interval_days?: number | null; verified_at?: string | null; verify_due_on?: string | null; topics?: string[]; current_version?: number; form?: string; archived_at?: string | null; archived_to_page_id?: string | null };
export type KnowledgePageVersions = { page_id?: string; version?: number; kind?: string; body?: unknown; note?: string | null; author_member_id?: string | null; proposed_from_ticket_id?: string | null; proposed_by_clone?: boolean; decision?: string | null; decline_reason?: string | null; decided_by?: string | null; decided_at?: string | null; published_by?: string | null; published_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type KnowledgePageVersionsInput = { page_id?: string; kind?: string; body?: unknown; note?: string | null; author_member_id?: string | null; proposed_from_ticket_id?: string | null; proposed_by_clone?: boolean; decision?: string | null; decline_reason?: string | null; decided_by?: string | null; decided_at?: string | null; published_by?: string | null; published_at?: string | null };
export type KnowledgeLinks = { from_page_id?: string; to_type?: string; to_id?: string; anchor?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type KnowledgeLinksInput = { from_page_id?: string; to_type?: string; to_id?: string; anchor?: string | null };
export type KnowledgeBreaches = { ticket_id?: string; page_id?: string; test_spec_id?: string | null; kind?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type KnowledgeBreachesInput = { ticket_id?: string; page_id?: string; test_spec_id?: string | null; kind?: string };
export type KnowledgeFolders = { is_personal?: boolean; owner_member_id?: string; parent_folder_id?: string | null; name?: string; position?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; scope_id?: string; updated_by?: string | null };
export type KnowledgeFoldersInput = { is_personal?: boolean; owner_member_id?: string; parent_folder_id?: string | null; name?: string; position?: number };
export type KnowledgeLimits = { shelf?: string; must_max?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type KnowledgeLimitsInput = { shelf?: string; must_max?: number };
export type KnowledgeRequests = { kind?: string; page_id?: string | null; folder_id?: string | null; from_scope_id?: string; from_is_personal?: boolean; to_scope_id?: string; to_folder_id?: string | null; requested_by?: string; message?: string | null; state?: string; decided_by?: string | null; decided_at?: string | null; decline_reason?: string | null; dismissed_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type KnowledgeRequestsInput = { kind?: string; page_id?: string | null; folder_id?: string | null; from_scope_id?: string; from_is_personal?: boolean; to_scope_id?: string; to_folder_id?: string | null; requested_by?: string; message?: string | null; state?: string; decided_by?: string | null; decided_at?: string | null; decline_reason?: string | null; dismissed_at?: string | null };
export type KnowledgeShares = { page_id?: string | null; folder_id?: string | null; group_id?: string; request_id?: string | null; shared_by?: string; ended_at?: string | null; ended_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type KnowledgeSharesInput = { page_id?: string | null; folder_id?: string | null; group_id?: string; request_id?: string | null; shared_by?: string; ended_at?: string | null; ended_by?: string | null };
export type Clients = { name?: string; owner_member_id?: string | null; visibility?: string; default_share?: unknown; routing?: string | null; email_domain?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ClientsInput = { name?: string; owner_member_id?: string | null; visibility?: string; default_share?: unknown; routing?: string | null; email_domain?: string | null };
export type ClientGroups = { client_id?: string; scope_id?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ClientGroupsInput = { client_id?: string };
export type ClientContacts = { client_id?: string; name?: string; email?: string | null; role?: string; member_id?: string | null; cc_role?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ClientContactsInput = { client_id?: string; name?: string; email?: string | null; role?: string; member_id?: string | null; cc_role?: string };
export type ClientRequests = { client_id?: string | null; guest_group_id?: string | null; contact_id?: string | null; title?: string; body?: string | null; due_on?: string | null; state?: string; ticket_id?: string | null; routed_scope_id?: string | null; questions?: unknown; decline_reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; draft?: unknown | null; draft_at?: string | null; draft_job_id?: string | null; draft_state?: string | null; updated_by?: string | null };
export type ClientRequestsInput = { client_id?: string | null; guest_group_id?: string | null; contact_id?: string | null; title?: string; body?: string | null; due_on?: string | null; state?: string; ticket_id?: string | null; routed_scope_id?: string | null; questions?: unknown; decline_reason?: string | null };
export type ClientRequestMessages = { client_request_id?: string; side?: string; kind?: string; body?: string | null; author_member_id?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ClientRequestMessagesInput = { client_request_id?: string; side?: string; kind?: string; body?: string | null; author_member_id?: string };
export type Acceptances = { ticket_id?: string; artifact_version_id?: string | null; contact_id?: string; due_on?: string | null; message?: string | null; result?: string | null; comment?: string | null; decided_at?: string | null; reminded_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type AcceptancesInput = { ticket_id?: string; artifact_version_id?: string | null; contact_id?: string; due_on?: string | null; message?: string | null; result?: string | null; comment?: string | null; decided_at?: string | null; reminded_at?: string | null };
export type TenantMemberships = { auth_user_id?: string | null; member_id?: string; role?: string; status?: string; joined_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TenantMembershipsInput = { auth_user_id?: string | null; member_id?: string; role?: string; status?: string; joined_at?: string | null };
export type TermsVersions = { kind?: string; version?: string; url?: string; published_at?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TermsVersionsInput = { kind?: string; url?: string; published_at?: string };
export type TermsConsents = { member_id?: string; auth_user_id?: string | null; terms_version_id?: string; agreed_at?: string; ip?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TermsConsentsInput = { member_id?: string; auth_user_id?: string | null; terms_version_id?: string; agreed_at?: string; ip?: string | null };
export type Passkeys = { auth_user_id?: string; credential_id?: string; public_key?: string; name?: string; transports?: string; last_used_at?: string; revoked_at?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type PasskeysInput = { auth_user_id?: string; credential_id?: string; public_key?: string; name?: string; transports?: string; last_used_at?: string; revoked_at?: string };
export type Operations = { key?: string; name?: string; kind?: string; current_version?: number; id: string; tenant_id?: string; created_at?: string; updated_at?: string; check_state?: string; created_by?: string | null; deleted_at?: string | null; description?: string | null; updated_by?: string | null; version_label?: string | null };
export type OperationsInput = { key?: string; name?: string; kind?: string; current_version?: number };
export type TicketLinks = { from_ticket_id?: string; to_ticket_id?: string; kind?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketLinksInput = { from_ticket_id?: string; to_ticket_id?: string; kind?: string };
export type GuestGroups = { groups?: string[] };
export type GuestGroupsInput = { name?: string; name_key?: string | null; request_scope_id?: string };
export type GuestGroupMembers = { guest_group_id?: string; member_id?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type GuestGroupMembersInput = { guest_group_id?: string; member_id?: string };
export type TicketGuestShares = { shared?: string[]; choices?: string[]; can_change?: boolean };
export type TicketGuestSharesInput = { add?: string[] | null; remove?: string[] | null };
export type TicketHandovers = { ticket_id?: string; kind?: string; from_member_id?: string; to_member_id?: string | null; to_scope_id?: string | null; reason?: string | null; ask?: string | null; reply_due?: string | null; switch?: unknown; state?: string; decline_reason?: string | null; decided_at?: string | null; notify_managers?: boolean; reminded_at?: string | null; overdue_notified_at?: string | null; switch_applied?: unknown | null; answered_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketHandoversInput = { ticket_id?: string; kind?: string; from_member_id?: string; to_member_id?: string | null; to_scope_id?: string | null; reason?: string | null; ask?: string | null; reply_due?: string | null; switch?: unknown; state?: string; decline_reason?: string | null; decided_at?: string | null; notify_managers?: boolean; reminded_at?: string | null; overdue_notified_at?: string | null; switch_applied?: unknown | null; answered_by?: string | null };
export type SavedViews = { member_id?: string; name?: string; share?: string; scope_id?: string | null; filters?: unknown; columns?: unknown; density?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type SavedViewsInput = { member_id?: string; name?: string; share?: string; filters?: unknown; columns?: unknown; density?: string };
export type TicketImports = { uploaded_by?: string; scope_id?: string; source?: string; mapping?: unknown; rows?: number; errors?: unknown; state?: string; committed_at?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type TicketImportsInput = { uploaded_by?: string; source?: string; mapping?: unknown; rows?: number; errors?: unknown; state?: string; committed_at?: string | null };
export type LearningCandidates = { owner_member_id?: string; trigger?: string; proposed_as?: string; text?: string; evidence?: unknown; check_result?: unknown; decided_by?: string | null; state?: string; decided_at?: string | null; result_type?: string | null; result_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type LearningCandidatesInput = { owner_member_id?: string; trigger?: string; proposed_as?: string; text?: string; evidence?: unknown; check_result?: unknown; decided_by?: string | null; state?: string; decided_at?: string | null; result_type?: string | null; result_id?: string | null };
export type BridgePairingCodes = { member_id?: string; code_hash?: string; expires_at?: string; used_at?: string | null; used_session_id?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type BridgePairingCodesInput = { member_id?: string; code_hash?: string; expires_at?: string; used_at?: string | null; used_session_id?: string | null };
export type NotificationSettings = { workspace_id?: string; email_digest?: boolean; quiet_hours?: Record<string, unknown>; paused_until?: string | null; urgent_override?: string[]; events?: string[] };
export type NotificationSettingsInput = { member_id?: string; email_digest?: boolean; quiet_hours?: unknown; paused_until?: string | null; urgent_override?: unknown };
export type OpsPlanProposals = { plan_id?: string; from_version?: number | null; to_version?: number | null; changes?: unknown; existing_policy?: string; notice_days?: number | null; new_from?: string | null; reason?: string; proposed_by?: string; decided_by?: string | null; state?: string; decided_at?: string | null; return_reason?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; submitted_at?: string | null; updated_by?: string | null };
export type OpsPlanProposalsInput = { plan_id?: string; from_version?: number | null; to_version?: number | null; changes?: unknown; existing_policy?: string; notice_days?: number | null; new_from?: string | null; reason?: string; proposed_by?: string; decided_by?: string | null; state?: string; decided_at?: string | null; return_reason?: string | null };
export type ScopeMemberships = { member_id?: string; scope_id?: string; is_primary?: boolean; role?: string; since?: string; changed_by?: string | null; id: string; tenant_id?: string; created_at?: string; updated_at?: string; created_by?: string | null; deleted_at?: string | null; updated_by?: string | null };
export type ScopeMembershipsInput = { member_id?: string; is_primary?: boolean; role?: string; since?: string; changed_by?: string | null };
export type RoleBundleDefaults = { role?: string; target_kind_id?: string; ability_id?: string; scope_kind?: string; id: string; tenant_id?: string; created_at?: string; updated_at?: string };
export type RoleBundleDefaultsInput = { role?: string; target_kind_id?: string; ability_id?: string; scope_kind?: string };
export type StepUpInput = { password?: string; code?: string; passkey?: Record<string, unknown> };
export type PasskeyRenameInput = { name: string };
export type SignupInput = { email: string; name: string; company_name?: string; password: string };
export type SignupResendInput = Record<string, never>;
export type SignupVerifyInput = { token: string };
export type PasswordForgotInput = { email: string };
export type SignInInput = { email: string; password: string; invitation?: string | null };
export type SignInCodeInput = { pending: string; code?: string | null; backup_code?: string | null; invitation?: string | null };
export type SignOutInput = Record<string, never>;
export type AdminRecoveryInput = { pending: string };
export type TwoFactorStartInput = { password?: string | null };
export type TwoFactorConfirmInput = { code: string };
export type PasswordChangeInput = { current_password: string; new_password: string };
export type PasswordSetInput = { new_password: string };
export type PasswordResetInput = { token: string; new_password: string };
export type TermsConsentInput = { agree: boolean; terms_version_id: string; privacy_version_id: string };
export type PairingCodeInput = Record<string, never>;
export type BridgeClaimInput = { code: string; device_label?: string; machine_id?: string | null };
export type BridgeHeartbeatInput = { health?: unknown; protocol?: unknown; version?: string };
export type TicketCreateInput = { scope_id: string; kind_id: string; title: string; assignee_member_id: string; due_on: string; start_on?: string; priority?: string; priority_reason?: string | null; parent_ticket_id?: string; estimate_minutes?: unknown | null; notify_member_ids?: string[]; draft_id?: string; source_draft_id?: string; body?: Record<string, unknown>; fields?: Record<string, unknown>; specs?: string[]; links?: string[]; duplicate_of?: string; copy?: string[]; milestone_id?: string | null; stage_id?: string };
export type TicketDraftInput = { draft_id: string; body?: Record<string, unknown>; discard?: boolean };
export type DismissSetupTasksInput = { key?: string };
export type TicketDelegateInput = { no_spec_reason?: string };
export type BridgeTakeInput = { wait_sec?: number; protocol?: number; idle?: boolean };
export type BridgeProgressInput = { seq?: number; kind: string; text?: string; agent_session_id?: string; model?: string; tool?: unknown; usage?: unknown; todos?: unknown; windows?: unknown; blocked?: unknown };
export type BridgeFinishInput = { state: string; result?: string; reason?: string; agent_session_id?: string };
export type BridgeToolInput = { input?: unknown };
export type ApprovalApproveInput = Record<string, never>;
export type ApprovalReturnInput = { note: string; next_actor?: string | null };
export type InvitationAcceptInput = { name?: string | null; password?: string | null; email?: string | null };
export type TicketCompleteInput = { conditions_confirmed: boolean };
export type InvitationResendInput = Record<string, never>;
export type CredentialCreateInput = { layer: string; kind: string; name: string; description?: string | null; login?: string; password?: string; value?: string; two_factor?: string; totp_secret?: string; destinations: string[]; expires_on?: string | null };
export type CredentialUpdateInput = { login?: string; password?: string; value?: string; two_factor?: string; totp_secret?: string; destinations?: string[]; expires_on?: string | null; description?: string | null; reason?: string };
export type CredentialResolveInput = { job_id: string; credential_id: string; destination: string; executor_key: string };
export type CredentialLoginCheckInput = Record<string, never>;
export type CredentialLoginAnswerInput = { request_ref: string; code?: string; approved?: boolean };
export type CredentialCheckReportInput = { job_id: string; state: string; detail?: string; request_ref?: string; ask_kind?: string; text?: string };
export type DeviceBrowserInput = { browser: string };
export type DeviceBrowserCheckInput = Record<string, never>;
export type BridgeBrowserInput = { browser: string };
export type TicketTimelineSeenInput = { seen_at?: string | null };
export type TicketMessageInput = { body: string; mention_member_ids?: string[]; notify_member_ids?: string[]; quote_of_id?: string | null; stage_key?: string; stage_id?: string; hold_reason?: string; resume_condition?: string };
export type TicketMessageEditInput = { body: string; mention_member_ids?: string[] };
export type TicketMessageStarInput = Record<string, never>;
export type TicketUpdateInput = { stage_id?: string; stage_key?: string; actual_minutes?: number | null; hold_reason?: string; resume_condition?: string; priority?: string; priority_reason?: string; parent_ticket_id?: string | null; fields?: Record<string, unknown>; estimate_minutes?: number | null; due_on?: string | null; start_on?: string | null; due_reason?: string; expected_due_on?: string | null; expected_start_on?: string | null; kind_id?: string; scope_id?: string; milestone_id?: string | null; title?: string; with_children?: boolean };
export type TicketDecisionInput = { text: string; reason?: string | null; decided_by_member_id?: string | null; decided_note?: string | null; source_message_id?: string | null; promoted_to?: string | null };
export type TicketDecisionUpdateInput = { action: string; text?: string | null; reason?: string | null };
export type TicketHandoverCreateInput = { kind: string; to_member_id?: string | null; to_scope_id?: string | null; reason: string; ask?: string | null; reply_due?: string | null; switch?: Record<string, unknown> | null; notify_managers?: boolean | null; replaces?: string | null };
export type TicketHandoverAnswerInput = { decision: string; decline_reason?: string | null; switch?: Record<string, unknown> | null };
export type HandoverWithdrawInput = Record<string, never>;
export type HandoverRemindInput = Record<string, never>;
export type TicketHandoverClaimInput = { member_id: string };
export type InvitationsCreateInput = { emails: string[]; scope_id?: string | null; role_key: string; message?: string | null; guest_group_id?: string | null };
export type InvitationLinkCreateInput = { scope_id: string; role_key: string };
export type InvitationJoinConfirmInput = { token: string };
export type TicketBodyInput = { version: number; doc: Record<string, unknown> };
export type BodyRestoreInput = { current_version: number };
export type TestSpecCreateInput = { title: string };
export type TestSpecUpdateInput = { version: number; checked?: boolean; title?: string };
export type TicketLinkInput = { other_ticket_id: string; kind: string };
export type NotificationReadInput = { read: boolean };
export type NotificationReadAllInput = Record<string, never>;
export type SavedViewInput = { name: string; share?: string; scope_id?: string | null; filters?: Record<string, unknown>; columns?: string[]; density?: string };
export type SavedViewUpdateInput = { name?: string; share?: string; scope_id?: string | null; filters?: Record<string, unknown>; columns?: string[]; density?: string };
export type ActionRunTakeoverInput = Record<string, never>;
export type TicketRestoreInput = Record<string, never>;
export type ItemRestoreInput = { from: number; to: number };
export type KnowledgeFolderCreateInput = { shelf: string; group_id?: string | null; parent_folder_id?: string | null; name: string };
export type KnowledgeFolderUpdateInput = { name?: string; parent_folder_id?: string | null; position?: number };
export type KnowledgePageCreateInput = { shelf: string; group_id?: string | null; folder_id?: string | null; title: string; desc?: string };
export type KnowledgeDraftInput = { title?: string; desc?: string; doc?: Record<string, unknown> };
export type KnowledgePublishInput = Record<string, never>;
export type KnowledgePageMoveInput = { folder_id?: string | null; position?: number };
export type KnowledgeMustInput = { must: boolean };
export type KnowledgeSimilarInput = { title: string; desc?: string; text?: string; exclude_page_id?: string };
export type KnowledgeCopyInput = { folder_id?: string | null };
export type KnowledgeRaiseInput = { group_id?: string | null; folder_id?: string | null; message?: string | null };
export type KnowledgeDismissInput = Record<string, never>;
export type KnowledgeApproveInput = Record<string, never>;
export type KnowledgeDeclineInput = { reason: string };
export type KnowledgeShareSetInput = { page_id?: string | null; folder_id?: string | null; group_ids: string[]; message?: string | null };
export type TicketKindCreateInput = { name: string; color_key: string; body_template?: Record<string, unknown> | null };
export type TicketKindUpdateInput = { name?: string; color_key?: string; body_template?: Record<string, unknown> | null };
export type TicketKindOrderInput = { kind_ids: string[] };
export type TicketStageCreateInput = { name: string; color_key: string };
export type TicketStageUpdateInput = { name?: string; color_key?: string };
export type TicketStageOrderInput = { stage_ids: string[] };
export type TicketFieldCreateInput = { name: string; field_type: string; kind_ids: string[]; required?: boolean; description?: string | null; options?: string[] };
export type TicketFieldUpdateInput = { name?: string; field_type?: string; required?: boolean; description?: string | null; options?: string[]; kind_ids?: string[] };
export type TicketFieldOrderInput = { field_ids: string[] };
export type ActionRunStopInput = Record<string, never>;
export type ApprovalStopInput = Record<string, never>;
export type ApprovalWithdrawInput = Record<string, never>;
export type ApprovalEditInput = { text: string; version: number };
export type DryRunInput = Record<string, never>;
export type ConversationSay = { text: string };
export type ConversationStopInput = Record<string, never>;
export type ConversationEntriesInput = { entries: string[] };
export type BridgeBrowserStateInput = { browser: string; state: string };
export type TicketAgentMessageInput = { text: string };
export type BulkApprovalPreviewInput = { approval_ids?: string[] | null };
export type BulkApproveInput = { approval_ids: string[] };
export type DraftConversationStartInput = Record<string, never>;
export type DraftMessageInput = { text: string; draft: Record<string, unknown>; edited?: string[] | null };
export type ConversationAdoptInput = { ticket_id: string };
export type ScopeCreateInput = { name: string; ticket_prefix: string; parent_id?: string; layer_id?: string; color?: string; manager_member_ids?: string[]; member_ids?: string[] };
export type LayerCreateInput = { label: string; order_no?: number };
export type LayerUpdateInput = { label?: string; order_no?: number };
export type ScopeUpdateInput = { name?: string; color?: string; position?: number; manager_member_ids?: string[] };
export type MemberRoleInput = { role_key: string; scope_id?: string };
export type MemberGroupsInput = { primary_scope_id?: string; add_scope_ids?: string[]; remove_scope_ids?: string[]; role_key?: string };
export type MemberSuspendInput = Record<string, never>;
export type MemberResumeInput = Record<string, never>;
export type WorkspaceUpdateInput = { name: string };
export type WorkspaceLogoInput = Record<string, never>;
export type WorkspacePermissionsInput = { billing?: string; delete_workspace?: string };
export type WorkspaceDeletionInput = { confirm_name: string };
export type MeUpdateInput = { name?: string; call_name?: string | null; language?: string | null; theme?: string | null; week_start?: number | null; timezone?: string | null };
export type AvatarUploadInput = Record<string, never>;
export type EmailChangeInput = { email: string };
export type EmailChangeVerifyInput = { token: string };
export type MySessionsRevokeInput = Record<string, never>;
export type NotificationSettingsUpdateInput = { workspace_id?: string | null; email_digest?: boolean | null; quiet_hours?: Record<string, unknown> | null; pause?: string | null; urgent_override?: string[] | null; events?: string[] | null };
export type NotificationSettingsCopyInput = { from_workspace_id: string; to_workspace_ids: string[] };
export type MemberRemoveInput = { transfer_to_member_id?: string; transfers?: string[] };
export type WorkspaceSwitchInput = Record<string, never>;
export type GuestGroupInput = { name: string; request_scope_id: string };
export type PortalTicketMessageInput = { body: string };
export type ClientRequestRouteInput = { route_id: string };
export type ClientRequestReplyInput = { body: string };
export type ClientRequestAcceptInput = { title?: string; body?: string | null; assignee_member_id: string; due_on: string; scope_id: string; kind_id?: string | null; guest_group_ids?: string[] | null };
export type ClientRequestDeclineInput = { reason: string };
export type ClientRequestDraftInput = Record<string, never>;
export type ClientRequestDraftResultInput = { draft?: Record<string, unknown> | null; failed?: string | null };
export type PortalRequestCreateInput = { body: string; due_on?: string | null; attachment_ids?: string[] | null };
export type PortalRequestMessageInput = { body: string };
export type PortalAttachmentInput = { name: string; content_type: string; data: string };
export type PortalQuestionsInput = { body: string };
export type GuestGroupRenameInput = { name: string };
export type OpsSetupInput = { token: string; name?: string };
export type InquiryCreateInput = { topic: string; title: string; body: string; attachment_ids?: string[]; context?: Record<string, unknown> };
export type InquiryMessageInput = { body: string; attachment_ids?: string[] };
export type InquiryResolveInput = Record<string, never>;
export type InquiryAttachmentInput = { name: string; content_type: string; size: number };
export type OpsInquiryUpdateInput = { take?: boolean; release?: boolean; state?: string; later_until?: string | null };
export type OpsInquiryReplyInput = { body: string };
export type OpsInquiryNoteInput = { body: string };
export type OpsMemberAddInput = { email: string; caps: string[] };
export type PlanProposalCreateInput = { plan_key: string; price_monthly: number; member_limit: number; trial_days?: number; existing_policy: string; notice_days?: number; new_from?: string | null; reason: string };
export type PlanProposalUpdateInput = { price_monthly?: number; member_limit?: number; trial_days?: number; existing_policy?: string; notice_days?: number; new_from?: string | null; reason?: string };
export type PlanProposalDecideInput = { notice_body: string };
export type PlanProposalReturnInput = { reason: string };
export type KindTemplateUpdateApplyInput = { choice: string };
export type OpsPwnedAckInput = Record<string, never>;
export type OpsWorkspaceStopInput = { reason_key: string; mode: string; stop_on?: string; note?: string; admin_notice?: string };
export type NoticeReadInput = Record<string, never>;
export type OpsNoticePublishInput = Record<string, never>;
export type IncidentUpdateInput = { state: string; body: string };
export type WorkspaceNoticeInput = { title: string; body: string; placements: string[]; admins_only?: boolean };
export type BillingContactInput = { company: string; attn: string; email: string };
export type PlanChangeInput = { plan_key: string };
export type OpsInvoiceIssueInput = { month: string; dry_run?: boolean };
export type PaymentRecordInput = { amount: number; paid_on: string; payer_name?: string; reverses_payment_id?: string };
export type OpsPlanChangeInput = { plan_key: string; inquiry_id: string };
export type OpsVerificationResendInput = Record<string, never>;
export type OpsPeekOpenInput = { reason: string; minutes: number; inquiry_id?: string };
export type OpsWorkspaceResumeInput = { note?: string };
export type OpsMemberCapsInput = { caps: string[] };
export type OpsTemplateReleaseInput = { items: string[]; change_reason: string; dry_run?: boolean };
export type OpsNoticeCreateInput = { kind: string; title: string; body: string; audience_mode: string; audience_plans?: string[]; audience_workspace_ids?: string[]; placements: string[]; publish_at?: string | null; maintenance_from?: string | null; maintenance_to?: string | null; impact?: string | null };
export type OpsNoticeUpdateInput = { kind?: string; title?: string; body?: string; audience_mode?: string; audience_plans?: string[]; audience_workspace_ids?: string[]; placements?: string[]; publish_at?: string | null; maintenance_from?: string | null; maintenance_to?: string | null; impact?: string | null };
export type OpsInvoiceTemplateInput = { company: string; address: string; reg_no: string; contact: string; payee: string; note?: string; version: number };
export type OpsPwnedPendingAckInput = Record<string, never>;
export type TicketPriorityCreateInput = { name: string; color_key: string; dir: string; reason_required?: boolean };
export type TicketPriorityUpdateInput = { name?: string; color_key?: string; dir?: string; reason_required?: boolean };
export type TicketPriorityOrderInput = { priority_ids: string[] };
export type TicketMilestoneCreateInput = { name: string; due_on: string; description?: string | null };
export type TicketMilestoneUpdateInput = { name?: string; due_on?: string; description?: string | null };
export type TicketMilestoneOrderInput = { milestone_ids: string[] };
export type ScopeOverview = { by_stage?: string[]; milestones?: string[]; recent?: string[]; total?: number };
export type TicketKindChangePreview = { added_sections?: string[]; removed_sections?: string[]; moved_to_body?: string[]; checks_reset?: boolean };
export type TicketDeletePreview = { children?: number; descendants?: number; attachments?: number; artifacts?: number; pending_approvals?: number; links?: number; running_runs?: number; descendant_pending_approvals?: number; descendant_running_runs?: number; restorable_until?: string };
export type SearchHit = { kind?: string; id?: string; title?: string; snippet?: string; url?: string };
export type TimelineItem = { id?: string; kind?: string; at?: string; actor?: Record<string, unknown> | null; message?: Record<string, unknown> | null; changes?: string[] | null; run?: Record<string, unknown> | null; deleted?: Record<string, unknown> | null };
export type TestSpecLint = { missing?: string[]; warnings?: string[] };
export type TicketCompletion = { ticket?: Record<string, unknown>; unchecked?: Record<string, unknown> };
export type BulkResult = { updated?: string[]; skipped?: string[] };
export type ApprovalQueueItem = { kind?: string; id?: string; ticket_id?: string | null; ticket_number?: string; title?: string; from_member_id?: string; from_name?: string; check_summary?: string; due_on?: string | null; decide_inline?: boolean; irreversible?: boolean; primary_action?: string; secondary_action?: string; note?: string | null; created_at?: string; handover_kind?: string | null; reply_due?: string | null; carry_children?: number | null; to_scope_name?: string | null; ticket_scope_name?: string | null };
export type ApprovalDetail = { approval?: Record<string, unknown>; ticket?: Record<string, unknown>; operation?: Record<string, unknown>; message_text?: string; artifact_version?: Record<string, unknown>; checks?: string[]; check_summary?: string; cautions?: string[]; irreversible?: boolean; can_decide?: boolean; chain?: string[] };
export type CloneNow = { pc?: Record<string, unknown>; current?: Record<string, unknown> | null; next?: string[]; waiting_approvals?: number; stopped?: number };
export type CloneGrowth = { assigned?: number; pass_rate?: number | null; pass_rate_last_week?: number | null; work_seconds?: number };
export type CloneActivity = { id?: string; at?: string; kind?: string; ticket_id?: string; ticket_number?: string; title?: string; result?: string; detail?: Record<string, unknown> };
export type SignupCreated = { email?: string; sent?: boolean; mail_error?: string | null; mail_error_kind?: string | null; expires_at?: string; signup_token?: string };
export type SignupResent = { email?: string | null; sent?: boolean; mail_error?: string | null; mail_error_kind?: string | null; pending?: boolean; registered?: boolean; expired?: boolean };
export type SignupStatus = { state?: string; email?: string | null; expires_at?: string | null };
export type SignupVerified = { email?: string; token?: string | null; signed_in?: boolean; terms_pending?: boolean };
export type PasswordForgotAccepted = { accepted?: boolean };
export type SignInResult = { token?: string | null; two_factor?: boolean; pending?: string | null };
export type SignInCodeResult = { token?: string; backup_codes_left?: number };
export type SignedOut = { signed_out?: boolean };
export type AdminRecoveryResult = { result?: string };
export type PasswordResetDone = { reset?: boolean };
export type CurrentTerms = { id?: string; kind?: string; version?: string; url?: string; published_at?: string };
export type TermsConsented = { consented?: boolean };
export type ConversationCreated = { id?: string; conversation_id?: string };
export type ConversationUpdated = { id?: string; ok?: boolean };
export type MySecurity = { passkeys?: string[]; has_password?: boolean; two_factor?: boolean; two_factor_required?: boolean; backup_codes_left?: number | null; mfa_pending?: boolean };
export type TwoFactorSetup = { otpauth_uri?: string; secret?: string };
export type TwoFactorEnabled = { backup_codes?: string[]; token?: string | null };
export type BackupCodes = { codes?: string[] };
export type StepUp = { step_up_at?: string; valid_until?: string };
export type PasswordChanged = { revoked?: number };
export type PasswordSet = { ok?: boolean };
export type Me = { member?: Record<string, unknown>; workspaces?: string[]; workspace_name?: string | null };
export type MyUsage = { five_hour?: Record<string, unknown>; month?: Record<string, unknown>; by_workspace?: string[]; notify_at_percent?: number; on_exhausted?: string };
export type SetupTask = { key?: string; label?: string; desc?: string; done?: boolean; href?: string | null; available?: boolean; optional?: boolean; skipped?: boolean };
export type SetupTasksDismissed = { dismissed?: boolean; skipped?: string[] };
export type PairingCode = { code?: string; expires_at?: string };
export type BridgeRelease = { released?: boolean; version?: string; released_at?: string; update?: Record<string, unknown> | null };
export type BridgeClaim = { device_token?: string; device_id?: string; member_id?: string; device_label?: string };
export type BridgeReleaseLink = { url?: string; expires_at?: string };
export type BridgeHeartbeat = { ok?: boolean; browser?: string | null; outdated?: boolean; device_id?: string };
export type BridgeDevice = { id?: string; device_label?: string | null; state?: string; last_seen_at?: string | null; connected_at?: string; version?: string | null; health?: string[]; health_at?: string | null; browser?: string; revoke_reason?: string | null };
export type TicketDetail = { ticket?: Record<string, unknown>; kind?: Record<string, unknown> | null; stage?: Record<string, unknown> | null; assignee?: Record<string, unknown> | null; can?: Record<string, unknown>; approval?: Record<string, unknown> | null; completed?: Record<string, unknown> | null; time?: Record<string, unknown>; hold?: Record<string, unknown> | null; guest_share?: Record<string, unknown>; handover?: Record<string, unknown> | null; handover_kinds?: string[]; body?: Record<string, unknown>; fields?: string[]; spec_count?: number; spec_unchecked?: number; no_spec_reason?: string | null; parent?: Record<string, unknown> | null; child_count?: number; link_count?: number; results?: Record<string, unknown>; milestone?: Record<string, unknown> | null };
export type TicketKindChoice = { id?: string; name?: string; color?: string | null; position?: number; is_builtin?: boolean; body_template?: Record<string, unknown> | null; fields?: string[]; color_key?: string | null };
export type TicketDraft = { draft_id?: string; body?: Record<string, unknown> | null; saved_at?: string | null };
export type BridgeJob = { job?: Record<string, unknown> | null; forbidden_domains?: string[]; next_ms?: number; outdated?: boolean };
export type JobControl = { stop?: boolean; reason?: string | null; steers?: string[] };
export type TicketDelegation = { run_id?: string; job_id?: string; status?: string; pc?: string };
export type ApprovalDecided = { id?: string; decision?: string | null; decided_at?: string | null; status_id?: string | null; ticket_id?: string | null; run_id?: string | null; pc?: string };
export type BridgeFinish = { ok?: boolean; outcome?: string };
export type BridgeToolResult = { result?: Record<string, unknown> | null };
export type ActionRunView = { id?: string; ticket_id?: string; phase?: string; status?: string; by?: Record<string, unknown>; pc?: string; silent?: boolean; last_event_at?: string | null; progress?: string | null; stopped_reason?: string | null; return_reason?: string | null; started_at?: string | null; finished_at?: string | null; taken_over_at?: string | null; sweep_failed_at?: string | null; reason_kind?: string | null; checks?: Record<string, unknown> };
export type ResolvedCredential = { credential_id?: string; kind?: string; name?: string; destinations?: string[]; two_factor?: string; expires_at?: string | null; server_key?: string; iv?: string; tag?: string; ciphertext_for_executor?: string };
export type PlanProposalImpact = { customers?: number; stopped?: number; monthly_revenue_diff?: number; immediate?: boolean; existing_from?: string | null; new_from?: string | null; by_workspace?: string[] };
export type WorkspaceMembers = { groups?: string[]; invitations?: string[]; alerts?: string[]; count?: number };
export type InvitationLink = { url?: string; expires_at?: string };
export type PlanChoice = { plan_key?: string; name?: string | null; price_monthly?: number | null; member_limit?: number | null; current?: boolean; can_choose?: boolean; reason?: string | null; effective_from?: string; summary?: string; recommended?: boolean; upgrade?: Record<string, unknown> | null; upcoming?: Record<string, unknown> | null };
export type Billing = { terms?: string; payee?: Record<string, unknown>; contact?: Record<string, unknown>; invoices?: string[]; overdue?: Record<string, unknown> | null; free?: boolean; can_edit_contact?: boolean };
export type SignedUrl = { url?: string; expires_at?: string };
export type ClientRequestDetail = { request?: Record<string, unknown>; messages?: string[]; routes?: string[]; can_act?: boolean; pc_connected?: boolean; ticket_draft?: Record<string, unknown> | null; questions?: string[]; reply_draft?: string | null; route_suggestion?: Record<string, unknown> | null };
export type PortalHome = { group_name?: string; tenant_name?: string; request_scope_name?: string | null; me?: Record<string, unknown>; first_visit?: boolean; inviter_name?: string | null; requests?: string[]; tickets?: string[] };
export type PortalQuestions = { available?: boolean; questions?: string[] };
export type PortalRequest = { request?: Record<string, unknown>; messages?: string[]; can_write?: boolean };
export type PortalTicket = { ticket?: Record<string, unknown>; messages?: string[] };
export type KnowledgeTree = { company_name?: string; company_nodes?: string[]; groups?: string[]; my_nodes?: string[]; can_write?: Record<string, unknown>; admin_counts?: Record<string, unknown> | null; truncated?: boolean };
export type KnowledgePageDetail = { id?: string; title?: string; desc?: string; state?: string; must?: boolean; must_blocked?: string | null; place?: Record<string, unknown>; acts?: string[]; body?: Record<string, unknown> | null; draft?: Record<string, unknown> | null; request?: Record<string, unknown> | null; copied_from?: Record<string, unknown> | null; shared_from?: Record<string, unknown> | null; raise_to?: Record<string, unknown> | null; foot?: Record<string, unknown> };
export type OpsWorkspaceRow = { id?: string; name?: string; admin_name?: string; plan_name?: string | null; members?: Record<string, unknown>; pc?: Record<string, unknown> | null; runs_month?: number | null; attention?: string[]; billing_state?: string | null; state?: string; state_since?: string };
export type OpsWorkspace = { id?: string; name?: string; plan_name?: string | null; state?: string; stop?: Record<string, unknown> | null; admin?: Record<string, unknown>; members?: Record<string, unknown>; inquiries?: Record<string, unknown>; pc?: Record<string, unknown> | null; runs_month?: Record<string, unknown>; stuck_runs?: Record<string, unknown>; files?: Record<string, unknown>; recent?: string[]; peek?: Record<string, unknown> | null };
export type OpsWorkspaceMember = { member_id?: string; name?: string; email?: string | null; role_label?: string; last_seen_at?: string | null; pc?: string; login_methods?: string[]; verified?: boolean };
export type OpsWorkspaceBilling = { plan?: Record<string, unknown>; members?: Record<string, unknown>; payment_terms?: string; invoices?: string[] };
export type Shell = { member?: Record<string, unknown>; approvals_waiting?: number; notifications_unread?: number; groups?: string[]; pc?: Record<string, unknown>; setup_left?: number; banner?: Record<string, unknown>; workspace?: Record<string, unknown>; saved_views?: string[] | null; service_status?: Record<string, unknown> | null };
export type OpsShell = { operator?: Record<string, unknown>; inbox?: Record<string, unknown>; invoices?: Record<string, unknown> | null; workspaces?: Record<string, unknown>; runs_month?: Record<string, unknown>; pwned?: Record<string, unknown> };
export type OpsInquiryDetail = { id?: string; title?: string | null; topic?: string; state?: string; workspace?: Record<string, unknown>; asker?: Record<string, unknown>; owner?: Record<string, unknown> | null; later_until?: string | null; created_at?: string; last_message_at?: string | null; messages?: string[]; context?: Record<string, unknown>; workspace_status?: Record<string, unknown> };
export type OpsNoticeDetail = { id?: string; kind?: string; title?: string | null; audience?: Record<string, unknown>; state?: string; placements?: string[]; publish_at?: string | null; published_at?: string | null; author_name?: string | null; incident_state?: string | null; admins_only?: boolean; body?: string | null; maintenance?: Record<string, unknown> | null; impact?: string | null; updates?: string[]; reach?: Record<string, unknown> };
export type PublicServiceStatus = { incidents?: string[]; maintenance?: Record<string, unknown> | null };
export type InvitationPreview = { state?: string; workspace_name?: string; inviter_name?: string | null; group_name?: string | null; role?: string; message?: string | null; email?: string | null; expires_at?: string; account_exists?: boolean; signed_in?: Record<string, unknown> | null };
export type InvitationAccepted = { token?: string; workspace_id?: string; next?: string; state?: string | null; email?: string | null };
export type ServiceStatus = { components?: string[]; bands?: string[]; maintenance_now?: Record<string, unknown> | null };
export type InvitationResendResult = { result?: string };
export type Credential = { id?: string; name?: string; description?: string | null; layer?: string; kind?: string; two_factor?: string; destinations?: string[]; expires_on?: string | null; use_count?: number; last_used_at?: string | null; login_check?: Record<string, unknown>; can_edit?: boolean; created_at?: string; updated_at?: string };
export type CredentialDeleted = { id?: string };
export type CredentialLoginCheck = { state?: string; job_id?: string | null };
export type CredentialLoginAnswer = { accepted?: boolean };
export type CredentialCheckReport = { accepted?: boolean; code?: string | null };
export type RevokedDevice = { id?: string; device_label?: string | null; revoked_at?: string | null; revoke_reason?: string };
export type DeviceBrowser = { id?: string; browser?: string };
export type DeviceBrowserCheck = { job_id?: string };
export type BridgeBrowser = { browser?: string };
export type TicketTimelineSeen = { ticket_id?: string; seen_at?: string };
export type TicketMessageStar = { id?: string; stars?: number; starred?: boolean };
export type TicketUpdated = { ticket?: Record<string, unknown>; stage?: Record<string, unknown> | null; changed?: boolean; message_id?: string | null };
export type TicketDecision = { id?: string; ticket_id?: string; text?: string; reason?: string | null; decided_by?: Record<string, unknown> | null; decided_by_ai?: Record<string, unknown> | null; decided_note?: string | null; decided_at?: string; source?: Record<string, unknown> | null; revises_id?: string | null; superseded_by_id?: string | null; cancelled?: Record<string, unknown> | null; promoted_to?: string };
export type TicketDecisionCreated = { decision?: Record<string, unknown>; message_id?: string };
export type TicketDecisionChange = { decision?: Record<string, unknown>; previous?: Record<string, unknown> | null; message_id?: string };
export type HandoverPreview = { kinds?: string[]; blocked?: string | null; waiting?: Record<string, unknown> | null; default_reply_due?: string; rules?: string[]; children?: Record<string, unknown>; links?: Record<string, unknown>; group?: Record<string, unknown>; candidates?: string[]; groups?: string[] };
export type HandoverRule = { id?: string; target?: string; axis_id?: string | null; axis_name?: string | null; mode?: string };
export type TicketHandoverCreated = { id?: string; ticket_id?: string; kind?: string; state?: string; from?: Record<string, unknown>; to?: Record<string, unknown> | null; to_scope?: Record<string, unknown> | null; reason?: string | null; ask?: string | null; reply_due?: string | null; switch?: Record<string, unknown>; switch_applied?: Record<string, unknown> | null; notify_managers?: boolean; decline_reason?: string | null; decided_at?: string | null; created_at?: string };
export type TicketHandoverAnswered = { id?: string; ticket_id?: string; kind?: string; state?: string; from?: Record<string, unknown>; to?: Record<string, unknown> | null; to_scope?: Record<string, unknown> | null; reason?: string | null; ask?: string | null; reply_due?: string | null; switch?: Record<string, unknown>; switch_applied?: Record<string, unknown> | null; notify_managers?: boolean; decline_reason?: string | null; decided_at?: string | null; created_at?: string };
export type TicketHandover = { id?: string; kind?: string; state?: string; from?: Record<string, unknown>; to?: Record<string, unknown> | null; to_scope?: Record<string, unknown> | null; ticket_scope?: Record<string, unknown>; reason?: string | null; ask?: string | null; reply_due?: string | null; overdue?: boolean; switch?: Record<string, unknown>; decline_reason?: string | null; decided_at?: string | null; reminded_at?: string | null; created_at?: string; can?: Record<string, unknown> };
export type HandoverWithdrawn = { id?: string; state?: string; decided_at?: string };
export type HandoverReminded = { id?: string; reminded_at?: string };
export type TicketHandoverClaimed = { id?: string; state?: string; ticket_id?: string; assignee_member_id?: string };
export type InvitationsSent = { invitations?: string[] };
export type InvitationJoinConfirmed = { token?: string; workspace_id?: string; next?: string };
export type BodySaved = { version?: number; changed?: boolean; edited_at?: string };
export type TicketVersionsView = { versions?: string[]; from?: Record<string, unknown> | null; to?: Record<string, unknown> | null };
export type BodyRestored = { version?: number; changed?: boolean; edited_at?: string };
export type TicketItemChangesView = { points?: string[]; from?: number | null; to?: number; diff?: string[] };
export type TestSpecItem = { id?: string; title?: string; checked?: boolean; position?: number; source?: string; version?: number; source_page?: Record<string, unknown> | null };
export type TicketLink = { id?: string; kind?: string; side?: string | null; other?: Record<string, unknown>; can_remove?: boolean; created_at?: string };
export type TicketLinkDeleted = { id?: string };
export type Notification = { id?: string; kind?: string; tag?: string; href?: string | null; ticket_id?: string | null; number?: string | null; title?: string | null; actor?: Record<string, unknown> | null; params?: Record<string, unknown>; read?: boolean; read_at?: string | null; created_at?: string };
export type NotificationsRead = { read?: number };
export type SavedView = { id?: string; name?: string; share?: string; scope_id?: string | null; filters?: Record<string, unknown>; columns?: string[]; density?: string; member_id?: string; member_name?: string; mine?: boolean; can_edit?: boolean; created_at?: string; updated_at?: string };
export type SavedViewDeleted = { id?: string };
export type TicketDeleted = { id?: string; deleted_count?: number; withdrawn_approvals?: number; stopped_runs?: number; restorable_until?: string };
export type TicketRestored = { id?: string; restored_count?: number };
export type TicketField = { id?: string; name?: string; field_type?: string; required?: boolean; description?: string | null; options?: string[]; position?: number };
export type ItemRestored = { changed?: boolean; restored?: string[]; skipped?: string[] };
export type KnowledgeVersionItem = { version?: number; published_at?: string | null; by_name?: string | null };
export type KnowledgeVersion = { version?: number; published_at?: string | null; by_name?: string | null; body?: Record<string, unknown> };
export type KnowledgeFolder = { id?: string; name?: string; shelf?: string; group_id?: string | null; parent_folder_id?: string | null; position?: number };
export type KnowledgeFolderDeleted = { id?: string };
export type KnowledgePageStub = { id?: string; title?: string; desc?: string; state?: string; must?: boolean; place?: Record<string, unknown> };
export type KnowledgeDraftSaved = { saved_at?: string; title?: string; desc?: string };
export type KnowledgeDraftDiscarded = { id?: string; page_deleted?: boolean };
export type KnowledgePublished = { id?: string; version?: number; published_at?: string | null };
export type KnowledgePageDeleted = { id?: string };
export type KnowledgeMustSet = { id?: string; must?: boolean; used?: number; limit?: number };
export type KnowledgeSimilar = { pages?: string[] };
export type KnowledgeRequest = { id?: string; kind?: string; state?: string; page_id?: string | null; to_name?: string; at?: string };
export type KnowledgeRequestEnded = { id?: string; state?: string };
export type KnowledgeApproval = { id?: string; kind?: string; from_name?: string; from_shelf_name?: string; to_shelf_name?: string; title?: string; desc?: string; message?: string | null; requested_at?: string; similar?: Record<string, unknown> | null; body?: Record<string, unknown> | null };
export type KnowledgeRequestDecided = { id?: string; kind?: string; state?: string; page_id?: string | null; folder_id?: string | null };
export type KnowledgeShareChoice = { target?: Record<string, unknown>; from_group_name?: string; groups?: string[] };
export type KnowledgeReview = { unused?: string[]; conflicts?: string[]; broken?: string[] };
export type TicketKindSetting = { id?: string; name?: string; color_key?: string | null; position?: number; is_builtin?: boolean; body_template?: Record<string, unknown> | null };
export type TicketKindDeleted = { id?: string };
export type TicketStageSetting = { id?: string; key?: string | null; name?: string; color_key?: string; position?: number; lock?: string | null };
export type TicketStageDeleted = { id?: string };
export type TicketFieldSetting = { id?: string; name?: string; field_type?: string; required?: boolean; description?: string | null; options?: string[]; position?: number; kind_ids?: string[]; all_kinds?: boolean; value_count?: number };
export type TicketFieldDeleted = { id?: string };
export type ActionRunStopped = { id?: string; ticket_id?: string; phase?: string; status?: string; stopped_reason?: string | null; stopped_at?: string | null };
export type ApprovalStopped = { id?: string; decision?: string | null; decided_at?: string | null; status_id?: string | null; ticket_id?: string | null };
export type ApprovalWithdrawn = { id?: string; withdrawn_at?: string; ticket_id?: string; approval_id?: string };
export type ApprovalEdited = { id?: string; ticket_id?: string; version?: number; edited_at?: string };
export type DryRunStarted = { run_id?: string; job_id?: string; status?: string; pc?: string };
export type ApprovalHistoryItem = { id?: string; ticket_id?: string | null; ticket_number?: string; title?: string; decision?: string | null; decided_at?: string | null; reason?: string | null; next_actor?: string | null; withdrawn_at?: string | null; run_status?: string | null; can_withdraw?: boolean };
export type MyClone = { name?: string; full_name?: string; since?: string; pc?: Record<string, unknown> };
export type ConversationView = { conversation?: Record<string, unknown>; messages?: string[]; has_more?: boolean; running_job_id?: string | null; work?: Record<string, unknown> | null; stopped?: Record<string, unknown> | null };
export type ConversationRow = { id?: string; title?: string; updated_at?: string; last_text?: string | null };
export type MessageView = { id?: string; who?: string; text?: string; at?: string; job_id?: string | null; passed?: string[]; proposal?: Record<string, unknown> | null; took?: Record<string, unknown> | null };
export type ConversationSaid = { id?: string; conversation_id?: string; job_id?: string };
export type ConversationStopped = { state?: string };
export type ConversationEntriesMirrored = { inserted?: number };
export type MirrorTarget = { conversation_id?: string; agent_session_id?: string; job_id?: string };
export type BridgeBrowserReported = { ok?: boolean };
export type BridgeJobFile = { url?: string; name?: string | null; mime?: string | null; size?: number | null };
export type TicketAgentSession = { conversation?: Record<string, unknown> | null; messages?: string[]; has_more?: boolean; running_job_id?: string | null; work?: Record<string, unknown> | null; stopped?: Record<string, unknown> | null };
export type TicketAgentSent = { id?: string; conversation_id?: string; job_id?: string };
export type BulkApprovalPreview = { eligible?: string[]; excluded?: string[]; count?: number; irreversible_count?: number; unchecked_count?: number };
export type DraftConversationStarted = { id?: string };
export type DraftMessageSent = { id?: string; conversation_id?: string; job_id?: string };
export type ConversationAdopted = { conversation_id?: string; ticket_id?: string };
export type ScopeCreated = { id?: string; name?: string; ticket_prefix?: string | null; color?: string | null; parent_id?: string | null; layer?: Record<string, unknown> | null; position?: number; managers?: string[]; member_count?: number; created_at?: string };
export type LayerCreated = { id?: string; key?: string; label?: string; order_no?: number; group_count?: number; created_at?: string };
export type LayerUpdated = { id?: string; key?: string; label?: string; order_no?: number; group_count?: number; created_at?: string };
export type Layer = { id?: string; key?: string; label?: string; order_no?: number; group_count?: number; created_at?: string };
export type ScopeUpdated = { id?: string; name?: string; ticket_prefix?: string | null; color?: string | null; parent_id?: string | null; layer?: Record<string, unknown> | null; position?: number; managers?: string[]; member_count?: number; created_at?: string };
export type ScopeListItem = { id?: string; name?: string; ticket_prefix?: string | null; color?: string | null; parent_id?: string | null; layer?: Record<string, unknown> | null; position?: number; managers?: string[]; member_count?: number; created_at?: string; layer_id?: string | null };
export type InvitationResent = { id?: string; email?: string | null; expires_at?: string; mail?: string };
export type InvitationRevoked = { id?: string; revoked_at?: string };
export type MemberDetail = { member?: Record<string, unknown>; groups?: string[]; assigned?: Record<string, unknown>; clone?: Record<string, unknown>; login?: Record<string, unknown>; recent_events?: string[] };
export type MemberRoleChanged = { member_id?: string; company_role?: string; groups?: string[] };
export type MemberGroupsChanged = { member_id?: string; company_role?: string; groups?: string[] };
export type MemberStateChanged = { member_id?: string; suspended?: boolean; suspended_at?: string | null };
export type MemberRemovalPreview = { member?: Record<string, unknown>; blocked_by?: string | null; tickets?: string[]; handovers_cancelled?: string[]; approvals_reassigned?: string[]; sole_approver?: string[]; deleted?: string[]; kept?: string[]; restorable_until?: string };
export type WorkspaceSettings = { workspace?: Record<string, unknown>; permissions?: string[]; fixed_rules?: string[]; deletion?: Record<string, unknown>; access?: Record<string, unknown> };
export type WorkspaceRenamed = { workspace?: Record<string, unknown> };
export type WorkspaceLogo = { logo?: Record<string, unknown> };
export type WorkspacePermissions = { permissions?: string[] };
export type WorkspaceDeletion = { deletion?: Record<string, unknown> };
export type MeUpdated = { member?: Record<string, unknown>; saved_at?: string };
export type Avatar = { avatar?: Record<string, unknown> };
export type EmailChangeRequested = { pending_email?: string; expires_at?: string };
export type EmailChanged = { changed?: boolean; email?: string };
export type MySessions = { sessions?: string[]; events?: string[] };
export type MySessionRevoked = { revoked?: boolean };
export type MySessionsRevoked = { revoked?: number };
export type NotificationSettingsCopied = { copied_to?: string[] };
export type WorkspaceLeft = { tenant_id?: string; left?: boolean; restorable_until?: string };
export type MemberRemoved = { member_id?: string; tickets_moved?: number; handovers_cancelled?: number; restorable_until?: string };
export type WorkspaceSwitched = { tenant_id?: string; switched?: boolean };
export type MyInvitations = { invitations?: string[]; total?: number };
export type GuestGroupCreated = { group?: Record<string, unknown> };
export type TicketGuestSharesUpdated = { shared?: string[] };
export type PortalTicketMessageCreated = { id?: string };
export type ClientRequestList = { items?: string[]; counts?: Record<string, unknown> };
export type ClientRequestRouted = { route_name?: string };
export type ClientRequestReplied = { state?: string };
export type ClientRequestAccepted = { ticket_id?: string; number?: string };
export type ClientRequestDeclined = { state?: string };
export type ClientRequestDraftQueued = { job_id?: string };
export type ClientRequestDraftResult = { state?: string };
export type PortalRequestCreated = { id?: string };
export type PortalRequestMessagePosted = { id?: string };
export type PortalAttachmentAdded = { id?: string; name?: string | null };
export type GuestGroupRenamed = { id?: string; name?: string };
export type GuestGroupDeleted = { id?: string };
export type OpsSetupSession = { token?: string };
export type MyInquiry = { id?: string; title?: string | null; topic?: string | null; state?: string; created_at?: string; last_reply_at?: string | null; has_unread_reply?: boolean };
export type MyInquiryDetail = { id?: string; title?: string | null; topic?: string | null; state?: string; created_at?: string; last_reply_at?: string | null; has_unread_reply?: boolean; messages?: string[]; context?: Record<string, unknown> | null };
export type MyInquiryMessage = { id?: string; from?: string; author_name?: string | null; body?: string | null; attachments?: string[] | null; created_at?: string };
export type InquiryAttachmentUpload = { id?: string; upload_url?: string; done_url?: string; expires_at?: string };
export type OpsInquiryRow = { id?: string; title?: string | null; topic?: string | null; state?: string; workspace?: Record<string, unknown>; asker?: Record<string, unknown>; owner?: Record<string, unknown> | null; later_until?: string | null; created_at?: string; last_message_at?: string | null };
export type OpsInquiryMessage = { id?: string; kind?: string | null; author_name?: string | null; body?: string | null; attachments?: string[] | null; created_at?: string };
export type OpsMemberRow = { member_id?: string; name?: string; email?: string; caps?: string[]; has_passkey?: boolean; setup_pending?: boolean; is_self?: boolean; locked_caps?: string[] };
export type PlanOps = { plan_key?: string; name?: string | null; version?: number; price_monthly?: number | null; member_limit?: number; trial_days?: number; facts?: string[]; places?: number; proposal?: Record<string, unknown> | null };
export type PlanProposal = { id?: string; plan_key?: string; plan_name?: string; from_version?: number | null; to_version?: number | null; before?: Record<string, unknown>; changes?: Record<string, unknown>; existing_policy?: string; notice_days?: number | null; new_from?: string | null; reason?: string; state?: string; proposer?: Record<string, unknown>; decider?: Record<string, unknown> | null; return_reason?: string | null; created_at?: string; submitted_at?: string | null; decided_at?: string | null; can_edit?: boolean; can_decide?: boolean };
export type PlanHistoryRow = { id?: string; at?: string; actor_name?: string | null; action?: string; plan_name?: string | null; to_version?: number | null; reason?: string | null; price?: Record<string, unknown> | null; members?: Record<string, unknown> | null };
export type OpsTemplateRow = { id?: string; key?: string; name?: string | null; summary?: string; version?: number; using?: number; took?: Record<string, unknown> | null; last_released_at?: string | null };
export type OpsTemplate = { id?: string; key?: string; name?: string | null; summary?: string; version?: number; using?: number; took?: Record<string, unknown> | null; last_released_at?: string | null; items?: string[]; versions?: string[] };
export type KindTemplateUpdate = { id?: string; part?: string; part_name?: string; from_version?: number; to_version?: number; released_at?: string | null; diffs?: string[] };
export type OpsPwnedRow = { workspace?: Record<string, unknown> | null; member?: Record<string, unknown> | null; last_at?: string; count?: number };
export type OpsPwnedAck = { acknowledged_at?: string; remaining?: number };
export type Notice = { id?: string; kind?: string; title?: string | null; body?: string | null; state?: string | null; published_at?: string; unread?: boolean; maintenance?: Record<string, unknown> | null; updates?: string[] };
export type NoticeRead = { id?: string; read_at?: string };
export type OpsNoticeRow = { id?: string; kind?: string; title?: string | null; audience?: Record<string, unknown>; state?: string; placements?: string[]; publish_at?: string | null; published_at?: string | null; author_name?: string | null; incident_state?: string | null; admins_only?: boolean };
export type BillingContact = { company?: string; attn?: string; email?: string };
export type PlanChange = { plan_key?: string; effective_from?: string; prorated_amount?: number; next_invoice_on?: string };
export type OpsInvoiceRow = { id?: string; workspace?: Record<string, unknown>; plan_name?: string | null; month?: string; amount_total?: number; state?: string; paid_total?: number; difference?: number; due_on?: string | null; can_record_payment?: boolean; payments?: string[] };
export type OpsInvoiceIssue = { month?: string; count?: number; total?: number; lines?: string[] };
export type OpsVerificationResent = { sent_at?: string };
export type OpsWorkspaceInquiry = { id?: string; title?: string | null; topic?: string; asker_name?: string; owner_name?: string | null; state?: string; created_at?: string };
export type OpsWorkspaceAuditRow = { id?: string; at?: string; actor_name?: string; action?: string; action_label?: string; target_label?: string | null; reason?: string | null };
export type OpsPeek = { id?: string; workspace_id?: string; reason?: string; expires_at?: string; closed_at?: string | null };
export type OpsMemberRemoved = { member_id?: string; removed_at?: string; released_inquiries?: number };
export type OpsOperation = { id?: string; key?: string; name?: string; version_label?: string | null; description?: string | null; check_state?: string };
export type OpsInvoiceTemplate = { company?: string; address?: string; reg_no?: string; contact?: string; payee?: string; note?: string; version?: number; updated_at?: string | null; updated_by_name?: string | null };
export type OpsPwnedPendingAck = { acknowledged_at?: string; remaining?: number };
export type TicketPrioritySetting = { id?: string; key?: string; name?: string; color_key?: string; dir?: string; reason_required?: boolean; is_default?: boolean; position?: number; ticket_count?: number | null };
export type TicketPriorityDeleted = { id?: string; moved?: number };
export type TicketMilestoneSetting = { id?: string; name?: string; due_on?: string; description?: string | null; position?: number; ticket_count?: number | null };
export type TicketMilestoneDeleted = { id?: string; moved?: number };
export type UpdateConversationInput = { title?: string; participant_member_ids?: string[] | null; area?: string | null; subject_type?: string | null; parent_conversation_id?: string | null; agent_session_id?: string | null; branched_from_message_id?: string | null; owner_member_id?: string | null; closed_at?: string | null; title_auto?: boolean; starred_at?: string | null; incognito?: boolean; last_read_at?: string | null; talk_kind?: string; ticket_id?: string | null };

export const ENDPOINTS = [
 {
  "id": "EP-001",
  "method": "GET",
  "path": "/api/v1/action_runs/:id",
  "acts": [
   "A104"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-002",
  "method": "POST",
  "path": "/api/v1/action_runs/:id/stop",
  "acts": [
   "A89"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-003",
  "method": "POST",
  "path": "/api/v1/action_runs/:id/takeover",
  "acts": [
   "A57"
  ],
  "screens": [
   "ai-activity"
  ]
 },
 {
  "id": "EP-004",
  "method": "GET",
  "path": "/api/v1/approvals/:id",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-005",
  "method": "POST",
  "path": "/api/v1/approvals/:id/approve",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-006",
  "method": "POST",
  "path": "/api/v1/approvals/:id/edit",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-007",
  "method": "POST",
  "path": "/api/v1/approvals/:id/return",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-008",
  "method": "POST",
  "path": "/api/v1/approvals/:id/stop",
  "acts": [
   "A15",
   "A89"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-009",
  "method": "POST",
  "path": "/api/v1/approvals/:id/withdraw",
  "acts": [
   "A89"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-010",
  "method": "POST",
  "path": "/api/v1/approvals/bulk",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-011",
  "method": "POST",
  "path": "/api/v1/approvals/bulk/preview",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-012",
  "method": "GET",
  "path": "/api/v1/approvals/history",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-013",
  "method": "GET",
  "path": "/api/v1/approvals/queue",
  "acts": [
   "A15"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-014",
  "method": "GET",
  "path": "/api/v1/artifact_versions/:id",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-015",
  "method": "POST",
  "path": "/api/v1/artifact_versions/:id/restore",
  "acts": [
   "A95"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-016",
  "method": "PATCH",
  "path": "/api/v1/artifacts/:id",
  "acts": [
   "A95"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-017",
  "method": "GET",
  "path": "/api/v1/audit_events",
  "acts": [
   "A33"
  ],
  "screens": [
   "audit"
  ]
 },
 {
  "id": "EP-018",
  "method": "GET",
  "path": "/api/v1/auth/invitations/:token",
  "acts": [
   "A03"
  ],
  "screens": [
   "invite-accept"
  ]
 },
 {
  "id": "EP-019",
  "method": "POST",
  "path": "/api/v1/auth/invitations/:token/accept",
  "acts": [
   "A03",
   "A96"
  ],
  "screens": [
   "invite-accept"
  ]
 },
 {
  "id": "EP-020",
  "method": "POST",
  "path": "/api/v1/auth/invitations/:token/resend-request",
  "acts": [
   "A03"
  ],
  "screens": [
   "invite-accept"
  ]
 },
 {
  "id": "EP-021",
  "method": "POST",
  "path": "/api/v1/auth/invitations/confirm",
  "acts": [
   "A03",
   "A96"
  ],
  "screens": [
   "invite-accept"
  ]
 },
 {
  "id": "EP-022",
  "method": "POST",
  "path": "/api/v1/auth/ops-setup",
  "acts": [
   "A134"
  ],
  "screens": [
   "login"
  ]
 },
 {
  "id": "EP-023",
  "method": "POST",
  "path": "/api/v1/auth/password/forgot",
  "acts": [
   "A31"
  ],
  "screens": [
   "password-reset"
  ]
 },
 {
  "id": "EP-024",
  "method": "POST",
  "path": "/api/v1/auth/password/reset",
  "acts": [
   "A31"
  ],
  "screens": [
   "password-reset"
  ]
 },
 {
  "id": "EP-025",
  "method": "POST",
  "path": "/api/v1/auth/recovery/admin-request",
  "acts": [
   "A13"
  ],
  "screens": [
   "login"
  ]
 },
 {
  "id": "EP-026",
  "method": "GET",
  "path": "/api/v1/auth/service-status",
  "acts": [
   "A13",
   "A135"
  ],
  "screens": [
   "help",
   "login"
  ]
 },
 {
  "id": "EP-027",
  "method": "POST",
  "path": "/api/v1/auth/sign-in",
  "acts": [
   "A13"
  ],
  "screens": [
   "login"
  ]
 },
 {
  "id": "EP-028",
  "method": "POST",
  "path": "/api/v1/auth/sign-out",
  "acts": [
   "A13"
  ],
  "screens": [
   "login"
  ]
 },
 {
  "id": "EP-029",
  "method": "POST",
  "path": "/api/v1/auth/sign-up",
  "acts": [
   "A01",
   "A96"
  ],
  "screens": [
   "signup"
  ]
 },
 {
  "id": "EP-030",
  "method": "POST",
  "path": "/api/v1/auth/sign-up/resend",
  "acts": [
   "A01"
  ],
  "screens": [
   "signup"
  ]
 },
 {
  "id": "EP-031",
  "method": "GET",
  "path": "/api/v1/auth/sign-up/status",
  "acts": [
   "A01"
  ],
  "screens": [
   "signup"
  ]
 },
 {
  "id": "EP-032",
  "method": "POST",
  "path": "/api/v1/auth/sign-up/verify",
  "acts": [
   "A02"
  ],
  "screens": [
   "verify-email"
  ]
 },
 {
  "id": "EP-033",
  "method": "POST",
  "path": "/api/v1/auth/step-up",
  "acts": [
   "A13"
  ],
  "screens": [
   "login"
  ]
 },
 {
  "id": "EP-034",
  "method": "POST",
  "path": "/api/v1/auth/terms/consent",
  "acts": [
   "A96"
  ],
  "screens": [
   "login"
  ]
 },
 {
  "id": "EP-035",
  "method": "GET",
  "path": "/api/v1/auth/terms/current",
  "acts": [
   "A96"
  ],
  "screens": [
   "signup"
  ]
 },
 {
  "id": "EP-036",
  "method": "POST",
  "path": "/api/v1/auth/two-factor/verify",
  "acts": [
   "A13"
  ],
  "screens": [
   "login"
  ]
 },
 {
  "id": "EP-037",
  "method": "POST",
  "path": "/api/v1/bridge/browser",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-038",
  "method": "POST",
  "path": "/api/v1/bridge/claim",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-039",
  "method": "POST",
  "path": "/api/v1/bridge/credentials/:id/check-result",
  "acts": [
   "A10"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-040",
  "method": "POST",
  "path": "/api/v1/bridge/credentials/resolve",
  "acts": [
   "A10"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-041",
  "method": "GET",
  "path": "/api/v1/bridge/devices",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-042",
  "method": "PATCH",
  "path": "/api/v1/bridge/devices/:id",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-043",
  "method": "DELETE",
  "path": "/api/v1/bridge/devices/:id",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-044",
  "method": "POST",
  "path": "/api/v1/bridge/devices/:id/browser-check",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-045",
  "method": "GET",
  "path": "/api/v1/bridge/files/:ref",
  "acts": [
   "A104"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-046",
  "method": "POST",
  "path": "/api/v1/bridge/heartbeat",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-047",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/artifacts",
  "acts": [
   "A95"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-048",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/browser",
  "acts": [
   "A104"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-049",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/client-request-draft",
  "acts": [
   "A122"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-050",
  "method": "GET",
  "path": "/api/v1/bridge/jobs/:id/control",
  "acts": [
   "A104"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-051",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/conversation-entries",
  "acts": [
   "A20"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-052",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/finish",
  "acts": [
   "A104"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-053",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/progress",
  "acts": [
   "A104"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-054",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/questions",
  "acts": [
   "A91"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-055",
  "method": "GET",
  "path": "/api/v1/bridge/jobs/:id/questions/:qid",
  "acts": [
   "A91"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-056",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/:id/tools/:name",
  "acts": [
   "A104"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-057",
  "method": "POST",
  "path": "/api/v1/bridge/jobs/take",
  "acts": [
   "A104"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-058",
  "method": "GET",
  "path": "/api/v1/bridge/mirror-targets",
  "acts": [
   "A20"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-059",
  "method": "POST",
  "path": "/api/v1/bridge/pairing-codes",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-060",
  "method": "GET",
  "path": "/api/v1/bridge/releases/:name/file",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-061",
  "method": "GET",
  "path": "/api/v1/bridge/releases/latest",
  "acts": [
   "A09"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-062",
  "method": "POST",
  "path": "/api/v1/bridge/usage",
  "acts": [
   "A94"
  ],
  "screens": [
   "bridge-setup"
  ]
 },
 {
  "id": "EP-063",
  "method": "GET",
  "path": "/api/v1/client_requests",
  "acts": [
   "A122"
  ],
  "screens": [
   "requests"
  ]
 },
 {
  "id": "EP-064",
  "method": "GET",
  "path": "/api/v1/client_requests/:id",
  "acts": [
   "A122"
  ],
  "screens": [
   "requests"
  ]
 },
 {
  "id": "EP-065",
  "method": "PATCH",
  "path": "/api/v1/client_requests/:id",
  "acts": [
   "A122"
  ],
  "screens": [
   "requests"
  ]
 },
 {
  "id": "EP-066",
  "method": "POST",
  "path": "/api/v1/client_requests/:id/accept",
  "acts": [
   "A122"
  ],
  "screens": [
   "requests"
  ]
 },
 {
  "id": "EP-067",
  "method": "POST",
  "path": "/api/v1/client_requests/:id/decline",
  "acts": [
   "A122"
  ],
  "screens": [
   "requests"
  ]
 },
 {
  "id": "EP-068",
  "method": "POST",
  "path": "/api/v1/client_requests/:id/draft",
  "acts": [
   "A122"
  ],
  "screens": [
   "requests"
  ]
 },
 {
  "id": "EP-069",
  "method": "POST",
  "path": "/api/v1/client_requests/:id/reply",
  "acts": [
   "A122"
  ],
  "screens": [
   "requests"
  ]
 },
 {
  "id": "EP-070",
  "method": "GET",
  "path": "/api/v1/clones/me",
  "acts": [
   "A20"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-071",
  "method": "PATCH",
  "path": "/api/v1/clones/me",
  "acts": [
   "A91"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-072",
  "method": "GET",
  "path": "/api/v1/clones/me/activity",
  "acts": [
   "A53"
  ],
  "screens": [
   "ai-activity"
  ]
 },
 {
  "id": "EP-073",
  "method": "GET",
  "path": "/api/v1/clones/me/growth",
  "acts": [
   "A53"
  ],
  "screens": [
   "ai-activity"
  ]
 },
 {
  "id": "EP-074",
  "method": "GET",
  "path": "/api/v1/clones/me/now",
  "acts": [
   "A53"
  ],
  "screens": [
   "ai-activity"
  ]
 },
 {
  "id": "EP-075",
  "method": "GET",
  "path": "/api/v1/conversations",
  "acts": [
   "A88"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-076",
  "method": "POST",
  "path": "/api/v1/conversations",
  "acts": [
   "A100",
   "A88"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-077",
  "method": "GET",
  "path": "/api/v1/conversations/:id",
  "acts": [
   "A88"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-078",
  "method": "PATCH",
  "path": "/api/v1/conversations/:id",
  "acts": [
   "A88"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-079",
  "method": "DELETE",
  "path": "/api/v1/conversations/:id",
  "acts": [
   "A88"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-080",
  "method": "POST",
  "path": "/api/v1/conversations/:id/attachments",
  "acts": [
   "A90"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-081",
  "method": "GET",
  "path": "/api/v1/conversations/:id/messages",
  "acts": [
   "A20"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-082",
  "method": "POST",
  "path": "/api/v1/conversations/:id/messages",
  "acts": [
   "A100",
   "A20"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-083",
  "method": "POST",
  "path": "/api/v1/conversations/:id/permissions/:pid",
  "acts": [
   "A91"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-084",
  "method": "POST",
  "path": "/api/v1/conversations/:id/stop",
  "acts": [
   "A20"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-085",
  "method": "GET",
  "path": "/api/v1/conversations/:id/stream",
  "acts": [
   "A20"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-086",
  "method": "GET",
  "path": "/api/v1/credentials",
  "acts": [
   "A10"
  ],
  "screens": [
   "credentials"
  ]
 },
 {
  "id": "EP-087",
  "method": "POST",
  "path": "/api/v1/credentials",
  "acts": [
   "A10"
  ],
  "screens": [
   "credentials"
  ]
 },
 {
  "id": "EP-088",
  "method": "PATCH",
  "path": "/api/v1/credentials/:id",
  "acts": [
   "A10"
  ],
  "screens": [
   "credentials"
  ]
 },
 {
  "id": "EP-089",
  "method": "DELETE",
  "path": "/api/v1/credentials/:id",
  "acts": [
   "A10"
  ],
  "screens": [
   "credentials"
  ]
 },
 {
  "id": "EP-090",
  "method": "POST",
  "path": "/api/v1/credentials/:id/login-check",
  "acts": [
   "A10"
  ],
  "screens": [
   "credentials"
  ]
 },
 {
  "id": "EP-091",
  "method": "POST",
  "path": "/api/v1/credentials/:id/login-check/answer",
  "acts": [
   "A10"
  ],
  "screens": [
   "credentials"
  ]
 },
 {
  "id": "EP-092",
  "method": "GET",
  "path": "/api/v1/guest-groups",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-093",
  "method": "POST",
  "path": "/api/v1/guest-groups",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-094",
  "method": "PATCH",
  "path": "/api/v1/guest-groups/:id",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-095",
  "method": "DELETE",
  "path": "/api/v1/guest-groups/:id",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-096",
  "method": "GET",
  "path": "/api/v1/handover_rules",
  "acts": [
   "A110"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-097",
  "method": "GET",
  "path": "/api/v1/inquiries",
  "acts": [
   "A67"
  ],
  "screens": [
   "inquiry"
  ]
 },
 {
  "id": "EP-098",
  "method": "POST",
  "path": "/api/v1/inquiries",
  "acts": [
   "A67"
  ],
  "screens": [
   "inquiry"
  ]
 },
 {
  "id": "EP-099",
  "method": "GET",
  "path": "/api/v1/inquiries/:id",
  "acts": [
   "A67"
  ],
  "screens": [
   "inquiry"
  ]
 },
 {
  "id": "EP-100",
  "method": "POST",
  "path": "/api/v1/inquiries/:id/messages",
  "acts": [
   "A67"
  ],
  "screens": [
   "inquiry"
  ]
 },
 {
  "id": "EP-101",
  "method": "POST",
  "path": "/api/v1/inquiries/:id/resolve",
  "acts": [
   "A67"
  ],
  "screens": [
   "inquiry"
  ]
 },
 {
  "id": "EP-102",
  "method": "POST",
  "path": "/api/v1/inquiries/attachments",
  "acts": [
   "A67"
  ],
  "screens": [
   "inquiry"
  ]
 },
 {
  "id": "EP-103",
  "method": "POST",
  "path": "/api/v1/invitations",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-104",
  "method": "DELETE",
  "path": "/api/v1/invitations/:id",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-105",
  "method": "POST",
  "path": "/api/v1/invitations/:id/resend",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-106",
  "method": "POST",
  "path": "/api/v1/invitations/link",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-107",
  "method": "GET",
  "path": "/api/v1/invoices/:id/pdf",
  "acts": [
   "A69"
  ],
  "screens": [
   "billing"
  ]
 },
 {
  "id": "EP-108",
  "method": "GET",
  "path": "/api/v1/knowledge/approvals",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-109",
  "method": "POST",
  "path": "/api/v1/knowledge/folders",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-110",
  "method": "PATCH",
  "path": "/api/v1/knowledge/folders/:id",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-111",
  "method": "DELETE",
  "path": "/api/v1/knowledge/folders/:id",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-112",
  "method": "DELETE",
  "path": "/api/v1/knowledge/requests/:id",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-113",
  "method": "POST",
  "path": "/api/v1/knowledge/requests/:id/approve",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-114",
  "method": "POST",
  "path": "/api/v1/knowledge/requests/:id/decline",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-115",
  "method": "POST",
  "path": "/api/v1/knowledge/requests/:id/dismiss",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-116",
  "method": "GET",
  "path": "/api/v1/knowledge/review",
  "acts": [
   "A93"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-117",
  "method": "GET",
  "path": "/api/v1/knowledge/shares",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-118",
  "method": "PUT",
  "path": "/api/v1/knowledge/shares",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-119",
  "method": "POST",
  "path": "/api/v1/knowledge/similar",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-120",
  "method": "GET",
  "path": "/api/v1/knowledge/tree",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-121",
  "method": "POST",
  "path": "/api/v1/knowledge_pages",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-122",
  "method": "GET",
  "path": "/api/v1/knowledge_pages/:id",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-123",
  "method": "PATCH",
  "path": "/api/v1/knowledge_pages/:id",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-124",
  "method": "DELETE",
  "path": "/api/v1/knowledge_pages/:id",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-125",
  "method": "POST",
  "path": "/api/v1/knowledge_pages/:id/copy",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-126",
  "method": "PATCH",
  "path": "/api/v1/knowledge_pages/:id/draft",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-127",
  "method": "DELETE",
  "path": "/api/v1/knowledge_pages/:id/draft",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-128",
  "method": "PUT",
  "path": "/api/v1/knowledge_pages/:id/must",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-129",
  "method": "POST",
  "path": "/api/v1/knowledge_pages/:id/publish",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-130",
  "method": "POST",
  "path": "/api/v1/knowledge_pages/:id/raise",
  "acts": [
   "A136"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-131",
  "method": "GET",
  "path": "/api/v1/knowledge_pages/:id/versions",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-132",
  "method": "GET",
  "path": "/api/v1/knowledge_pages/:id/versions/:v",
  "acts": [
   "A114"
  ],
  "screens": [
   "knowledge"
  ]
 },
 {
  "id": "EP-133",
  "method": "GET",
  "path": "/api/v1/layers",
  "acts": [
   "A117"
  ],
  "screens": [
   "layers"
  ]
 },
 {
  "id": "EP-134",
  "method": "POST",
  "path": "/api/v1/layers",
  "acts": [
   "A117"
  ],
  "screens": [
   "layers"
  ]
 },
 {
  "id": "EP-135",
  "method": "PATCH",
  "path": "/api/v1/layers/:id",
  "acts": [
   "A117"
  ],
  "screens": [
   "layers"
  ]
 },
 {
  "id": "EP-136",
  "method": "GET",
  "path": "/api/v1/me",
  "acts": [
   "A74"
  ],
  "screens": [
   "account",
   "tickets"
  ]
 },
 {
  "id": "EP-137",
  "method": "PATCH",
  "path": "/api/v1/me",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-138",
  "method": "POST",
  "path": "/api/v1/me/avatar",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-139",
  "method": "POST",
  "path": "/api/v1/me/backup-codes",
  "acts": [
   "A04"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-140",
  "method": "POST",
  "path": "/api/v1/me/email-change",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-141",
  "method": "POST",
  "path": "/api/v1/me/email-change/verify",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-142",
  "method": "GET",
  "path": "/api/v1/me/invitations",
  "acts": [
   "A74"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-143",
  "method": "GET",
  "path": "/api/v1/me/notification-settings",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-144",
  "method": "PATCH",
  "path": "/api/v1/me/notification-settings",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-145",
  "method": "POST",
  "path": "/api/v1/me/notification-settings/copy",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-146",
  "method": "PATCH",
  "path": "/api/v1/me/passkeys/:id",
  "acts": [
   "A97"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-147",
  "method": "DELETE",
  "path": "/api/v1/me/passkeys/:id",
  "acts": [
   "A97"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-148",
  "method": "POST",
  "path": "/api/v1/me/password",
  "acts": [
   "A97"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-149",
  "method": "PATCH",
  "path": "/api/v1/me/password",
  "acts": [
   "A97"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-150",
  "method": "GET",
  "path": "/api/v1/me/security",
  "acts": [
   "A04",
   "A97"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-151",
  "method": "GET",
  "path": "/api/v1/me/sessions",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-152",
  "method": "DELETE",
  "path": "/api/v1/me/sessions/:id",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-153",
  "method": "POST",
  "path": "/api/v1/me/sessions/revoke-others",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-154",
  "method": "GET",
  "path": "/api/v1/me/setup-tasks",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-155",
  "method": "POST",
  "path": "/api/v1/me/setup-tasks/dismiss",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-156",
  "method": "GET",
  "path": "/api/v1/me/ticket-drafts",
  "acts": [
   "A99"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-157",
  "method": "POST",
  "path": "/api/v1/me/ticket-drafts",
  "acts": [
   "A99"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-158",
  "method": "DELETE",
  "path": "/api/v1/me/two-factor",
  "acts": [
   "A04"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-159",
  "method": "POST",
  "path": "/api/v1/me/two-factor/confirm",
  "acts": [
   "A04"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-160",
  "method": "POST",
  "path": "/api/v1/me/two-factor/enable",
  "acts": [
   "A04"
  ],
  "screens": [
   "mfa-setup"
  ]
 },
 {
  "id": "EP-161",
  "method": "GET",
  "path": "/api/v1/me/usage",
  "acts": [
   "A94"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-162",
  "method": "DELETE",
  "path": "/api/v1/me/workspaces/:id",
  "acts": [
   "A74"
  ],
  "screens": [
   "account"
  ]
 },
 {
  "id": "EP-163",
  "method": "POST",
  "path": "/api/v1/me/workspaces/:id/switch",
  "acts": [
   "A74"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-164",
  "method": "GET",
  "path": "/api/v1/members",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-165",
  "method": "GET",
  "path": "/api/v1/members/:id",
  "acts": [
   "A61"
  ],
  "screens": [
   "member-detail"
  ]
 },
 {
  "id": "EP-166",
  "method": "PATCH",
  "path": "/api/v1/members/:id/groups",
  "acts": [
   "A61"
  ],
  "screens": [
   "member-detail"
  ]
 },
 {
  "id": "EP-167",
  "method": "POST",
  "path": "/api/v1/members/:id/remove",
  "acts": [
   "A62"
  ],
  "screens": [
   "member-detail"
  ]
 },
 {
  "id": "EP-168",
  "method": "GET",
  "path": "/api/v1/members/:id/remove-preview",
  "acts": [
   "A62"
  ],
  "screens": [
   "member-detail"
  ]
 },
 {
  "id": "EP-169",
  "method": "POST",
  "path": "/api/v1/members/:id/resume",
  "acts": [
   "A62"
  ],
  "screens": [
   "member-detail"
  ]
 },
 {
  "id": "EP-170",
  "method": "PATCH",
  "path": "/api/v1/members/:id/role",
  "acts": [
   "A61"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-171",
  "method": "POST",
  "path": "/api/v1/members/:id/suspend",
  "acts": [
   "A62"
  ],
  "screens": [
   "member-detail"
  ]
 },
 {
  "id": "EP-172",
  "method": "POST",
  "path": "/api/v1/members/:id/two-factor/reset",
  "acts": [
   "A04"
  ],
  "screens": [
   "member-detail",
   "mfa-setup"
  ]
 },
 {
  "id": "EP-173",
  "method": "POST",
  "path": "/api/v1/messages/:id/artifacts",
  "acts": [
   "A95"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-174",
  "method": "GET",
  "path": "/api/v1/notices",
  "acts": [
   "A68"
  ],
  "screens": [
   "notices"
  ]
 },
 {
  "id": "EP-175",
  "method": "POST",
  "path": "/api/v1/notices/:id/read",
  "acts": [
   "A68"
  ],
  "screens": [
   "notices"
  ]
 },
 {
  "id": "EP-176",
  "method": "GET",
  "path": "/api/v1/notifications",
  "acts": [
   "A109"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-177",
  "method": "PATCH",
  "path": "/api/v1/notifications/:id",
  "acts": [
   "A109"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-178",
  "method": "POST",
  "path": "/api/v1/notifications/read-all",
  "acts": [
   "A109"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-179",
  "method": "GET",
  "path": "/api/v1/ops/inquiries",
  "acts": [
   "A70"
  ],
  "screens": [
   "ops-support"
  ]
 },
 {
  "id": "EP-180",
  "method": "GET",
  "path": "/api/v1/ops/inquiries/:id",
  "acts": [
   "A70"
  ],
  "screens": [
   "ops-support"
  ]
 },
 {
  "id": "EP-181",
  "method": "PATCH",
  "path": "/api/v1/ops/inquiries/:id",
  "acts": [
   "A70"
  ],
  "screens": [
   "ops-support"
  ]
 },
 {
  "id": "EP-182",
  "method": "POST",
  "path": "/api/v1/ops/inquiries/:id/notes",
  "acts": [
   "A70"
  ],
  "screens": [
   "ops-support"
  ]
 },
 {
  "id": "EP-183",
  "method": "POST",
  "path": "/api/v1/ops/inquiries/:id/replies",
  "acts": [
   "A70"
  ],
  "screens": [
   "ops-support"
  ]
 },
 {
  "id": "EP-184",
  "method": "GET",
  "path": "/api/v1/ops/invoice-template",
  "acts": [
   "A72"
  ],
  "screens": [
   "ops-billing"
  ]
 },
 {
  "id": "EP-185",
  "method": "PUT",
  "path": "/api/v1/ops/invoice-template",
  "acts": [
   "A72"
  ],
  "screens": [
   "ops-billing"
  ]
 },
 {
  "id": "EP-186",
  "method": "GET",
  "path": "/api/v1/ops/invoices",
  "acts": [
   "A72"
  ],
  "screens": [
   "ops-billing"
  ]
 },
 {
  "id": "EP-187",
  "method": "POST",
  "path": "/api/v1/ops/invoices/:id/payments",
  "acts": [
   "A72"
  ],
  "screens": [
   "ops-billing"
  ]
 },
 {
  "id": "EP-188",
  "method": "POST",
  "path": "/api/v1/ops/invoices/issue",
  "acts": [
   "A72"
  ],
  "screens": [
   "ops-billing"
  ]
 },
 {
  "id": "EP-189",
  "method": "GET",
  "path": "/api/v1/ops/members",
  "acts": [
   "A134"
  ],
  "screens": [
   "ops-team"
  ]
 },
 {
  "id": "EP-190",
  "method": "POST",
  "path": "/api/v1/ops/members",
  "acts": [
   "A134"
  ],
  "screens": [
   "ops-team"
  ]
 },
 {
  "id": "EP-191",
  "method": "PATCH",
  "path": "/api/v1/ops/members/:id",
  "acts": [
   "A134"
  ],
  "screens": [
   "ops-team"
  ]
 },
 {
  "id": "EP-192",
  "method": "DELETE",
  "path": "/api/v1/ops/members/:id",
  "acts": [
   "A134"
  ],
  "screens": [
   "ops-team"
  ]
 },
 {
  "id": "EP-193",
  "method": "GET",
  "path": "/api/v1/ops/notices",
  "acts": [
   "A71"
  ],
  "screens": [
   "ops-notices"
  ]
 },
 {
  "id": "EP-194",
  "method": "POST",
  "path": "/api/v1/ops/notices",
  "acts": [
   "A71"
  ],
  "screens": [
   "ops-notices"
  ]
 },
 {
  "id": "EP-195",
  "method": "GET",
  "path": "/api/v1/ops/notices/:id",
  "acts": [
   "A71"
  ],
  "screens": [
   "ops-notices"
  ]
 },
 {
  "id": "EP-196",
  "method": "PATCH",
  "path": "/api/v1/ops/notices/:id",
  "acts": [
   "A71"
  ],
  "screens": [
   "ops-notices"
  ]
 },
 {
  "id": "EP-197",
  "method": "POST",
  "path": "/api/v1/ops/notices/:id/publish",
  "acts": [
   "A71"
  ],
  "screens": [
   "ops-notices"
  ]
 },
 {
  "id": "EP-198",
  "method": "POST",
  "path": "/api/v1/ops/notices/:id/updates",
  "acts": [
   "A71"
  ],
  "screens": [
   "ops-notices"
  ]
 },
 {
  "id": "EP-199",
  "method": "GET",
  "path": "/api/v1/ops/operations",
  "acts": [
   "A80"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-200",
  "method": "DELETE",
  "path": "/api/v1/ops/peeks/:id",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-201",
  "method": "GET",
  "path": "/api/v1/ops/plan_history",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-202",
  "method": "GET",
  "path": "/api/v1/ops/plan_proposals",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-203",
  "method": "POST",
  "path": "/api/v1/ops/plan_proposals",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-204",
  "method": "PATCH",
  "path": "/api/v1/ops/plan_proposals/:id",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-205",
  "method": "POST",
  "path": "/api/v1/ops/plan_proposals/:id/decide",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-206",
  "method": "GET",
  "path": "/api/v1/ops/plan_proposals/:id/impact",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-207",
  "method": "POST",
  "path": "/api/v1/ops/plan_proposals/:id/return",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-208",
  "method": "POST",
  "path": "/api/v1/ops/plan_proposals/:id/submit",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-209",
  "method": "GET",
  "path": "/api/v1/ops/plans",
  "acts": [
   "A133"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-210",
  "method": "GET",
  "path": "/api/v1/ops/pwned",
  "acts": [
   "A138"
  ],
  "screens": [
   "ops-home"
  ]
 },
 {
  "id": "EP-211",
  "method": "POST",
  "path": "/api/v1/ops/pwned/pending/ack",
  "acts": [
   "A138"
  ],
  "screens": [
   "ops-home"
  ]
 },
 {
  "id": "EP-212",
  "method": "GET",
  "path": "/api/v1/ops/shell",
  "acts": [
   "A60"
  ],
  "screens": [
   "ops-home"
  ]
 },
 {
  "id": "EP-213",
  "method": "GET",
  "path": "/api/v1/ops/templates",
  "acts": [
   "A128"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-214",
  "method": "GET",
  "path": "/api/v1/ops/templates/:id",
  "acts": [
   "A128"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-215",
  "method": "POST",
  "path": "/api/v1/ops/templates/:id/versions",
  "acts": [
   "A128"
  ],
  "screens": [
   "ops-skills"
  ]
 },
 {
  "id": "EP-216",
  "method": "GET",
  "path": "/api/v1/ops/workspaces",
  "acts": [
   "A60"
  ],
  "screens": [
   "ops-home"
  ]
 },
 {
  "id": "EP-217",
  "method": "GET",
  "path": "/api/v1/ops/workspaces/:id",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-218",
  "method": "GET",
  "path": "/api/v1/ops/workspaces/:id/audit",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-219",
  "method": "GET",
  "path": "/api/v1/ops/workspaces/:id/billing",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-220",
  "method": "GET",
  "path": "/api/v1/ops/workspaces/:id/inquiries",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-221",
  "method": "GET",
  "path": "/api/v1/ops/workspaces/:id/members",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-222",
  "method": "POST",
  "path": "/api/v1/ops/workspaces/:id/members/:mid/resend-verification",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-223",
  "method": "POST",
  "path": "/api/v1/ops/workspaces/:id/notices",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-224",
  "method": "POST",
  "path": "/api/v1/ops/workspaces/:id/peeks",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-225",
  "method": "POST",
  "path": "/api/v1/ops/workspaces/:id/plan",
  "acts": [
   "A64"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-226",
  "method": "POST",
  "path": "/api/v1/ops/workspaces/:id/pwned/ack",
  "acts": [
   "A138"
  ],
  "screens": [
   "ops-home"
  ]
 },
 {
  "id": "EP-227",
  "method": "POST",
  "path": "/api/v1/ops/workspaces/:id/resume",
  "acts": [
   "A127"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-228",
  "method": "POST",
  "path": "/api/v1/ops/workspaces/:id/stop",
  "acts": [
   "A127"
  ],
  "screens": [
   "ops-tenant"
  ]
 },
 {
  "id": "EP-229",
  "method": "GET",
  "path": "/api/v1/portal",
  "acts": [
   "A125"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-230",
  "method": "POST",
  "path": "/api/v1/portal/attachments",
  "acts": [
   "A124"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-231",
  "method": "GET",
  "path": "/api/v1/portal/notices",
  "acts": [
   "A125"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-232",
  "method": "POST",
  "path": "/api/v1/portal/requests",
  "acts": [
   "A124"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-233",
  "method": "GET",
  "path": "/api/v1/portal/requests/:id",
  "acts": [
   "A124"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-234",
  "method": "POST",
  "path": "/api/v1/portal/requests/:id/messages",
  "acts": [
   "A124"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-235",
  "method": "POST",
  "path": "/api/v1/portal/requests/questions",
  "acts": [
   "A124"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-236",
  "method": "GET",
  "path": "/api/v1/portal/tickets/:id",
  "acts": [
   "A125"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-237",
  "method": "POST",
  "path": "/api/v1/portal/tickets/:id/messages",
  "acts": [
   "A125"
  ],
  "screens": [
   "portal"
  ]
 },
 {
  "id": "EP-238",
  "method": "GET",
  "path": "/api/v1/saved_views",
  "acts": [
   "A58"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-239",
  "method": "POST",
  "path": "/api/v1/saved_views",
  "acts": [
   "A58"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-240",
  "method": "PATCH",
  "path": "/api/v1/saved_views/:id",
  "acts": [
   "A58"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-241",
  "method": "DELETE",
  "path": "/api/v1/saved_views/:id",
  "acts": [
   "A58"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-242",
  "method": "GET",
  "path": "/api/v1/scopes",
  "acts": [
   "A117"
  ],
  "screens": [
   "layers"
  ]
 },
 {
  "id": "EP-243",
  "method": "POST",
  "path": "/api/v1/scopes",
  "acts": [
   "A117"
  ],
  "screens": [
   "layers"
  ]
 },
 {
  "id": "EP-244",
  "method": "PATCH",
  "path": "/api/v1/scopes/:id",
  "acts": [
   "A117"
  ],
  "screens": [
   "layers"
  ]
 },
 {
  "id": "EP-245",
  "method": "GET",
  "path": "/api/v1/scopes/:id/overview",
  "acts": [
   "A58"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-246",
  "method": "GET",
  "path": "/api/v1/search",
  "acts": [
   "A21"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-247",
  "method": "GET",
  "path": "/api/v1/service-status",
  "acts": [
   "A68"
  ],
  "screens": [
   "notices"
  ]
 },
 {
  "id": "EP-248",
  "method": "GET",
  "path": "/api/v1/shell",
  "acts": [
   "A58"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-249",
  "method": "PATCH",
  "path": "/api/v1/test_specs/:id",
  "acts": [
   "A102"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-250",
  "method": "DELETE",
  "path": "/api/v1/test_specs/:id",
  "acts": [
   "A102"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-251",
  "method": "GET",
  "path": "/api/v1/ticket-field-master",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-252",
  "method": "GET",
  "path": "/api/v1/ticket-fields",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-253",
  "method": "POST",
  "path": "/api/v1/ticket-fields",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-254",
  "method": "PATCH",
  "path": "/api/v1/ticket-fields/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-255",
  "method": "DELETE",
  "path": "/api/v1/ticket-fields/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-256",
  "method": "POST",
  "path": "/api/v1/ticket-fields/order",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-257",
  "method": "PATCH",
  "path": "/api/v1/ticket_decisions/:id",
  "acts": [
   "A108"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-258",
  "method": "POST",
  "path": "/api/v1/ticket_draft_conversations",
  "acts": [
   "A20",
   "A99"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-259",
  "method": "POST",
  "path": "/api/v1/ticket_draft_conversations/:id/adopt",
  "acts": [
   "A20",
   "A99"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-260",
  "method": "POST",
  "path": "/api/v1/ticket_draft_conversations/:id/messages",
  "acts": [
   "A20",
   "A99"
  ],
  "screens": [
   "clone-chat"
  ]
 },
 {
  "id": "EP-261",
  "method": "PATCH",
  "path": "/api/v1/ticket_handovers/:id",
  "acts": [
   "A110"
  ],
  "screens": [
   "approvals",
   "tickets"
  ]
 },
 {
  "id": "EP-262",
  "method": "POST",
  "path": "/api/v1/ticket_handovers/:id/claim",
  "acts": [
   "A111"
  ],
  "screens": [
   "approvals"
  ]
 },
 {
  "id": "EP-263",
  "method": "POST",
  "path": "/api/v1/ticket_handovers/:id/remind",
  "acts": [
   "A111",
   "A51"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-264",
  "method": "POST",
  "path": "/api/v1/ticket_handovers/:id/withdraw",
  "acts": [
   "A111",
   "A48",
   "A51"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-265",
  "method": "POST",
  "path": "/api/v1/ticket_imports",
  "acts": [
   "A99"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-266",
  "method": "GET",
  "path": "/api/v1/ticket_imports/:id",
  "acts": [
   "A99"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-267",
  "method": "POST",
  "path": "/api/v1/ticket_imports/:id/commit",
  "acts": [
   "A99"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-268",
  "method": "GET",
  "path": "/api/v1/ticket_kinds",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-269",
  "method": "POST",
  "path": "/api/v1/ticket_kinds",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-270",
  "method": "PATCH",
  "path": "/api/v1/ticket_kinds/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-271",
  "method": "DELETE",
  "path": "/api/v1/ticket_kinds/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-272",
  "method": "POST",
  "path": "/api/v1/ticket_kinds/order",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-273",
  "method": "GET",
  "path": "/api/v1/ticket_kinds/template-updates",
  "acts": [
   "A120"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-274",
  "method": "POST",
  "path": "/api/v1/ticket_kinds/template-updates/:id/apply",
  "acts": [
   "A120"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-275",
  "method": "DELETE",
  "path": "/api/v1/ticket_links/:id",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-276",
  "method": "PATCH",
  "path": "/api/v1/ticket_messages/:id",
  "acts": [
   "A107"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-277",
  "method": "DELETE",
  "path": "/api/v1/ticket_messages/:id",
  "acts": [
   "A107"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-278",
  "method": "POST",
  "path": "/api/v1/ticket_messages/:id/star",
  "acts": [
   "A107"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-279",
  "method": "GET",
  "path": "/api/v1/ticket_milestones",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-280",
  "method": "POST",
  "path": "/api/v1/ticket_milestones",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-281",
  "method": "PATCH",
  "path": "/api/v1/ticket_milestones/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-282",
  "method": "DELETE",
  "path": "/api/v1/ticket_milestones/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-283",
  "method": "POST",
  "path": "/api/v1/ticket_milestones/order",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-284",
  "method": "GET",
  "path": "/api/v1/ticket_priorities",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-285",
  "method": "POST",
  "path": "/api/v1/ticket_priorities",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-286",
  "method": "PATCH",
  "path": "/api/v1/ticket_priorities/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-287",
  "method": "DELETE",
  "path": "/api/v1/ticket_priorities/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-288",
  "method": "POST",
  "path": "/api/v1/ticket_priorities/order",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-289",
  "method": "GET",
  "path": "/api/v1/ticket_stages",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-290",
  "method": "POST",
  "path": "/api/v1/ticket_stages",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-291",
  "method": "PATCH",
  "path": "/api/v1/ticket_stages/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-292",
  "method": "DELETE",
  "path": "/api/v1/ticket_stages/:id",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-293",
  "method": "POST",
  "path": "/api/v1/ticket_stages/order",
  "acts": [
   "A118"
  ],
  "screens": [
   "masters"
  ]
 },
 {
  "id": "EP-294",
  "method": "GET",
  "path": "/api/v1/tickets",
  "acts": [
   "A113",
   "A58",
   "A99"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-295",
  "method": "POST",
  "path": "/api/v1/tickets",
  "acts": [
   "A129",
   "A98",
   "A99"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-296",
  "method": "GET",
  "path": "/api/v1/tickets/:id",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-297",
  "method": "PATCH",
  "path": "/api/v1/tickets/:id",
  "acts": [
   "A103",
   "A113",
   "A115",
   "A17"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-298",
  "method": "DELETE",
  "path": "/api/v1/tickets/:id",
  "acts": [
   "A116"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-299",
  "method": "GET",
  "path": "/api/v1/tickets/:id/agent-session",
  "acts": [
   "A20"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-300",
  "method": "POST",
  "path": "/api/v1/tickets/:id/agent-session/apply",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-301",
  "method": "POST",
  "path": "/api/v1/tickets/:id/agent-session/messages",
  "acts": [
   "A20",
   "A91"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-302",
  "method": "GET",
  "path": "/api/v1/tickets/:id/artifacts",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-303",
  "method": "POST",
  "path": "/api/v1/tickets/:id/attachments",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-304",
  "method": "PATCH",
  "path": "/api/v1/tickets/:id/body",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-305",
  "method": "POST",
  "path": "/api/v1/tickets/:id/complete",
  "acts": [
   "A106"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-306",
  "method": "GET",
  "path": "/api/v1/tickets/:id/decisions",
  "acts": [
   "A108"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-307",
  "method": "POST",
  "path": "/api/v1/tickets/:id/decisions",
  "acts": [
   "A108"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-308",
  "method": "POST",
  "path": "/api/v1/tickets/:id/delegate",
  "acts": [
   "A104"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-309",
  "method": "GET",
  "path": "/api/v1/tickets/:id/delete-preview",
  "acts": [
   "A116"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-310",
  "method": "POST",
  "path": "/api/v1/tickets/:id/dry-run",
  "acts": [
   "A105"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-311",
  "method": "GET",
  "path": "/api/v1/tickets/:id/guest-shares",
  "acts": [
   "A123"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-312",
  "method": "PATCH",
  "path": "/api/v1/tickets/:id/guest-shares",
  "acts": [
   "A123"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-313",
  "method": "GET",
  "path": "/api/v1/tickets/:id/handover-preview",
  "acts": [
   "A111",
   "A48",
   "A51"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-314",
  "method": "GET",
  "path": "/api/v1/tickets/:id/handovers",
  "acts": [
   "A110",
   "A51"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-315",
  "method": "POST",
  "path": "/api/v1/tickets/:id/handovers",
  "acts": [
   "A111",
   "A112",
   "A48",
   "A51"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-316",
  "method": "GET",
  "path": "/api/v1/tickets/:id/item-changes",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-317",
  "method": "POST",
  "path": "/api/v1/tickets/:id/item-changes/restore",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-318",
  "method": "GET",
  "path": "/api/v1/tickets/:id/kind-change-preview",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-319",
  "method": "GET",
  "path": "/api/v1/tickets/:id/links",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-320",
  "method": "POST",
  "path": "/api/v1/tickets/:id/links",
  "acts": [
   "A103"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-321",
  "method": "POST",
  "path": "/api/v1/tickets/:id/messages",
  "acts": [
   "A107"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-322",
  "method": "GET",
  "path": "/api/v1/tickets/:id/references",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-323",
  "method": "POST",
  "path": "/api/v1/tickets/:id/restore",
  "acts": [
   "A116"
  ],
  "screens": [
   "audit",
   "tickets"
  ]
 },
 {
  "id": "EP-324",
  "method": "GET",
  "path": "/api/v1/tickets/:id/runs",
  "acts": [
   "A104"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-325",
  "method": "GET",
  "path": "/api/v1/tickets/:id/test-specs",
  "acts": [
   "A102"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-326",
  "method": "POST",
  "path": "/api/v1/tickets/:id/test-specs",
  "acts": [
   "A102"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-327",
  "method": "POST",
  "path": "/api/v1/tickets/:id/test-specs/lint",
  "acts": [
   "A102"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-328",
  "method": "POST",
  "path": "/api/v1/tickets/:id/test-specs/suggest",
  "acts": [
   "A102"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-329",
  "method": "GET",
  "path": "/api/v1/tickets/:id/timeline",
  "acts": [
   "A107"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-330",
  "method": "POST",
  "path": "/api/v1/tickets/:id/timeline/seen",
  "acts": [
   "A107"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-331",
  "method": "GET",
  "path": "/api/v1/tickets/:id/versions",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-332",
  "method": "POST",
  "path": "/api/v1/tickets/:id/versions/:v/restore",
  "acts": [
   "A101"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-333",
  "method": "POST",
  "path": "/api/v1/tickets/bulk",
  "acts": [
   "A103",
   "A113"
  ],
  "screens": [
   "tickets"
  ]
 },
 {
  "id": "EP-334",
  "method": "GET",
  "path": "/api/v1/workspace",
  "acts": [
   "A75"
  ],
  "screens": [
   "company-settings"
  ]
 },
 {
  "id": "EP-335",
  "method": "PATCH",
  "path": "/api/v1/workspace",
  "acts": [
   "A75"
  ],
  "screens": [
   "company-settings"
  ]
 },
 {
  "id": "EP-336",
  "method": "GET",
  "path": "/api/v1/workspace/billing",
  "acts": [
   "A69"
  ],
  "screens": [
   "billing"
  ]
 },
 {
  "id": "EP-337",
  "method": "PATCH",
  "path": "/api/v1/workspace/billing-contact",
  "acts": [
   "A69"
  ],
  "screens": [
   "billing"
  ]
 },
 {
  "id": "EP-338",
  "method": "POST",
  "path": "/api/v1/workspace/deletion",
  "acts": [
   "A75"
  ],
  "screens": [
   "company-settings"
  ]
 },
 {
  "id": "EP-339",
  "method": "DELETE",
  "path": "/api/v1/workspace/deletion",
  "acts": [
   "A75"
  ],
  "screens": [
   "company-settings"
  ]
 },
 {
  "id": "EP-340",
  "method": "POST",
  "path": "/api/v1/workspace/logo",
  "acts": [
   "A75"
  ],
  "screens": [
   "company-settings"
  ]
 },
 {
  "id": "EP-341",
  "method": "GET",
  "path": "/api/v1/workspace/members",
  "acts": [
   "A36"
  ],
  "screens": [
   "members"
  ]
 },
 {
  "id": "EP-342",
  "method": "PATCH",
  "path": "/api/v1/workspace/permissions",
  "acts": [
   "A75"
  ],
  "screens": [
   "company-settings"
  ]
 },
 {
  "id": "EP-343",
  "method": "POST",
  "path": "/api/v1/workspace/plan",
  "acts": [
   "A69"
  ],
  "screens": [
   "company-settings"
  ]
 },
 {
  "id": "EP-344",
  "method": "GET",
  "path": "/api/v1/workspace/plans",
  "acts": [
   "A69"
  ],
  "screens": [
   "company-settings"
  ]
 }
] as const;
