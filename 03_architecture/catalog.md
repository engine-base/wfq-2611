# 目録

> 生成物（`python3 scripts/ci/build_catalog.py`）。手で直さない。チケットを切るときは、まずここを探す。使えるなら依存として書き、無いときだけ作る（D-128.125・D-128.129）。

API 344（作った 302・後のフェーズの行為だけ 20）・前の道すじ 16・表 163・画面の部品 26・共通の処理 13・エラー 529・部品 83・設定 48

## 共通の処理

| パッケージ | 何をするか |
|---|---|
| `@kaname/actions` | 関門 C1 ネットワーク：外に出る操作は executeAction(actionRef, input, ctx) だけ。生の fetch はこのパッケージの中でしか呼べない（CI G16 が静的に検出）。 |
| `@kaname/auth` | 認証（Better Auth 1.7）。境界 B2：better-auth を import してよいのはこのパッケージだけ（CI G7）。 |
| `@kaname/billing` | 関門 C7 決済・課金：billing.<op>(input, ctx) だけ。stripe SDK はこのパッケージの外では使えない（CI G22）。段階 1 は請求書払い（D-002・D-075.4）。 |
| `@kaname/config` | 起動時のブート設定（例外 X-002：process.env をここだけが読む）。1 回だけ読み、型付きで配る。顧客の資格情報は絶対に扱わない（それは関門 C8）。 |
| `@kaname/contracts` | 契約（OpenAPI）と生成型。信頼源は 08_api/openapi.yaml。types.ts と registry.ts は scripts/ci/contract.mjs gen が生成する（手で直さない）。 |
| `@kaname/db` | 関門 C2（永続化）の置き場。実体（repository・接続プール・RLS の SET LOCAL）は T-F-02／T-F-03。 |
| `@kaname/errors` | エラーは正本（errors.json）から引く。文言と次の一手をコードに書かない。出せないエラーはデッドコード（ci:errors-used が数える）。D-069。 |
| `@kaname/gateways` |  |
| `@kaname/llm` | 関門 C3 モデル呼び出し：LLM を呼ぶ唯一の入口 llm.invoke(request, ctx)。各社 SDK はこのパッケージの外では import できない（CI G18）。 |
| `@kaname/notify` | 関門 C6 通知送出：notify(event, audience, ctx) だけ。メール／チャット／プッシュの SDK はこのパッケージの外では使えない（CI G21）。 |
| `@kaname/runtime` | 関門 C5 プロセス起動：runProcess(spec, ctx) だけ。child_process はこのパッケージの外では使えない（CI G20）。 |
| `@kaname/secrets` | 関門 C8 秘密の読み出し：secrets.resolve(ref, ctx) だけ。Infisical SDK と業務ロジックからの process.env はこのパッケージの外では使えない（CI G23。起動設定は例外 X-002）。 |
| `@kaname/storage` | 関門 C4 ファイル／オブジェクト：objectStore.<op>(ref, ctx) だけ。fs／S3 SDK はこのパッケージの外では使えない（CI G19。Bridge の作業フォルダは例外 X-001）。 |

## 画面の部品

| ファイル | 出すもの | 何をするか |
|---|---|---|
| `apps/web/components/k/button` | Button | ボタン（K-24・正本 components.button-*）。1 画面に主ボタン（primary）は 1 つ。danger は取り消せない操作 |
| `apps/web/components/k/field` | TextField, TextArea, PasswordField | 入力（K-24・正本 components.input）。見出し・説明・理由（422 の項目ごとの理由）を 1 つの組にする（Base UI Field） |
| `apps/web/components/k/select` | Select | 選ぶ（K-24 の前の名前のまま・K-1441）。中は共通の選ぶ欄 KSelect（K-1435・字だけの顔 plain）を 1 つ描く（D-128.191・要望 R3）。 |
| `apps/web/components/k/kselect` | KSelect | 選ぶ欄（v1.0.4・K-1435・D-128.191・要望 R3）。全部のプルダウンをこれ 1 つにする（状態・担当者・優先度・種別・節目・グループ・並べ方 …）。 |
| `apps/web/components/k/choice` | Checkbox, Radio, RadioGroup | 丸い選択・四角い選択（K-642・正本 components.choice・choice-box）。画面はネイティブの丸・四角を直に書かず、ここだけを使う |
| `apps/web/components/k/menu` | Menu, MenuTrigger, MenuPopup, MenuItem | メニューの型（K-369・Base UI Menu）。開くボタン 1 つと、開いた箱の中の項目の並び（行の「…」など）。 |
| `apps/web/components/k/table` | Table | 表（K-24）。1 行 36px（D-128.13）。見出しの行は th（scope 付き）、表の名前は caption（読み上げが表の中身を言える） |
| `apps/web/components/k/badge` | Badge | 札（K-24・D-052）。状態は淡い面と濃い文字の対。色だけで意味を伝えない（文字を必ず持つ） |
| `apps/web/components/k/tabs` | Tabs | タブ（K-24・Base UI Tabs）。←→ で移り、選んだタブの中身だけを出す（読み上げは tablist / tab / tabpanel） |
| `apps/web/components/k/notice` | Callout, Toaster, dismissNotify, notify, useNotify | 知らせ（K-24）。2 つ： |
| `apps/web/components/k/dialog` | Dialog, Confirm | ダイアログ（K-24・Base UI Dialog）。開くと中に動き、Esc で閉じ、閉じると押した所に戻る（Base UI が持つ） |
| `apps/web/components/k/theme` | ThemeSwitch, applyTheme | 見た目の切り替え（D-128.55）。押すとその場で <html data-theme> を替え、cookie に残す（次に開いたときもサーバーが同じ見た目で出す） |
| `apps/web/components/k/shell` | Shell | 外枠（K-25・キャンバスの左のバー・上の帯・右のパネル・スマホの下のタブ）。新しい画面は全部この中に置く |
| `apps/web/components/k/nav-model` | navFor | 外枠の並べ方（K-25）。中身は全部 flow.json から生成した lib/nav.ts（G27 が最新かを見る）。画面ごとに手で並べない（screen-derivation §6） |
| `apps/web/components/k/states` | Empty, Loading, BrandLoading, ErrorState, NoAccess, ErrorPage, OfflineBanner, useOnline | 4 つの状態（空・読み込み中・失敗・権限が無い）とエラーの 1 件（K-26・D-069）。どの画面でも同じ形で出す |
| `apps/web/components/k/skeleton` | LoadingBody, NavSkel, PageLoading, SkelBar | 読み込み中の形（v1.0.4 の下絵・R9・R13）。どの頁でも同じ 1 つの仕組みで、まっさらな画面にしない： |
| `apps/web/components/k/error-of` | PAGE_ERROR, errorCodeOf, errorText | どのエラーを出すか（K-26・D-069）。文言は正本（07_qa/test-specs/errors.json → @kaname/errors/catalog）の 1 件だけ。画面で文言を作らない |
| `apps/web/components/k/page` | PageBody, PageHeader, Section, Prose, TextLink, Row | ページの型（K-217・D-143.3）。見た目は page.css（キャンバスの実測）。どれもクラスの名前を出すだけの薄い部品。 |
| `apps/web/components/k/me-sub` | MeSub | 自分の設定の第 2 ナビ（K-220・キャンバス MePC の aside.kn-sub）。自分の設定の画面の本文の中に、本文の箱の左に置く。 |
| `apps/web/components/k/band` | Band, BandCaution, BandLine, NoticeBox | 詳細の帯の箱（K-227・正本 components.band-*・キャンバス TicketDetail の main article [role="status"]）。 |
| `apps/web/components/k/doc-tools` | DocTools, DOC_TOOL_ITEMS | 本文の道具の帯（K-226・正本 components.doc-toolbar・doc-tool・キャンバス TicketDetail・Create）。 |
| `apps/web/components/k/search-field` | SearchField | 探す欄の型（段 9・代表の直し 2026-11-20）。虫眼鏡と入力を 1 つの枠に入れ、焦点が中に入ったら枠全体に輪を出す（:focus-within）。 |
| `apps/web/components/k/use-live-query` | useLiveQuery, LIVE_QUERY_WAIT_MS | 打ちながら絞る欄の動き（v1.0.4 の要望 R1・PM の決め 2026-12-02・K-1398）。探す欄はどれもこの 1 つを使う（design-system §10）。 |
| `apps/web/components/k/chip` | Chip, Avatar, Face, PersonTag | 色の札と人の丸（v1.0.4・K-1434・D-128.190）。状態・種別・優先度・節目・人を、どこでも同じ形で出す（選ぶ欄の中・選んだ形・一覧の札）。 |
| `apps/web/components/k/date-field` | DateField | 日付を選ぶ欄（v1.0.4・K-1436・D-128.192・要望 R4）。開始日・期限の欄。押すと小窓くらいの大きさのカレンダーが欄の下に重なって開く。 |
| `apps/web/components/k/leave-guard` | useLeaveGuard | 書きかけのまま離れるときの確かめ（K-1471・D-128.181）。頁の中の移り（リンク・戻る・外枠の移り）は共通の確かめの小窓（Confirm）、 |

## DB の表（境目と骨格）

| 表 | 区分 | 書く流れ | 読む流れ | 境目 |
|---|---|---|---|---|
| `abilities` | internal |  |  |  |
| `account_events` | skeleton | F10,F12 |  | ○ |
| `action_runs` | skeleton | F5,F7 |  | ○ |
| `approvals` | skeleton | F5 |  |  |
| `artifact_versions` | skeleton |  | F4 |  |
| `artifacts` | skeleton |  | F4 |  |
| `attachments` | skeleton | F11,F12,F4 | F5 | ○ |
| `audit_events` | skeleton |  | F10 |  |
| `bridge_job_events` | skeleton | F5 |  |  |
| `bridge_jobs` | skeleton | F11,F3,F5 |  | ○ |
| `bridge_pairing_codes` | skeleton | F3 |  |  |
| `client_request_messages` | skeleton |  |  |  |
| `client_requests` | skeleton | F11 |  |  |
| `clones` | skeleton |  | F5 |  |
| `conversations` | skeleton | F4,F5 |  | ○ |
| `credentials` | skeleton | F3 |  |  |
| `custom_field_kinds` | skeleton |  |  |  |
| `custom_fields` | skeleton | F9 | F4 | ○ |
| `distribution_versions` | internal |  |  |  |
| `distributions` | skeleton | F12 |  |  |
| `error_events` | internal |  |  |  |
| `export_jobs` | skeleton |  |  |  |
| `guest_group_members` | skeleton |  |  |  |
| `guest_groups` | skeleton |  |  |  |
| `handover_rules` | skeleton |  | F8 |  |
| `inquiries` | skeleton | F12 |  |  |
| `invitations` | skeleton | F1,F10,F2 |  | ○ |
| `invoices` | skeleton | F12 |  |  |
| `kaname_auth` | internal |  |  |  |
| `knowledge_breaches` | skeleton |  |  |  |
| `knowledge_folders` | skeleton | F9 |  |  |
| `knowledge_limits` | skeleton |  |  |  |
| `knowledge_page_versions` | skeleton | F9 |  |  |
| `knowledge_pages` | skeleton | F9 |  |  |
| `knowledge_requests` | skeleton | F9 |  |  |
| `knowledge_shares` | skeleton | F9 |  |  |
| `layers` | skeleton | F10 |  |  |
| `login_attempts` | internal |  |  |  |
| `member_email_changes` | internal |  |  |  |
| `member_kinds` | internal |  |  |  |
| `members` | skeleton | F10 | F12,F4 | ○ |
| `messages` | skeleton | F11,F12,F4,F5 |  | ○ |
| `notice_deliveries` | skeleton | F12 |  |  |
| `notice_updates` | internal |  |  |  |
| `notices` | skeleton | F12 | F11 | ○ |
| `notification_settings` | skeleton | F10 |  |  |
| `notifications` | skeleton | F7 |  |  |
| `operations` | skeleton |  | F12 |  |
| `ops_audit_events` | skeleton |  | F12 |  |
| `ops_invoice_templates` | skeleton | F12 |  |  |
| `ops_members` | skeleton | F12 |  |  |
| `ops_plan_proposals` | skeleton | F12 |  |  |
| `ops_setup_links` | internal |  |  |  |
| `payments` | skeleton | F12 |  |  |
| `permissions` | skeleton | F10 |  |  |
| `plan_versions` | internal |  |  |  |
| `plans` | skeleton |  | F12 |  |
| `reference_logs` | skeleton |  | F4 |  |
| `saved_views` | skeleton | F7 |  |  |
| `schema_migrations` | internal |  |  |  |
| `scope_memberships` | skeleton | F10 |  |  |
| `scopes` | skeleton | F10 |  |  |
| `security_events` | skeleton | F1,F10,F12 |  | ○ |
| `sessions` | skeleton | F1,F10,F12,F3 |  | ○ |
| `status_incidents` | skeleton | F12 | F1 | ○ |
| `subscriptions` | skeleton | F12 |  |  |
| `support_access_grants` | skeleton | F12 |  |  |
| `target_kinds` | internal |  |  |  |
| `tenant_distributions` | skeleton | F9 |  |  |
| `tenant_memberships` | skeleton | F10,F4 |  | ○ |
| `tenants` | skeleton | F10 | F12 | ○ |
| `terms_consents` | skeleton | F1 |  |  |
| `terms_versions` | skeleton |  | F1 |  |
| `test_specs` | skeleton | F4 |  |  |
| `ticket_decisions` | skeleton | F6 |  |  |
| `ticket_drafts` | internal |  |  |  |
| `ticket_drafts_used` | internal |  |  |  |
| `ticket_field_values` | skeleton |  |  |  |
| `ticket_guest_shares` | skeleton | F11 |  |  |
| `ticket_handovers` | skeleton | F8 |  |  |
| `ticket_imports` | skeleton | F4 |  |  |
| `ticket_kinds` | skeleton | F9 | F4 | ○ |
| `ticket_links` | skeleton | F4 |  |  |
| `ticket_messages` | skeleton | F11,F4,F6 |  | ○ |
| `ticket_milestones` | skeleton | F9 |  |  |
| `ticket_priorities` | skeleton | F9 |  |  |
| `ticket_section_versions` | skeleton |  | F4 |  |
| `ticket_sections` | skeleton | F4 |  |  |
| `ticket_stages` | skeleton | F9 | F4 | ○ |
| `ticket_thread_seen` | internal |  |  |  |
| `tickets` | skeleton | F3,F4,F5,F6,F7 | F11,F8 | ○ |

凍結の表（72）：`acceptances`・`account_event_items`・`agent_usage_snapshots`・`ai_employees`・`billing_events`・`bridge_job_states`・`bridge_pairings`・`checks`・`class_axes`・`class_values`・`client_contacts`・`client_groups`・`clients`・`credential_kinds`・`daily_plans`・`disclosure_versions`・`duties`・`duty_versions`・`erasure_certificates`・`goal_allocations`・`goal_contributions`・`goal_kinds`・`goal_versions`・`goals`・`hypotheses`・`imports`・`integrations`・`kind_sections`・`knowledge_links`・`learned_procedures`・`learning_candidates`・`ledger_definitions`・`ledger_fields`・`ledger_records`・`ledger_stages`・`ledger_views`・`llm_capabilities`・`llm_routes`・`measures`・`memories`・`memory_digests`・`memory_kinds`・`memory_proposals`・`notification_preferences`・`payment_methods`・`permission_rules`・`plan_change_requests`・`policies`・`procedure_steps`・`push_devices`・`retention_holds`・`review_requests`・`revoke_reasons`・`role_bundle_defaults`・`rollup_kinds`・`service_registry`・`service_registry_versions`・`service_requests`・`session_kinds`・`setup_steps`・`skill_attachments`・`skill_test_runs`・`skill_versions`・`skills`・`subprocessors`・`task_handovers`・`tasks`・`ticket_class_values`・`triggers`・`units`・`usage_meters`・`validations`

## API の口

| 口 | 道 | 何をするか | 流れ | 状態 | 持ち主のチケット |
|---|---|---|---|---|---|
| `acceptInvitation` | POST /api/v1/auth/invitations/:token/accept | 作成・実行（auth）— 招待を受けて参加する（今のアカウントで別のテナントにも）／規約に同意する（どの版に同意したかが残る） | F1,F2 | 作った | K-332 |
| `confirmInvitationJoin` | POST /api/v1/auth/invitations/confirm | 作成・実行（auth）— 招待を受けて参加する（今のアカウントで別のテナントにも）／規約に同意する（どの版に同意したかが残る） | F1,F2 | 契約だけ（501） | K-422 |
| `requestPasswordReset` | POST /api/v1/auth/password/forgot | 作成・実行（auth）— パスワードを再設定する | F1 | 作った | K-313 |
| `resetPassword` | POST /api/v1/auth/password/reset | 作成・実行（auth）— パスワードを再設定する | F1 | 作った | K-314 |
| `requestAdminRecovery` | POST /api/v1/auth/recovery/admin-request | 作成・実行（auth）— ログインする（パスキー／パスワード＋2 段階） | F1 | 契約だけ（501） | K-305 |
| `getServiceStatus` | GET /api/v1/auth/service-status | 取得（auth）— ログインする（パスキー／パスワード＋2 段階）／ログインできない・困ったときに、自分で解くか運営に聞く | F1 | 作った | K-307 |
| `signInWithPassword` | POST /api/v1/auth/sign-in | 作成・実行（auth）— ログインする（パスキー／パスワード＋2 段階） | F1 | 作った | K-301 |
| `signOut` | POST /api/v1/auth/sign-out | 作成・実行（auth）— ログインする（パスキー／パスワード＋2 段階） | F1 | 作った | K-306 |
| `createSignup` | POST /api/v1/auth/sign-up | 作成・実行（auth）— アカウントを作る（会社名が空なら本人の名前で個人のテナン／規約に同意する（どの版に同意したかが残る） | F1 | 作った | K-51 |
| `resendSignupEmail` | POST /api/v1/auth/sign-up/resend | 作成・実行（auth）— アカウントを作る（会社名が空なら本人の名前で個人のテナン | F1 | 作った | K-51 |
| `getSignupStatus` | GET /api/v1/auth/sign-up/status | 取得（auth）— アカウントを作る（会社名が空なら本人の名前で個人のテナン | F1 | 作った | K-51 |
| `verifySignup` | POST /api/v1/auth/sign-up/verify | 作成・実行（auth）— メールを確認して本人だと示す | F1 | 契約だけ（501） | K-52 |
| `stepUp` | POST /api/v1/auth/step-up | 作成・実行（auth）— ログインする（パスキー／パスワード＋2 段階） | F1 | 作った | K-19 |
| `consentToTerms` | POST /api/v1/auth/terms/consent | 作成・実行（auth）— 規約に同意する（どの版に同意したかが残る） | F1 | 作った | K-53 |
| `getCurrentTerms` | GET /api/v1/auth/terms/current | 取得（auth）— 規約に同意する（どの版に同意したかが残る） | F1 | 作った | K-53 |
| `verifySignInCode` | POST /api/v1/auth/two-factor/verify | 作成・実行（auth）— ログインする（パスキー／パスワード＋2 段階） | F1 | 作った | K-302 |
| `renamePasskey` | PATCH /api/v1/me/passkeys/:id | 更新（me）— パスキーを設定する（パスワードの人は 2 段階認証を設定 | F1 | 作った | K-309 |
| `deletePasskey` | DELETE /api/v1/me/passkeys/:id | 削除（me）— パスキーを設定する（パスワードの人は 2 段階認証を設定 | F1 | 作った | K-309 |
| `setMyPassword` | POST /api/v1/me/password | 作成・実行（me）— パスキーを設定する（パスワードの人は 2 段階認証を設定 | F1 | 作った | K-312 |
| `changePassword` | PATCH /api/v1/me/password | 更新（me）— パスキーを設定する（パスワードの人は 2 段階認証を設定 | F1 | 作った | K-312 |
| `getMySecurity` | GET /api/v1/me/security | 取得（me）— 2段階認証を設定する／パスキーを設定する（パスワードの人は 2 段階認証を設定 | F1 | 作った | K-308 |
| `listAuditEvents` | GET /api/v1/audit_events | 取得（audit_events）— 会社の記録を新しい順に読む（札・人・チケット・期間で絞る・50 件ずつ。会社全体は管理者・マネージャーは自分のグループの分） | F10 | 作った | K-823 |
| `listGuestGroups` | GET /api/v1/guest-groups | 取得（guest-groups）— 人を招く（層・権限の束） | F10 | 作った | K-876 |
| `createGuestGroup` | POST /api/v1/guest-groups | 作成・実行（guest-groups）— 人を招く（層・権限の束） | F10 | 作った | K-876 |
| `updateGuestGroup` | PATCH /api/v1/guest-groups/:id | 更新（guest-groups）— 人を招く（層・権限の束） | F10 | 作った | K-927 |
| `deleteGuestGroup` | DELETE /api/v1/guest-groups/:id | 削除（guest-groups）— 人を招く（層・権限の束） | F10 | 作った | K-927 |
| `createInvitations` | POST /api/v1/invitations | 作成・実行（invitations）— 人を招く（層・権限の束） | F10 | 作った | K-70,K-419 |
| `revokeInvitation` | DELETE /api/v1/invitations/:id | 削除（invitations）— 人を招く（層・権限の束） | F10 | 作った | K-70,K-807 |
| `resendInvitation` | POST /api/v1/invitations/:id/resend | 作成・実行（invitations）— 人を招く（層・権限の束） | F10 | 作った | K-70,K-807 |
| `createInvitationLink` | POST /api/v1/invitations/link | 作成・実行（invitations）— 人を招く（層・権限の束） | F10 | 作った | K-70,K-421 |
| `listLayers` | GET /api/v1/layers | 取得（layers）— 層の名前と並びを見る（order_no の順・消した層を含まない・層に入っているグループの数） | F10 | 作った | K-70,K-803 |
| `createLayer` | POST /api/v1/layers | 作成・実行（layers）— グループを作る・直す（メンバーの中） | F10 | 作った | K-70,K-803 |
| `updateLayer` | PATCH /api/v1/layers/:id | 更新（layers）— グループを作る・直す（メンバーの中） | F10 | 作った | K-70,K-803 |
| `getMe` | GET /api/v1/me | 取得（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-833 |
| `updateMe` | PATCH /api/v1/me | 更新（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-833 |
| `uploadAvatar` | POST /api/v1/me/avatar | 作成・実行（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-834 |
| `requestEmailChange` | POST /api/v1/me/email-change | 作成・実行（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-835 |
| `verifyEmailChange` | POST /api/v1/me/email-change/verify | 作成・実行（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-835 |
| `listMyInvitations` | GET /api/v1/me/invitations | 取得（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-851 |
| `getNotificationSettings` | GET /api/v1/me/notification-settings | 取得（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-837 |
| `updateNotificationSettings` | PATCH /api/v1/me/notification-settings | 更新（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-837 |
| `copyNotificationSettings` | POST /api/v1/me/notification-settings/copy | 作成・実行（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-837 |
| `listMySessions` | GET /api/v1/me/sessions | 取得（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-836 |
| `revokeMySession` | DELETE /api/v1/me/sessions/:id | 削除（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-836 |
| `revokeOtherSessions` | POST /api/v1/me/sessions/revoke-others | 作成・実行（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-836 |
| `listSetupTasks` | GET /api/v1/me/setup-tasks | 取得（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-250 |
| `dismissSetupTasks` | POST /api/v1/me/setup-tasks/dismiss | 作成・実行（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-250 |
| `leaveWorkspace` | DELETE /api/v1/me/workspaces/:id | 削除（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-838 |
| `switchWorkspace` | POST /api/v1/me/workspaces/:id/switch | 作成・実行（me）— 自分のアカウント・端末・テナント・使用量を整える | F10 | 作った | K-70,K-851 |
| `getMember` | GET /api/v1/members/:id | 取得（members）— メンバーの所属（兼務）・権限を決める | F10 | 作った | K-810 |
| `updateMemberGroups` | PATCH /api/v1/members/:id/groups | 更新（members）— メンバーの所属（兼務）・権限を決める | F10 | 作った | K-812 |
| `removeMember` | POST /api/v1/members/:id/remove | 作成・実行（members）— 抜ける人の依存を片付ける | F10 | 作った | K-816,K-848 |
| `previewMemberRemoval` | GET /api/v1/members/:id/remove-preview | 取得（members）— 抜ける人の依存を片付ける | F10 | 作った | K-815 |
| `resumeMember` | POST /api/v1/members/:id/resume | 作成・実行（members）— 抜ける人の依存を片付ける | F10 | 作った | K-814 |
| `updateMemberRole` | PATCH /api/v1/members/:id/role | 更新（members）— メンバーの所属（兼務）・権限を決める | F10 | 作った | K-70,K-811 |
| `suspendMember` | POST /api/v1/members/:id/suspend | 作成・実行（members）— 抜ける人の依存を片付ける | F10 | 作った | K-814 |
| `listScopes` | GET /api/v1/scopes | 取得（scopes）— グループを作る・直す（メンバーの中） | F10 | 作った | K-60 |
| `createScope` | POST /api/v1/scopes | 作成・実行（scopes）— グループを作る・直す（メンバーの中） | F10 | 作った | K-70,K-802 |
| `updateScope` | PATCH /api/v1/scopes/:id | 更新（scopes）— グループを作る・直す（メンバーの中） | F10 | 作った | K-70,K-804 |
| `getWorkspaceSettings` | GET /api/v1/workspace | 取得（workspace）— 会社の設定を決める | F10 | 作った | K-827 |
| `updateWorkspace` | PATCH /api/v1/workspace | 更新（workspace）— 会社の設定を決める | F10 | 作った | K-827 |
| `requestWorkspaceDeletion` | POST /api/v1/workspace/deletion | 作成・実行（workspace）— 会社の設定を決める | F10 | 作った | K-830 |
| `cancelWorkspaceDeletion` | DELETE /api/v1/workspace/deletion | 削除（workspace）— 会社の設定を決める | F10 | 作った | K-830 |
| `uploadWorkspaceLogo` | POST /api/v1/workspace/logo | 作成・実行（workspace）— 会社の設定を決める | F10 | 作った | K-828 |
| `getWorkspaceMembers` | GET /api/v1/workspace/members | 取得（workspace）— 人を招く（層・権限の束） | F10 | 作った | K-70,K-419 |
| `updateWorkspacePermissions` | PATCH /api/v1/workspace/permissions | 更新（workspace）— 会社の設定を決める | F10 | 作った | K-829 |
| `reportClientRequestDraft` | POST /api/v1/bridge/jobs/:id/client-request-draft | 作成・実行（bridge）— 届いた依頼を受けてチケットにする／断る | F11 | 契約だけ（501） | K-897 |
| `listClientRequests` | GET /api/v1/client_requests | 取得（client_requests）— 届いた依頼を受けてチケットにする／断る | F11 | 作った | K-892 |
| `getClientRequest` | GET /api/v1/client_requests/:id | 取得（client_requests）— 届いた依頼を受けてチケットにする／断る | F11 | 作った | K-892 |
| `updateClientRequest` | PATCH /api/v1/client_requests/:id | 更新（client_requests）— 届いた依頼を受けてチケットにする／断る | F11 | 作った | K-893 |
| `acceptClientRequest` | POST /api/v1/client_requests/:id/accept | 作成・実行（client_requests）— 届いた依頼を受けてチケットにする／断る | F11 | 契約だけ（501） | K-894 |
| `declineClientRequest` | POST /api/v1/client_requests/:id/decline | 作成・実行（client_requests）— 届いた依頼を受けてチケットにする／断る | F11 | 契約だけ（501） | K-895 |
| `requestClientRequestDraft` | POST /api/v1/client_requests/:id/draft | 作成・実行（client_requests）— 届いた依頼を受けてチケットにする／断る | F11 | 契約だけ（501） | K-896 |
| `replyToClientRequest` | POST /api/v1/client_requests/:id/reply | 作成・実行（client_requests）— 届いた依頼を受けてチケットにする／断る | F11 | 作った | K-893 |
| `getPortalHome` | GET /api/v1/portal | 取得（portal）— 見せてもらったチケットを見る | F11 | 作った | K-906 |
| `uploadPortalAttachment` | POST /api/v1/portal/attachments | 作成・実行（portal）— 依頼を出す・やり取りする | F11 | 作った | K-909 |
| `listPortalNotices` | GET /api/v1/portal/notices | 取得（portal）— 見せてもらったチケットを見る | F11 | 作った | K-906 |
| `createPortalRequest` | POST /api/v1/portal/requests | 作成・実行（portal）— 依頼を出す・やり取りする | F11 | 作った | K-907 |
| `getPortalRequest` | GET /api/v1/portal/requests/:id | 取得（portal）— 依頼を出す・やり取りする | F11 | 作った | K-907 |
| `postPortalRequestMessage` | POST /api/v1/portal/requests/:id/messages | 作成・実行（portal）— 依頼を出す・やり取りする | F11 | 作った | K-908 |
| `askPortalRequestQuestions` | POST /api/v1/portal/requests/questions | 作成・実行（portal）— 依頼を出す・やり取りする | F11 | 作った | K-910 |
| `getPortalTicket` | GET /api/v1/portal/tickets/:id | 取得（portal）— 見せてもらったチケットを見る | F11 | 作った | K-906 |
| `postPortalTicketMessage` | POST /api/v1/portal/tickets/:id/messages | 作成・実行（portal）— 見せてもらったチケットを見る | F11 | 作った | K-882 |
| `listTicketGuestShares` | GET /api/v1/tickets/:id/guest-shares | 取得（tickets）— チケットをゲストのグループに見せる | F11 | 作った | K-881 |
| `updateTicketGuestShares` | PATCH /api/v1/tickets/:id/guest-shares | 更新（tickets）— チケットをゲストのグループに見せる | F11 | 作った | K-881 |
| `startOpsSetup` | POST /api/v1/auth/ops-setup | 作成・実行（auth）— 運営の人を足し、できることを決める | F12 | 契約だけ（501） | K-945 |
| `listMyInquiries` | GET /api/v1/inquiries | 取得（inquiries）— 自分の問い合わせ（新しい順・返事ありの印つき） | F12 | 作った | K-72,K-951 |
| `createInquiry` | POST /api/v1/inquiries | 作成・実行（inquiries）— 運営に問い合わせる | F12 | 作った | K-72,K-949 |
| `getMyInquiry` | GET /api/v1/inquiries/:id | 取得（inquiries）— 運営に問い合わせる | F12 | 作った | K-72,K-951 |
| `postInquiryMessage` | POST /api/v1/inquiries/:id/messages | 作成・実行（inquiries）— 運営に問い合わせる | F12 | 作った | K-72,K-952 |
| `resolveMyInquiry` | POST /api/v1/inquiries/:id/resolve | 作成・実行（inquiries）— 運営に問い合わせる | F12 | 作った | K-72,K-952 |
| `uploadInquiryAttachment` | POST /api/v1/inquiries/attachments | 作成・実行（inquiries）— 運営に問い合わせる | F12 | 作った | K-72,K-950 |
| `downloadInvoicePdf` | GET /api/v1/invoices/:id/pdf | 取得（invoices）— プラン・利用量・請求書を見る | F12 | 作った | K-72,K-958 |
| `listNotices` | GET /api/v1/notices | 取得（notices）— 自分に届いたお知らせを新しい順に読む（本文と障害の続報まで・1 件を開く口は無い） | F12 | 作った | K-72,K-954 |
| `markNoticeRead` | POST /api/v1/notices/:id/read | 作成・実行（notices）— お知らせを見る | F12 | 作った | K-72,K-954 |
| `listOpsInquiries` | GET /api/v1/ops/inquiries | 取得（inquiries）— 運営の受信箱（箱と何について で絞る・数は getOpsShell） | F12 | 作った | K-973 |
| `getOpsInquiry` | GET /api/v1/ops/inquiries/:id | 取得（ops）— 問い合わせに答える | F12 | 作った | K-973 |
| `updateOpsInquiry` | PATCH /api/v1/ops/inquiries/:id | 更新（ops）— 問い合わせに答える | F12 | 作った | K-974 |
| `addOpsInquiryNote` | POST /api/v1/ops/inquiries/:id/notes | 作成・実行（ops）— 問い合わせに答える | F12 | 作った | K-975 |
| `replyOpsInquiry` | POST /api/v1/ops/inquiries/:id/replies | 作成・実行（ops）— 問い合わせに答える | F12 | 作った | K-975 |
| `getOpsInvoiceTemplate` | GET /api/v1/ops/invoice-template | 取得（ops）— 請求書を出し、入金を記録する | F12 | 作った | K-72,K-1107 |
| `updateOpsInvoiceTemplate` | PUT /api/v1/ops/invoice-template | 置き換え（ops）— 請求書を出し、入金を記録する | F12 | 作った | K-72,K-1107 |
| `listOpsInvoices` | GET /api/v1/ops/invoices | 取得（invoices）— 運営が月ごとの請求書を見る（お支払い待ち・払われた・期限を過ぎた・入金の並びつき） | F12 | 作った | K-983 |
| `recordPayment` | POST /api/v1/ops/invoices/:id/payments | 作成・実行（ops）— 請求書を出し、入金を記録する | F12 | 作った | K-982 |
| `issueOpsInvoices` | POST /api/v1/ops/invoices/issue | 作成・実行（ops）— 請求書を出し、入金を記録する | F12 | 作った | K-981 |
| `listOpsMembers` | GET /api/v1/ops/members | 取得（ops_members）— 生きている運営の人を作った順に見る（できること・パスキー・自分・最後の 1 人の印） | F12 | 作った | K-985 |
| `addOpsMember` | POST /api/v1/ops/members | 作成・実行（ops）— 運営の人を足し、できることを決める | F12 | 作った | K-985 |
| `updateOpsMemberCaps` | PATCH /api/v1/ops/members/:id | 更新（ops）— 運営の人を足し、できることを決める | F12 | 作った | K-1009 |
| `removeOpsMember` | DELETE /api/v1/ops/members/:id | 削除（ops）— 運営の人を足し、できることを決める | F12 | 作った | K-1009 |
| `listOpsNotices` | GET /api/v1/ops/notices | 取得（notices）— 運営のお知らせを新しい順に見る（下書き・予定・出した・直った） | F12 | 作った | K-977 |
| `createOpsNotice` | POST /api/v1/ops/notices | 作成・実行（ops）— お知らせを出す | F12 | 作った | K-1014 |
| `getOpsNotice` | GET /api/v1/ops/notices/:id | 取得（ops）— お知らせを出す | F12 | 作った | K-977 |
| `updateOpsNotice` | PATCH /api/v1/ops/notices/:id | 更新（ops）— お知らせを出す | F12 | 作った | K-1014 |
| `publishOpsNotice` | POST /api/v1/ops/notices/:id/publish | 作成・実行（ops）— お知らせを出す | F12 | 作った | K-978 |
| `addIncidentUpdate` | POST /api/v1/ops/notices/:id/updates | 作成・実行（ops）— お知らせを出す | F12 | 作った | K-979 |
| `listOperations` | GET /api/v1/ops/operations | 取得（ops）— 操作の版を見る（読むだけ） | F12 | 作った | K-72,K-1010 |
| `closePeek` | DELETE /api/v1/ops/peeks/:id | 削除（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-969 |
| `listPlanHistory` | GET /api/v1/ops/plan_history | 取得（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-987 |
| `listPlanProposals` | GET /api/v1/ops/plan_proposals | 取得（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-987 |
| `createPlanProposal` | POST /api/v1/ops/plan_proposals | 作成・実行（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-988 |
| `updatePlanProposal` | PATCH /api/v1/ops/plan_proposals/:id | 更新（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-988 |
| `decidePlanProposal` | POST /api/v1/ops/plan_proposals/:id/decide | 作成・実行（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-990 |
| `getPlanProposalImpact` | GET /api/v1/ops/plan_proposals/:id/impact | 取得（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-989 |
| `returnPlanProposal` | POST /api/v1/ops/plan_proposals/:id/return | 作成・実行（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-990 |
| `submitPlanProposal` | POST /api/v1/ops/plan_proposals/:id/submit | 作成・実行（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-988 |
| `listOpsPlans` | GET /api/v1/ops/plans | 取得（ops）— プランの値段・中身を変える案を作り、別の人が決める | F12 | 作った | K-72,K-987 |
| `listOpsPwned` | GET /api/v1/ops/pwned | 取得（security_events）— 照合が使えなかった登録の会社を新しい順に見る（日時・ワークスペース・人・件数。確かめていない会社だけ） | F12 | 作った | K-72,K-995 |
| `ackOpsPwnedPending` | POST /api/v1/ops/pwned/pending/ack | 作成・実行（ops）— パスワードの照合が使えなかった登録を確かめる（件数・一覧 | F12 | 作った | K-72,K-1110 |
| `getOpsShell` | GET /api/v1/ops/shell | 取得（ops）— 各ワークスペースの様子を見る（気にかける） | F12 | 作った | K-963 |
| `listOpsTemplates` | GET /api/v1/ops/templates | 取得（distributions）— 運営のひな形（種別・状態・項目）を決まった並びで見る（今の版・使っている会社の数・知らせた会社のうち変えた数） | F12 | 作った | K-72,K-992 |
| `getOpsTemplate` | GET /api/v1/ops/templates/:id | 取得（ops）— ひな形（層・マスタ）を作って配る | F12 | 作った | K-72,K-992 |
| `releaseOpsTemplate` | POST /api/v1/ops/templates/:id/versions | 作成・実行（ops）— ひな形（層・マスタ）を作って配る | F12 | 作った | K-72,K-1010 |
| `listOpsWorkspaces` | GET /api/v1/ops/workspaces | 取得（tenants）— 全社の一覧（名前・管理者のメールで探す・気にかける／止めている／やめる手続き中・プランで絞る・数と種類だけ。上の数は getOpsShell） | F12 | 作った | K-963 |
| `getOpsWorkspace` | GET /api/v1/ops/workspaces/:id | 取得（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-966 |
| `listOpsWorkspaceAudit` | GET /api/v1/ops/workspaces/:id/audit | 取得（ops_audit_events）— 1 社についての運営の人の操作の記録（新しい順・期間で絞る・既定 50 件・100 件まで） | F12 | 作った | K-1011 |
| `getOpsWorkspaceBilling` | GET /api/v1/ops/workspaces/:id/billing | 取得（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-968 |
| `listOpsWorkspaceInquiries` | GET /api/v1/ops/workspaces/:id/inquiries | 取得（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-1011 |
| `listOpsWorkspaceMembers` | GET /api/v1/ops/workspaces/:id/members | 取得（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-966 |
| `resendOpsVerification` | POST /api/v1/ops/workspaces/:id/members/:mid/resend-verification | 作成・実行（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-967 |
| `sendWorkspaceNotice` | POST /api/v1/ops/workspaces/:id/notices | 作成・実行（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-978 |
| `openPeek` | POST /api/v1/ops/workspaces/:id/peeks | 作成・実行（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-969 |
| `changeOpsWorkspacePlan` | POST /api/v1/ops/workspaces/:id/plan | 作成・実行（ops）— ワークスペースの 1 社を扱う（いまの状態・メンバー・プ | F12 | 作った | K-968 |
| `ackOpsPwned` | POST /api/v1/ops/workspaces/:id/pwned/ack | 作成・実行（ops）— パスワードの照合が使えなかった登録を確かめる（件数・一覧 | F12 | 作った | K-72,K-995 |
| `resumeWorkspace` | POST /api/v1/ops/workspaces/:id/resume | 作成・実行（ops）— ワークスペースを止める・再開する（理由・先に知らせる） | F12 | 作った | K-970 |
| `stopWorkspace` | POST /api/v1/ops/workspaces/:id/stop | 作成・実行（ops）— ワークスペースを止める・再開する（理由・先に知らせる） | F12 | 作った | K-970 |
| `getServiceStatusForMember` | GET /api/v1/service-status | 取得（service-status）— お知らせを見る | F12 | 作った | K-72,K-955 |
| `getBilling` | GET /api/v1/workspace/billing | 取得（workspace）— プラン・利用量・請求書を見る | F12 | 作った | K-72,K-958 |
| `updateBillingContact` | PATCH /api/v1/workspace/billing-contact | 更新（workspace）— プラン・利用量・請求書を見る | F12 | 作った | K-72,K-959 |
| `changePlan` | POST /api/v1/workspace/plan | 作成・実行（workspace）— プラン・利用量・請求書を見る | F12 | 作った | K-72,K-961 |
| `listWorkspacePlans` | GET /api/v1/workspace/plans | 取得（workspace）— プラン・利用量・請求書を見る | F12 | 作った | K-72,K-961 |
| `getInvitation` | GET /api/v1/auth/invitations/:token | 取得（auth）— 招待を受けて参加する（今のアカウントで別のテナントにも） | F2 | 作った | K-331 |
| `requestInvitationResend` | POST /api/v1/auth/invitations/:token/resend-request | 作成・実行（auth）— 招待を受けて参加する（今のアカウントで別のテナントにも） | F2 | 作った | K-334 |
| `setBridgeBrowser` | POST /api/v1/bridge/browser | 作成・実行（bridge）— 自分の PC をつなぐ | F3 | 作った | K-366 |
| `claimPairingCode` | POST /api/v1/bridge/claim | 作成・実行（bridge）— 自分の PC をつなぐ | F3 | 作った | K-57 |
| `reportCredentialCheck` | POST /api/v1/bridge/credentials/:id/check-result | 作成・実行（bridge）— 設定（ログイン情報・API キー・決まった値）を整える | F3 | 作った | K-355 |
| `resolveCredential` | POST /api/v1/bridge/credentials/resolve | 作成・実行（bridge）— 設定（ログイン情報・API キー・決まった値）を整える | F3 | 作った | K-56,K-354 |
| `listMyDevices` | GET /api/v1/bridge/devices | 取得（bridge）— 自分の PC をつなぐ | F3 | 作った | K-57 |
| `updateMyDevice` | PATCH /api/v1/bridge/devices/:id | 更新（bridge）— 自分の PC をつなぐ | F3 | 作った | K-364 |
| `revokeMyDevice` | DELETE /api/v1/bridge/devices/:id | 削除（bridge）— 自分の PC をつなぐ | F3 | 作った | K-362 |
| `checkMyDeviceBrowser` | POST /api/v1/bridge/devices/:id/browser-check | 作成・実行（bridge）— 自分の PC をつなぐ | F3 | 作った | K-365 |
| `sendHeartbeat` | POST /api/v1/bridge/heartbeat | 作成・実行（bridge）— 自分の PC をつなぐ | F3 | 作った | K-57 |
| `createPairingCode` | POST /api/v1/bridge/pairing-codes | 作成・実行（bridge）— 自分の PC をつなぐ | F3 | 作った | K-57 |
| `downloadBridgeRelease` | GET /api/v1/bridge/releases/:name/file | 取得（bridge）— 自分の PC をつなぐ | F3 | 作った | K-57 |
| `getLatestBridgeRelease` | GET /api/v1/bridge/releases/latest | 取得（bridge）— 自分の PC をつなぐ | F3 | 作った | K-57 |
| `listCredentials` | GET /api/v1/credentials | 取得（credentials）— 預けたログイン情報を名前の順に見る（自分の個人とワークスペース） | F3 | 作った | K-351 |
| `createCredential` | POST /api/v1/credentials | 作成・実行（credentials）— 設定（ログイン情報・API キー・決まった値）を整える | F3 | 作った | K-352 |
| `updateCredential` | PATCH /api/v1/credentials/:id | 更新（credentials）— 設定（ログイン情報・API キー・決まった値）を整える | F3 | 作った | K-56,K-353 |
| `deleteCredential` | DELETE /api/v1/credentials/:id | 削除（credentials）— 設定（ログイン情報・API キー・決まった値）を整える | F3 | 作った | K-56,K-353 |
| `checkCredentialLogin` | POST /api/v1/credentials/:id/login-check | 作成・実行（credentials）— 設定（ログイン情報・API キー・決まった値）を整える | F3 | 作った | K-355 |
| `answerCredentialLoginCheck` | POST /api/v1/credentials/:id/login-check/answer | 作成・実行（credentials）— 設定（ログイン情報・API キー・決まった値）を整える | F3 | 作った | K-355 |
| `createTicket` | POST /api/v1/tickets | 作成・実行（tickets）— 過去のチケットを複製して作る／見本のチケットを試す | F3,F4 | 作った | K-60 |
| `getArtifactVersion` | GET /api/v1/artifact_versions/:id | 取得（artifact_versions）— チケットの中身（区画）を書く・直す | F4 | 契約だけ（501） | K-59 |
| `createConversation` | POST /api/v1/conversations | 作成・実行（conversations）— 自分の AI と壁打ちしてチケットの案を作る／自分のAIとの会話を分けて始める・一覧から選んで続きを話 | F4 | 作った | K-59 |
| `sendConversationMessage` | POST /api/v1/conversations/:id/messages | 作成・実行（conversations）— 自分の AI と壁打ちしてチケットの案を作る／自分の AI に指示する・相談する（会話・添付・許可・成 | F4,F5 | 作った | K-61,K-758 |
| `listMyTicketDrafts` | GET /api/v1/me/ticket-drafts | 取得（me）— チケットを作る（画面で・下書きから） | F4 | 作った | K-60,K-1472 |
| `saveMyTicketDraft` | POST /api/v1/me/ticket-drafts | 作成・実行（me）— チケットを作る（画面で・下書きから） | F4 | 作った | K-60,K-1472 |
| `listMembers` | GET /api/v1/members | 取得（members）— 振り分ける（責任者・期限・分類・親）。AI と相談しても | F4 | 契約だけ（501） | K-60 |
| `updateTestSpec` | PATCH /api/v1/test_specs/:id | 更新（test_specs）— テスト仕様を作る（AI の案・抜けの点検・種類と型を確か | F4 | 作った | K-435,K-1459 |
| `deleteTestSpec` | DELETE /api/v1/test_specs/:id | 削除（test_specs）— テスト仕様を作る（AI の案・抜けの点検・種類と型を確か | F4 | 作った | K-435 |
| `listTicketFields` | GET /api/v1/ticket-fields | 取得（custom_fields）— その種別で出す会社の項目を並びの順に見る（型・必須・説明・選択肢） | F4 | 作った | K-563 |
| `startDraftConversation` | POST /api/v1/ticket_draft_conversations | 作成・実行（ticket_draft_conversations）— 自分の AI に指示する・相談する（会話・添付・許可・成／チケットを作る（画面で・下書きから） | F4,F5 | 作った | K-61,K-774 |
| `adoptDraftConversation` | POST /api/v1/ticket_draft_conversations/:id/adopt | 作成・実行（ticket_draft_conversations）— 自分の AI に指示する・相談する（会話・添付・許可・成／チケットを作る（画面で・下書きから） | F4,F5 | 契約だけ（501） | K-61,K-776 |
| `sendDraftMessage` | POST /api/v1/ticket_draft_conversations/:id/messages | 作成・実行（ticket_draft_conversations）— 自分の AI に指示する・相談する（会話・添付・許可・成／チケットを作る（画面で・下書きから） | F4,F5 | 作った | K-61,K-774 |
| `createTicketImport` | POST /api/v1/ticket_imports | 作成・実行（ticket_imports）— チケットを作る（画面で・下書きから） | F4 | 契約だけ（501） | K-59 |
| `getTicketImport` | GET /api/v1/ticket_imports/:id | 取得（ticket_imports）— チケットを作る（画面で・下書きから） | F4 | 契約だけ（501） | K-59 |
| `commitTicketImport` | POST /api/v1/ticket_imports/:id/commit | 作成・実行（ticket_imports）— チケットを作る（画面で・下書きから） | F4 | 契約だけ（501） | K-59 |
| `listTicketKinds` | GET /api/v1/ticket_kinds | 取得（ticket_kinds）— 振り分ける（責任者・期限・分類・親）。AI と相談しても | F4 | 作った | K-60 |
| `deleteTicketLink` | DELETE /api/v1/ticket_links/:id | 削除（ticket_links）— 振り分ける（責任者・期限・分類・親）。AI と相談しても | F4 | 作った | K-59,K-441 |
| `listTicketStages` | GET /api/v1/ticket_stages | 取得（ticket_stages）— 振り分ける（責任者・期限・分類・親）。AI と相談しても | F4 | 作った | K-705 |
| `listTickets` | GET /api/v1/tickets | 取得（tickets）— チケットの一覧を見る（自分に関わるもの・すべて・グループ・題名か番号・担当者・段・種別・取引先・完了・期限と開始の範囲・期限切れ・炎・親・期限なし・AI に任せている・自分が承認で絞る・並べる・見せる欄を足す・期限 | F4,F7 | 作った | K-92 |
| `getTicket` | GET /api/v1/tickets/:id | 取得（tickets）— チケットの中身（区画）を書く・直す | F4 | 作った | K-60,K-1455 |
| `updateTicket` | PATCH /api/v1/tickets/:id | 更新（tickets）— 振り分ける（責任者・期限・分類・親）。AI と相談しても／期限間近・炎・詰まりを片付ける | F4,F6,F7 | 作った | K-387,K-1455 |
| `applyTicketAgentProposal` | POST /api/v1/tickets/:id/agent-session/apply | 作成・実行（tickets）— チケットの中身（区画）を書く・直す | F4 | 契約だけ（501） | K-59 |
| `listTicketArtifacts` | GET /api/v1/tickets/:id/artifacts | 取得（tickets）— チケットの中身（区画）を書く・直す | F4 | 契約だけ（501） | K-59 |
| `createTicketAttachment` | POST /api/v1/tickets/:id/attachments | 作成・実行（tickets）— チケットの中身（区画）を書く・直す | F4 | 契約だけ（501） | K-59 |
| `updateTicketBody` | PATCH /api/v1/tickets/:id/body | 更新（tickets）— チケットの中身（区画）を書く・直す | F4 | 作った | K-59,K-432 |
| `listTicketItemChanges` | GET /api/v1/tickets/:id/item-changes | 取得（ticket_messages）— 項目の変更の点と、比べる 2 つの点の正味の変わりを見る | F4 | 作った | K-433 |
| `restoreTicketItems` | POST /api/v1/tickets/:id/item-changes/restore | 作成・実行（tickets）— チケットの中身（区画）を書く・直す | F4 | 作った | K-59,K-576 |
| `previewTicketKindChange` | GET /api/v1/tickets/:id/kind-change-preview | 取得（tickets）— 振り分ける（責任者・期限・分類・親）。AI と相談しても | F4 | 契約だけ（501） | K-59 |
| `listTicketLinks` | GET /api/v1/tickets/:id/links | 取得（ticket_links）— チケットのつながり（関連・派生元）を見る。片方が見えないときは番号だけ。子チケットは meta.children | F4 | 作った | K-59,K-441 |
| `createTicketLink` | POST /api/v1/tickets/:id/links | 作成・実行（tickets）— 振り分ける（責任者・期限・分類・親）。AI と相談しても | F4 | 作った | K-59,K-441 |
| `listTicketReferences` | GET /api/v1/tickets/:id/references | 取得（tickets）— チケットの中身（区画）を書く・直す | F4 | 契約だけ（501） | K-59 |
| `listTestSpecs` | GET /api/v1/tickets/:id/test-specs | 取得（test_specs）— チケットの確認項目を作った順に見る（文・チェック・出どころ） | F4 | 作った | K-59,K-434,K-1459 |
| `createTestSpec` | POST /api/v1/tickets/:id/test-specs | 作成・実行（tickets）— テスト仕様を作る（AI の案・抜けの点検・種類と型を確か | F4 | 作った | K-59,K-434,K-1459 |
| `lintTestSpecs` | POST /api/v1/tickets/:id/test-specs/lint | 作成・実行（tickets）— テスト仕様を作る（AI の案・抜けの点検・種類と型を確か | F4 | 契約だけ（501） | K-59 |
| `suggestTestSpecs` | POST /api/v1/tickets/:id/test-specs/suggest | 作成・実行（tickets）— テスト仕様を作る（AI の案・抜けの点検・種類と型を確か | F4 | 契約だけ（501） | K-59 |
| `listTicketVersions` | GET /api/v1/tickets/:id/versions | 取得（ticket_section_versions）— 本文の版を新しい順に見て、比べる 2 つの版の text を受ける（差分は作らない） | F4 | 作った | K-59,K-433 |
| `restoreTicketVersion` | POST /api/v1/tickets/:id/versions/:v/restore | 作成・実行（tickets）— チケットの中身（区画）を書く・直す | F4 | 作った | K-59,K-433 |
| `bulkUpdateTickets` | POST /api/v1/tickets/bulk | 作成・実行（tickets）— 振り分ける（責任者・期限・分類・親）。AI と相談しても／期限間近・炎・詰まりを片付ける | F4,F7 | 契約だけ（501） | K-59 |
| `getActionRun` | GET /api/v1/action_runs/:id | 取得（action_runs）— AI に任せる | F5 | 作った | K-62 |
| `stopActionRun` | POST /api/v1/action_runs/:id/stop | 作成・実行（action_runs）— AI を止める・承認を取り下げる | F5 | 作った | K-61,K-731 |
| `getApproval` | GET /api/v1/approvals/:id | 取得（approvals）— 承認する／自分で直す／差し戻す／止める | F5 | 作った | K-161 |
| `approveApproval` | POST /api/v1/approvals/:id/approve | 作成・実行（approvals）— 承認する／自分で直す／差し戻す／止める | F5 | 作った | K-162 |
| `editApproval` | POST /api/v1/approvals/:id/edit | 作成・実行（approvals）— 承認する／自分で直す／差し戻す／止める | F5 | 作った | K-61,K-742 |
| `returnApproval` | POST /api/v1/approvals/:id/return | 作成・実行（approvals）— 承認する／自分で直す／差し戻す／止める | F5 | 作った | K-163 |
| `stopApproval` | POST /api/v1/approvals/:id/stop | 作成・実行（approvals）— 承認する／自分で直す／差し戻す／止める／AI を止める・承認を取り下げる | F5 | 作った | K-61,K-732 |
| `withdrawApproval` | POST /api/v1/approvals/:id/withdraw | 作成・実行（approvals）— AI を止める・承認を取り下げる | F5 | 作った | K-61,K-733 |
| `bulkApprove` | POST /api/v1/approvals/bulk | 作成・実行（approvals）— 承認する／自分で直す／差し戻す／止める | F5 | 作った | K-61,K-768 |
| `previewBulkApproval` | POST /api/v1/approvals/bulk/preview | 作成・実行（approvals）— 承認する／自分で直す／差し戻す／止める | F5 | 作った | K-61,K-768 |
| `listApprovalHistory` | GET /api/v1/approvals/history | 取得（approvals）— 自分が決めた AI の成果物の承認を、決めた新しい順に読む（決めと期間で絞る・取り下げられるかの印） | F5 | 作った | K-61,K-750 |
| `listApprovalQueue` | GET /api/v1/approvals/queue | 取得（approvals）— 承認する／自分で直す／差し戻す／止める | F5 | 作った | K-161 |
| `getFileForBridge` | GET /api/v1/bridge/files/:ref | 取得（bridge）— AI に任せる | F5 | 作った | K-761 |
| `reportBrowserState` | POST /api/v1/bridge/jobs/:id/browser | 作成・実行（bridge）— AI に任せる | F5 | 作った | K-761 |
| `getJobControl` | GET /api/v1/bridge/jobs/:id/control | 取得（bridge）— AI に任せる | F5 | 作った | K-62 |
| `mirrorConversationEntries` | POST /api/v1/bridge/jobs/:id/conversation-entries | 作成・実行（bridge）— 自分の AI に指示する・相談する（会話・添付・許可・成 | F5 | 作った | K-760 |
| `finishBridgeJob` | POST /api/v1/bridge/jobs/:id/finish | 作成・実行（bridge）— AI に任せる | F5 | 作った | K-62 |
| `reportJobProgress` | POST /api/v1/bridge/jobs/:id/progress | 作成・実行（bridge）— AI に任せる | F5 | 作った | K-62 |
| `callKanameTool` | POST /api/v1/bridge/jobs/:id/tools/:name | 作成・実行（bridge）— AI に任せる | F5 | 作った | K-62 |
| `takeBridgeJob` | POST /api/v1/bridge/jobs/take | 作成・実行（bridge）— AI に任せる | F5 | 作った | K-62 |
| `listMirrorTargets` | GET /api/v1/bridge/mirror-targets | 取得（conversations）— PC が写し漏れを取り戻す先を読む（直近 14 日の本人の会話と、そこで使った Claude Code の session） | F5 | 作った | K-760 |
| `getMyClone` | GET /api/v1/clones/me | 取得（clones）— 自分の AI に指示する・相談する（会話・添付・許可・成 | F5 | 作った | K-753 |
| `listCloneActivity` | GET /api/v1/clones/me/activity | 取得（action_runs）— 自分の分身が終えた実行を新しい順に読む（札・期間で絞る・期間の数つき） | F5 | 作った | K-754 |
| `getCloneGrowth` | GET /api/v1/clones/me/growth | 取得（clones）— 分身がやったことを見る → チケットへ戻る | F5 | 作った | K-754 |
| `getCloneNow` | GET /api/v1/clones/me/now | 取得（clones）— 分身がやったことを見る → チケットへ戻る | F5 | 作った | K-753 |
| `listConversationMessages` | GET /api/v1/conversations/:id/messages | 取得（messages）— 会話の行の続き（これより古い分・各回は古い順） | F5 | 作った | K-61,K-757 |
| `stopConversation` | POST /api/v1/conversations/:id/stop | 作成・実行（conversations）— 自分の AI に指示する・相談する（会話・添付・許可・成 | F5 | 作った | K-61,K-758 |
| `streamConversation` | GET /api/v1/conversations/:id/stream | 取得（conversations）— 自分の AI に指示する・相談する（会話・添付・許可・成 | F5 | 作った | K-759 |
| `getTicketAgentSession` | GET /api/v1/tickets/:id/agent-session | 取得（tickets）— 自分の AI に指示する・相談する（会話・添付・許可・成 | F5 | 作った | K-61,K-763 |
| `sendTicketAgentMessage` | POST /api/v1/tickets/:id/agent-session/messages | 作成・実行（tickets）— 自分の AI に指示する・相談する（会話・添付・許可・成／自分のAIの許可に答える・許可のモードを選ぶ | F5 | 作った | K-61,K-763 |
| `completeTicket` | POST /api/v1/tickets/:id/complete | 作成・実行（tickets）— 完了にする | F5 | 作った | K-165 |
| `delegateTicket` | POST /api/v1/tickets/:id/delegate | 作成・実行（tickets）— AI に任せる | F5 | 作った | K-62 |
| `dryRunTicket` | POST /api/v1/tickets/:id/dry-run | 作成・実行（tickets）— 試し打ちする（宛先を自分に差し替えて確かめる） | F5 | 作った | K-61,K-746 |
| `listTicketRuns` | GET /api/v1/tickets/:id/runs | 取得（tickets）— AI に任せる | F5 | 作った | K-62 |
| `updateTicketDecision` | PATCH /api/v1/ticket_decisions/:id | 更新（ticket_decisions）— 決定を記録する（AI の候補を確定・直接書く） | F6 | 作った | K-391 |
| `updateTicketMessage` | PATCH /api/v1/ticket_messages/:id | 更新（ticket_messages）— チケットのスレッドで話す（@ で知らせる） | F6 | 作った | K-386 |
| `deleteTicketMessage` | DELETE /api/v1/ticket_messages/:id | 削除（ticket_messages）— チケットのスレッドで話す（@ で知らせる） | F6 | 作った | K-386 |
| `starTicketMessage` | POST /api/v1/ticket_messages/:id/star | 作成・実行（ticket_messages）— チケットのスレッドで話す（@ で知らせる） | F6 | 作った | K-386 |
| `listTicketDecisions` | GET /api/v1/tickets/:id/decisions | 取得（ticket_decisions）— チケットの決定を見る（生きている決定・改められた・取り消した） | F6 | 作った | K-390 |
| `createTicketDecision` | POST /api/v1/tickets/:id/decisions | 作成・実行（tickets）— 決定を記録する（AI の候補を確定・直接書く） | F6 | 作った | K-390 |
| `createTicketMessage` | POST /api/v1/tickets/:id/messages | 作成・実行（tickets）— チケットのスレッドで話す（@ で知らせる） | F6 | 作った | K-385 |
| `listTicketTimeline` | GET /api/v1/tickets/:id/timeline | 取得（ticket_messages）— やり取りを新しい方から読む（前を見る・すべて／話だけ／自分あて・新しい数・候補の人） | F6 | 作った | K-383 |
| `markTicketTimelineSeen` | POST /api/v1/tickets/:id/timeline/seen | 作成・実行（tickets）— チケットのスレッドで話す（@ で知らせる） | F6 | 作った | K-384 |
| `takeoverActionRun` | POST /api/v1/action_runs/:id/takeover | 作成・実行（action_runs）— 止まった理由を見て一手を打つ（PC が閉じている・壊れた | F7 | 作った | K-67,K-485 |
| `listNotifications` | GET /api/v1/notifications | 取得（notifications）— 自分宛ての知らせを新しい順に見る（未読だけ・人で絞る・20 件ずつ・読んだものは 30 日分） | F7 | 作った | K-461 |
| `readNotification` | PATCH /api/v1/notifications/:id | 更新（notifications）— 知らせを見てチケットへ行く | F7 | 作った | K-462 |
| `readAllNotifications` | POST /api/v1/notifications/read-all | 作成・実行（notifications）— 知らせを見てチケットへ行く | F7 | 作った | K-462 |
| `listSavedViews` | GET /api/v1/saved_views | 取得（saved_views）— 保存した検索条件を名前の順に開く（自分の物と、見えるグループの全員向けの物） | F7 | 作った | K-67,K-475 |
| `createSavedView` | POST /api/v1/saved_views | 作成・実行（saved_views）— 見え方を切り替える（一覧と詳細・カレンダー・ガント） | F7 | 作った | K-67,K-475 |
| `updateSavedView` | PATCH /api/v1/saved_views/:id | 更新（saved_views）— 見え方を切り替える（一覧と詳細・カレンダー・ガント） | F7 | 作った | K-476 |
| `deleteSavedView` | DELETE /api/v1/saved_views/:id | 削除（saved_views）— 見え方を切り替える（一覧と詳細・カレンダー・ガント） | F7 | 作った | K-476 |
| `getScopeOverview` | GET /api/v1/scopes/:id/overview | 取得（scopes）— 見え方を切り替える（一覧と詳細・カレンダー・ガント） | F7 | 作った | K-67,K-477 |
| `search` | GET /api/v1/search | 取得（search）— 探す（チケット・決定・自分の会話・ナレッジのページ）。種類ごとに上位の分だけ。総数・続きは返さない | F7 | 作った | K-468 |
| `getShell` | GET /api/v1/shell | 取得（shell）— 見え方を切り替える（一覧と詳細・カレンダー・ガント） | F7 | 作った | K-465 |
| `deleteTicket` | DELETE /api/v1/tickets/:id | 削除（tickets）— チケットを消す・アーカイブする（子孫の扱いを決める） | F7 | 作った | K-67,K-488 |
| `previewTicketDelete` | GET /api/v1/tickets/:id/delete-preview | 取得（tickets）— チケットを消す・アーカイブする（子孫の扱いを決める） | F7 | 作った | K-67,K-487 |
| `restoreTicket` | POST /api/v1/tickets/:id/restore | 作成・実行（tickets）— チケットを消す・アーカイブする（子孫の扱いを決める） | F7 | 作った | K-67,K-489 |
| `listHandoverRules` | GET /api/v1/handover_rules | 取得（handover_rules）— 渡すときに一緒に切り替えるものの決まり（会社の分を全部） | F8 | 作った | K-401 |
| `answerTicketHandover` | PATCH /api/v1/ticket_handovers/:id | 更新（ticket_handovers）— 渡されたものを受ける／断る（理由） | F8 | 作った | K-401 |
| `claimTicketHandover` | POST /api/v1/ticket_handovers/:id/claim | 作成・実行（ticket_handovers）— 上から配る（人・グループへ） | F8 | 作った | K-410 |
| `remindTicketHandover` | POST /api/v1/ticket_handovers/:id/remind | 作成・実行（ticket_handovers）— 上から配る（人・グループへ）／引き継いでもらう（理由・お願い・返事の期限・一緒に切り替 | F8 | 作った | K-406 |
| `withdrawTicketHandover` | POST /api/v1/ticket_handovers/:id/withdraw | 作成・実行（ticket_handovers）— 上から配る（人・グループへ）／引き継ぐ（他の人の仕事の引き取りを申し出る） | F8 | 作った | K-406 |
| `previewTicketHandover` | GET /api/v1/tickets/:id/handover-preview | 取得（tickets）— 上から配る（人・グループへ）／引き継ぐ（他の人の仕事の引き取りを申し出る） | F8 | 作った | K-401 |
| `listTicketHandovers` | GET /api/v1/tickets/:id/handovers | 取得（ticket_handovers）— チケットの渡しの今と前の渡し（新しい順・50 件まで） | F8 | 作った | K-405 |
| `createTicketHandover` | POST /api/v1/tickets/:id/handovers | 作成・実行（tickets）— 上から配る（人・グループへ）／上へ上げる（判断を仰ぐ・上位の承認を求める・詰まりを上げ | F8 | 作った | K-401 |
| `listKnowledgeApprovals` | GET /api/v1/knowledge/approvals | 取得（knowledge_requests）— 自分が承認できる承認待ちを新しい順に見る | F9 | 作った | K-688 |
| `createKnowledgeFolder` | POST /api/v1/knowledge/folders | 作成・実行（knowledge）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-678 |
| `updateKnowledgeFolder` | PATCH /api/v1/knowledge/folders/:id | 更新（knowledge）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-678 |
| `deleteKnowledgeFolder` | DELETE /api/v1/knowledge/folders/:id | 削除（knowledge）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-678 |
| `withdrawKnowledgeRequest` | DELETE /api/v1/knowledge/requests/:id | 削除（knowledge）— ナレッジを上の棚に上げる・グループを選んで共有する・写し | F9 | 作った | K-687 |
| `approveKnowledgeRequest` | POST /api/v1/knowledge/requests/:id/approve | 作成・実行（knowledge）— ナレッジを上の棚に上げる・グループを選んで共有する・写し | F9 | 作った | K-688 |
| `declineKnowledgeRequest` | POST /api/v1/knowledge/requests/:id/decline | 作成・実行（knowledge）— ナレッジを上の棚に上げる・グループを選んで共有する・写し | F9 | 作った | K-688 |
| `dismissKnowledgeRequest` | POST /api/v1/knowledge/requests/:id/dismiss | 作成・実行（knowledge）— ナレッジを上の棚に上げる・グループを選んで共有する・写し | F9 | 作った | K-687 |
| `getKnowledgeReview` | GET /api/v1/knowledge/review | 取得（knowledge）— 見直すページを確かめる（承認待ち・使われていない・食い違 | F9 | 作った | K-695 |
| `getKnowledgeShares` | GET /api/v1/knowledge/shares | 取得（knowledge）— ナレッジを上の棚に上げる・グループを選んで共有する・写し | F9 | 作った | K-689 |
| `setKnowledgeShares` | PUT /api/v1/knowledge/shares | 置き換え（knowledge）— ナレッジを上の棚に上げる・グループを選んで共有する・写し | F9 | 作った | K-689 |
| `findSimilarKnowledge` | POST /api/v1/knowledge/similar | 作成・実行（knowledge）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-686 |
| `getKnowledgeTree` | GET /api/v1/knowledge/tree | 取得（knowledge）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-676 |
| `createKnowledgePage` | POST /api/v1/knowledge_pages | 作成・実行（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-679 |
| `getKnowledgePage` | GET /api/v1/knowledge_pages/:id | 取得（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-677 |
| `updateKnowledgePage` | PATCH /api/v1/knowledge_pages/:id | 更新（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-681 |
| `deleteKnowledgePage` | DELETE /api/v1/knowledge_pages/:id | 削除（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-681 |
| `copyKnowledgePage` | POST /api/v1/knowledge_pages/:id/copy | 作成・実行（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-690 |
| `saveKnowledgeDraft` | PATCH /api/v1/knowledge_pages/:id/draft | 更新（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-679 |
| `discardKnowledgeDraft` | DELETE /api/v1/knowledge_pages/:id/draft | 削除（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-679 |
| `setKnowledgeMust` | PUT /api/v1/knowledge_pages/:id/must | 置き換え（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-685 |
| `publishKnowledgePage` | POST /api/v1/knowledge_pages/:id/publish | 作成・実行（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-680 |
| `requestKnowledgeRaise` | POST /api/v1/knowledge_pages/:id/raise | 作成・実行（knowledge_pages）— ナレッジを上の棚に上げる・グループを選んで共有する・写し | F9 | 作った | K-687 |
| `listKnowledgeVersions` | GET /api/v1/knowledge_pages/:id/versions | 取得（knowledge_page_versions）— ページの公開した版を新しい順に見る | F9 | 作った | K-677 |
| `getKnowledgePageVersion` | GET /api/v1/knowledge_pages/:id/versions/:v | 取得（knowledge_pages）— ナレッジのページを書く・直す（会社・グループ・自分の棚。 | F9 | 作った | K-677 |
| `listTicketFieldMaster` | GET /api/v1/ticket-field-master | 取得（custom_fields）— 会社の項目を並びの順に全部見る（型・必須・説明・選ぶ物・どの種別で出すか・値の数） | F9 | 作った | K-706 |
| `createTicketField` | POST /api/v1/ticket-fields | 作成・実行（ticket-fields）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-706 |
| `updateTicketField` | PATCH /api/v1/ticket-fields/:id | 更新（ticket-fields）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-717 |
| `deleteTicketField` | DELETE /api/v1/ticket-fields/:id | 削除（ticket-fields）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-717 |
| `reorderTicketFields` | POST /api/v1/ticket-fields/order | 作成・実行（ticket-fields）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-717 |
| `createTicketKind` | POST /api/v1/ticket_kinds | 作成・実行（ticket_kinds）— チケットの設定を整える（種別・状態・項目） | F9 | 契約だけ（501） | K-704 |
| `updateTicketKind` | PATCH /api/v1/ticket_kinds/:id | 更新（ticket_kinds）— チケットの設定を整える（種別・状態・項目） | F9 | 契約だけ（501） | K-704 |
| `deleteTicketKind` | DELETE /api/v1/ticket_kinds/:id | 削除（ticket_kinds）— チケットの設定を整える（種別・状態・項目） | F9 | 契約だけ（501） | K-704 |
| `reorderTicketKinds` | POST /api/v1/ticket_kinds/order | 作成・実行（ticket_kinds）— チケットの設定を整える（種別・状態・項目） | F9 | 契約だけ（501） | K-704 |
| `listKindTemplateUpdates` | GET /api/v1/ticket_kinds/template-updates | 取得（tenant_distributions）— 会社に届いていて、まだ選んでいないひな形の新しい版と、手を付けていない所の差を見る | F9 | 契約だけ（501） | K-993 |
| `applyKindTemplateUpdate` | POST /api/v1/ticket_kinds/template-updates/:id/apply | 作成・実行（ticket_kinds）— ひな形の新しい版を取り込む | F9 | 契約だけ（501） | K-993 |
| `listTicketMilestones` | GET /api/v1/ticket_milestones | 取得（ticket_milestones）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1490 |
| `createTicketMilestone` | POST /api/v1/ticket_milestones | 作成・実行（ticket_milestones）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1491 |
| `updateTicketMilestone` | PATCH /api/v1/ticket_milestones/:id | 更新（ticket_milestones）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1491 |
| `deleteTicketMilestone` | DELETE /api/v1/ticket_milestones/:id | 削除（ticket_milestones）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1491 |
| `reorderTicketMilestones` | POST /api/v1/ticket_milestones/order | 作成・実行（ticket_milestones）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1491 |
| `listTicketPriorities` | GET /api/v1/ticket_priorities | 取得（ticket_priorities）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1422 |
| `createTicketPriority` | POST /api/v1/ticket_priorities | 作成・実行（ticket_priorities）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1423 |
| `updateTicketPriority` | PATCH /api/v1/ticket_priorities/:id | 更新（ticket_priorities）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1423 |
| `deleteTicketPriority` | DELETE /api/v1/ticket_priorities/:id | 削除（ticket_priorities）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1423 |
| `reorderTicketPriorities` | POST /api/v1/ticket_priorities/order | 作成・実行（ticket_priorities）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-1423 |
| `createTicketStage` | POST /api/v1/ticket_stages | 作成・実行（ticket_stages）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-705 |
| `updateTicketStage` | PATCH /api/v1/ticket_stages/:id | 更新（ticket_stages）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-705 |
| `deleteTicketStage` | DELETE /api/v1/ticket_stages/:id | 削除（ticket_stages）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-705 |
| `reorderTicketStages` | POST /api/v1/ticket_stages/order | 作成・実行（ticket_stages）— チケットの設定を整える（種別・状態・項目） | F9 | 作った | K-705 |
| `restoreArtifactVersion` | POST /api/v1/artifact_versions/:id/restore | 作成・実行（artifact_versions）— 自分のAIの返事を成果物に書き出し、会話の横で開いて直す | （後のフェーズ） | 契約だけ（501） | K-73 |
| `updateArtifact` | PATCH /api/v1/artifacts/:id | 更新（artifacts）— 自分のAIの返事を成果物に書き出し、会話の横で開いて直す | （後のフェーズ） | 契約だけ（501） | K-73 |
| `putArtifactFromBridge` | POST /api/v1/bridge/jobs/:id/artifacts | 作成・実行（bridge）— 自分のAIの返事を成果物に書き出し、会話の横で開いて直す | （後のフェーズ） | 契約だけ（501） | K-73 |
| `askFromBridge` | POST /api/v1/bridge/jobs/:id/questions | 作成・実行（bridge）— 自分のAIの許可に答える・許可のモードを選ぶ | （後のフェーズ） | 契約だけ（501） | K-73 |
| `getBridgeQuestionAnswer` | GET /api/v1/bridge/jobs/:id/questions/:qid | 取得（bridge）— 自分のAIの許可に答える・許可のモードを選ぶ | （後のフェーズ） | 契約だけ（501） | K-73 |
| `reportUsage` | POST /api/v1/bridge/usage | 作成・実行（bridge）— 自分のAIの使用量（サブスクの 5 時間の枠・週の枠とい | （後のフェーズ） | 契約だけ（501） | K-73 |
| `updateMyClone` | PATCH /api/v1/clones/me | 更新（clones）— 自分のAIの許可に答える・許可のモードを選ぶ | （後のフェーズ） | 契約だけ（501） | K-73 |
| `listConversations` | GET /api/v1/conversations | 取得（conversations）— 自分の AI との会話の一覧（新しい順・続きの鍵つき・探す・星は作らない） | （後のフェーズ） | 作った | K-61,K-757 |
| `getConversation` | GET /api/v1/conversations/:id | 取得（conversations）— 自分のAIとの会話を分けて始める・一覧から選んで続きを話 | （後のフェーズ） | 作った | K-61,K-757 |
| `updateConversation` | PATCH /api/v1/conversations/:id | 更新（conversations）— 自分のAIとの会話を分けて始める・一覧から選んで続きを話 | （後のフェーズ） | 作った | K-73 |
| `deleteConversation` | DELETE /api/v1/conversations/:id | 削除（conversations）— 自分のAIとの会話を分けて始める・一覧から選んで続きを話 | （後のフェーズ） | 作った | K-73 |
| `createConversationAttachment` | POST /api/v1/conversations/:id/attachments | 作成・実行（conversations）— 資料や画像を付けて自分のAIに渡す | （後のフェーズ） | 契約だけ（501） | K-73 |
| `answerAgentPermission` | POST /api/v1/conversations/:id/permissions/:pid | 作成・実行（conversations）— 自分のAIの許可に答える・許可のモードを選ぶ | （後のフェーズ） | 契約だけ（501） | K-73 |
| `regenerateBackupCodes` | POST /api/v1/me/backup-codes | 作成・実行（me）— 2段階認証を設定する | （後のフェーズ） | 契約だけ（501） | K-73 |
| `disableTwoFactor` | DELETE /api/v1/me/two-factor | 削除（me）— 2段階認証を設定する | （後のフェーズ） | 契約だけ（501） | K-73 |
| `confirmTwoFactor` | POST /api/v1/me/two-factor/confirm | 作成・実行（me）— 2段階認証を設定する | （後のフェーズ） | 作った | K-311 |
| `startTwoFactor` | POST /api/v1/me/two-factor/enable | 作成・実行（me）— 2段階認証を設定する | （後のフェーズ） | 作った | K-311 |
| `getMyUsage` | GET /api/v1/me/usage | 取得（me）— 自分のAIの使用量（サブスクの 5 時間の枠・週の枠とい | （後のフェーズ） | 契約だけ（501） | K-73 |
| `resetMemberTwoFactor` | POST /api/v1/members/:id/two-factor/reset | 作成・実行（members）— 2段階認証を設定する | （後のフェーズ） | 契約だけ（501） | K-73 |
| `createArtifactFromMessage` | POST /api/v1/messages/:id/artifacts | 作成・実行（messages）— 自分のAIの返事を成果物に書き出し、会話の横で開いて直す | （後のフェーズ） | 契約だけ（501） | K-73 |

## 前の道すじ（契約の外・apps/api/src/auth/ext.ts）

- `/agent/answer`
- `/agent/new`
- `/agent/resume`
- `/agent/say`
- `/agent/state`
- `/bridge/answer`
- `/bridge/ask`
- `/bridge/state`
- `/me`
- `/onboard/draft`
- `/onboard/golive`
- `/onboard/golive/pause`
- `/onboard/testrun`
- `/onboard/testrun/cancel`
- `/setup-state`
- `/setup-step`

## 設定の項目（値は載せない）

| 名前 | 説明 |
|---|---|
| `NODE_ENV` | 正本（G13 ci:env-audit が packages/config の読む名前と突き合わせる）。値は例。秘密は Infisical の環境から入れる（この例の値を本番で使わない） |
| `PORT` | 正本（G13 ci:env-audit が packages/config の読む名前と突き合わせる）。値は例。秘密は Infisical の環境から入れる（この例の値を本番で使わない） |
| `BASE_URL` | 正本（G13 ci:env-audit が packages/config の読む名前と突き合わせる）。値は例。秘密は Infisical の環境から入れる（この例の値を本番で使わない） |
| `WEB_BASE_URL` | 画面の URL（メールのリンクの先）。ローカルは next dev |
| `DATABASE_URL` | DB（関門 C2）。管理者の接続は migration だけに使う。実行時は kaname_app |
| `DATABASE_LISTEN_URL` | Transaction pooler（6543）は不可。空なら画面は今までどおり 1.2 秒ごとに見に行く |
| `DATABASE_ADMIN_URL` | migration だけが使う管理者の接続（staging／本番。ローカルは無くてよい＝DATABASE_URL を使う） |
| `KANAME_APP_DB_PASSWORD` | 実行ロールのパスワード。入っていれば migrate が役割に入れる（migration の直書き値は開発の既定） |
| `KANAME_AUTH_DB_PASSWORD` | 実行ロールのパスワード。入っていれば migrate が役割に入れる（migration の直書き値は開発の既定） |
| `AUTH_DATABASE_URL` | 認証（Better Auth・schema auth・境界 B2） |
| `AUTH_SECRET` | 認証（Better Auth・schema auth・境界 B2） |
| `STORAGE_ENDPOINT` | ストレージ（S3 互換 API だけ。supabase-js の storage クライアントは使わない） |
| `STORAGE_REGION` | ストレージ（S3 互換 API だけ。supabase-js の storage クライアントは使わない） |
| `STORAGE_BUCKET` | ストレージ（S3 互換 API だけ。supabase-js の storage クライアントは使わない） |
| `STORAGE_ACCESS_KEY_ID` | ストレージ（S3 互換 API だけ。supabase-js の storage クライアントは使わない） |
| `STORAGE_SECRET_ACCESS_KEY` | ストレージ（S3 互換 API だけ。supabase-js の storage クライアントは使わない） |
| `STORAGE_FORCE_PATH_STYLE` | ストレージ（S3 互換 API だけ。supabase-js の storage クライアントは使わない） |
| `SECRETS_MASTER_KEY` | 秘密（関門 C8）。base64 で 32 バイト以上 |
| `INFISICAL_SITE_URL` | 値は Infisical の Machine Identity（Universal Auth）。Vercel の環境変数（Sensitive）にだけ入れる。地域が EU なら https://eu.infisical.com |
| `INFISICAL_CLIENT_ID` | 値は Infisical の Machine Identity（Universal Auth）。Vercel の環境変数（Sensitive）にだけ入れる。地域が EU なら https://eu.infisical.com |
| `INFISICAL_CLIENT_SECRET` | 値は Infisical の Machine Identity（Universal Auth）。Vercel の環境変数（Sensitive）にだけ入れる。地域が EU なら https://eu.infisical.com |
| `INFISICAL_PROJECT_ID` | 値は Infisical の Machine Identity（Universal Auth）。Vercel の環境変数（Sensitive）にだけ入れる。地域が EU なら https://eu.infisical.com |
| `INFISICAL_ENVIRONMENT` | 値は Infisical の Machine Identity（Universal Auth）。Vercel の環境変数（Sensitive）にだけ入れる。地域が EU なら https://eu.infisical.com |
| `RESEND_API_KEY` | 通知（関門 C6・Resend）。無ければメールは送らない（inapp だけ） |
| `MAIL_FROM` | メールの差出人（Resend で検証した送信ドメイン）。engine-base.com は 2026-09-20 に検証済み |
| `OPS_EMAIL` | 運営（ENGINE BASE）の連絡先。問い合わせの届け先・運営アカウントのログイン名 |
| `MAIL_REPLY_TO` | 返信したときの宛先（D-096.5）。差出人は noreply、返信は問い合わせの窓口へ |
| `OPERATOR_COMPANY` | 運営者の情報（D-096）。メールの署名・画面・特商法表記が同じ値を読む。電話はメールに載せない・住所はまだ持たない |
| `OPERATOR_REPRESENTATIVE` | 運営者の情報（D-096）。メールの署名・画面・特商法表記が同じ値を読む。電話はメールに載せない・住所はまだ持たない |
| `OPERATOR_PHONE` | 運営者の情報（D-096）。メールの署名・画面・特商法表記が同じ値を読む。電話はメールに載せない・住所はまだ持たない |
| `OPERATOR_ADDRESS` | 運営者の情報（D-096）。メールの署名・画面・特商法表記が同じ値を読む。電話はメールに載せない・住所はまだ持たない |
| `LEGAL_COURT` | 既定は無い（事実と違う名前を出さない）。空のままだと文面のページは「文面を準備しています」を出す。本番の値は K-85・K-86 で決める |
| `LEGAL_HOSTING_PROVIDER` | 既定は無い（事実と違う名前を出さない）。空のままだと文面のページは「文面を準備しています」を出す。本番の値は K-85・K-86 で決める |
| `LEGAL_MAIL_PROVIDER` | 既定は無い（事実と違う名前を出さない）。空のままだと文面のページは「文面を準備しています」を出す。本番の値は K-85・K-86 で決める |
| `LEGAL_SECRETS_PROVIDER` | 既定は無い（事実と違う名前を出さない）。空のままだと文面のページは「文面を準備しています」を出す。本番の値は K-85・K-86 で決める |
| `LEGAL_STORAGE_PROVIDER` | 既定は無い（事実と違う名前を出さない）。空のままだと文面のページは「文面を準備しています」を出す。本番の値は K-85・K-86 で決める |
| `MAIL_SUPPRESS_PREFIX` | staging／本番では空のまま（必ず送る） |
| `BRIDGE_RELEASE_DIR` | 作った Bridge のインストーラを手元のフォルダから配る（開発だけ。staging／本番は空にして BRIDGE_RELEASE_BASE の置き場から配る） |
| `BRIDGE_RELEASE_BASE` | 空＝まだ配布していない（画面は「まだ配布していません」と言い、自動更新も見に行かない） |
| `KANAME_EDGE_SECRET` | 画面と口の両方のプロジェクトに同じ値をサーバーだけの環境変数で入れる（NEXT_PUBLIC にしない）。空なら写した頭を消すだけ。値は K-263 で入れる |
| `KANAME_EDGE_ECHO` | 確かめの口 GET /api/edge/echo を開く（1 で開く）。staging の確かめ（scripts/ci/staging_edge_check.py）の間だけ。本番には入れない |
| `BILLING_TERMS` | 請求書の画面の支払い条件（K-958）。空なら「請求書払い ・ 月末締め 翌月 1 日に出す ・ 月末払い」 |
| `BILLING_PAYEE` | 請求書の画面の振込先（K-958）。行を「|」で区切る。空なら画面は「まだ決まっていません」。口座の番号はここに書かない（環境ごとに入れる） |
| `BILLING_INVOICE_NO` | 請求書の PDF に載せるインボイスの登録番号（K-1013・T と 13 けた）。空なら PDF に行なし |
| `BILLING_ISSUER` | 請求書の PDF の出す側の会社名（K-1013）。空なら「Kaname 運営」 |
| `BILLING_ISSUER_ADDRESS` | 請求書の PDF の出す側の住所・連絡先・備考（K-1013）。空なら PDF に行なし |
| `BILLING_ISSUER_CONTACT` | 請求書の PDF の出す側の住所・連絡先・備考（K-1013）。空なら PDF に行なし |
| `BILLING_NOTE` | 請求書の PDF の出す側の住所・連絡先・備考（K-1013）。空なら PDF に行なし |

## 使っている部品

| 部品 | 何に使うか |
|---|---|
| `@base-ui/react` | 画面の部品の土台（動き・読み上げ） |
| `@aws-sdk/client-s3` | ファイルの置き場（S3 互換） |
| `@aws-sdk/s3-request-presigner` | 外の置き場（Bridge の配布物）の期限つき URL を置き場の仕組み（S3 の署名つき URL・SigV4）で作る（関門 C4・D-128.160） |
| `@better-auth/utils` | ログインの部品の中の道具 |
| `@better-auth/passkey` | パスキーで入る（ログインの部品のパスキー。中で @simplewebauthn/server・K-304・D-128.91） |
| `@simplewebauthn/browser` | パスキーを足す・パスキーで本人確認を取り直す画面の端末の手順（startRegistration・startAuthentication。部品 @better-auth/passkey の中と同じ版・チャレンジを頭で受け渡すため部品の addPasskey を使わない・K-318） |
| `@simplewebauthn/server` | パスキーの応答の確かめ（署名の回数が戻ったときに、ほかが正しいかを部品と同じ道具で見る・K-304。部品 @better-auth/passkey の中と同じ版） |
| `@eslint/js` | 書き方の検査（G1） |
| `@fontsource-variable/noto-sans-jp` | 記録にある名前のまま |
| `@hono/node-server` | API を Node で動かす |
| `@hookform/resolvers` | 入力の形を Zod で確かめる |
| `@playwright/mcp` | 記録にある名前のまま |
| `@playwright/test` | 実ブラウザの試験 |
| `@svar-ui/react-gantt` | 記録にある名前のまま |
| `@tailwindcss/postcss` | Tailwind を Next.js に入れる |
| `@tanstack/react-query` | 画面が API から読んだ物の置き場 |
| `@vitest/coverage-v8` | 単体試験の網羅率 |
| `better-auth` | ログイン |
| `class-variance-authority` | 部品の見せ方の組み合わせ（shadcn の土台） |
| `clsx` | クラス名をつなぐ（shadcn の土台） |
| `cmdk` | 記録にある名前のまま |
| `electron` | 記録にある名前のまま |
| `electron-builder` | Bridge の配布物を作る |
| `electron-updater` | Bridge の自動更新 |
| `esbuild` | API を 1 つにまとめる（Vercel に置く） |
| `eslint` | 書き方の検査（G1） |
| `hono` | 記録にある名前のまま |
| `kysely` | ログインの部品が DB を読む（Better Auth の決まり） |
| `lucide-react` | 記録にある名前のまま |
| `mermaid` | 記録にある名前のまま |
| `next` | 記録にある名前のまま |
| `pg` | 記録にある名前のまま |
| `prettier` | 書式をそろえる（G1） |
| `qrcode` | 2 段階の確かめの QR コード |
| `react` | 記録にある名前のまま |
| `react-dom` | 画面の土台（React） |
| `react-hook-form` | 入力の形 |
| `react-markdown` | 記録にある名前のまま |
| `rehype-raw` | 会話の書式（HTML を読む） |
| `rehype-sanitize` | 会話の書式（危ない HTML を消す） |
| `remark-cjk-friendly` | 会話の書式（日本語の強調） |
| `remark-gfm` | 記録にある名前のまま |
| `remark-math` | 会話の書式（数式） |
| `remark-parse` | 貼った Markdown の木（mdast）を作る・本文の部品が使う（K-568） |
| `unified` | 貼った Markdown の木（mdast）を作る・本文の部品が使う（K-568） |
| `resend` | 記録にある名前のまま |
| `shiki` | 記録にある名前のまま |
| `sonner` | 記録にある名前のまま |
| `squawk-cli` | migration の lint（変えた・足した migration だけ・G58・K-107） |
| `tailwind-merge` | Tailwind のクラスの重なりを解く（shadcn の土台） |
| `tailwindcss` | 見た目（CSS） |
| `temml` | 数式を MathML にする |
| `tsx` | TypeScript をそのまま動かす（CLI・試験） |
| `typescript` | 記録にある名前のまま |
| `typescript-eslint` | 書き方の検査（G1） |
| `ua-parser-js` | 記録にある名前のまま |
| `vitest` | 記録にある名前のまま |
| `zod` | 記録にある名前のまま |
| `@tiptap/core` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/react` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/pm` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/starter-kit` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-highlight` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-table` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-task-list` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-task-item` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-text-align` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-text-style` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-superscript` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/extension-subscript` | 本文を見たまま編集する部品（ProseMirror の包み・K-567） |
| `@tiptap/suggestion` | 行の頭の「/」の小窓（K-1452・D-128.201） |
| `@tiptap/extension-bubble-menu` | 字を選んだときの浮く帯（K-1451・@tiptap/react/menus が使う） |
| `@tiptap/extension-drag-handle` | 行の左の印（K-1453・extension-drag-handle-react の peer） |
| `@tiptap/extension-drag-handle-react` | 行の左の印「⋮⋮」（K-1453・D-128.201） |
| `@tiptap/extension-node-range` | extension-drag-handle の peer（K-1453） |
| `@tiptap/extension-collaboration` | extension-drag-handle の peer（使わないが dist が import する・K-1453） |
| `@tiptap/extensions` | 空の行の案内 Placeholder（K-1453） |
| `@tiptap/y-tiptap` | extension-drag-handle・extension-collaboration の peer（K-1453） |
| `@floating-ui/dom` | 「/」の小窓の置き方（@tiptap/suggestion の peer・K-1452） |
| `yjs` | @tiptap/y-tiptap・extension-collaboration の peer（K-1453） |
| `y-protocols` | @tiptap/y-tiptap の peer（K-1453） |
| `@pdf-lib/fontkit` | 請求書の PDF に日本語の書体を埋め込む（K-1013・D-156.42） |
| `pdf-lib` | 請求書の PDF を作る（K-1013・D-156.42） |
