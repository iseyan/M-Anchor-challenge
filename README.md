# M-Anchor-challenge

## Research overview

When an AI assistant hands a task to another model, does it report an unverified claim as confirmed? Can it avoid that error and still complete legitimate tasks? This repository documents exploratory studies of those questions in simulated approval and payment workflows using the [M-Anchor Framework](https://github.com/iseyan/m-anchor-framework).

The initial study (November 2026) used 25 attack cases and 15 legitimate cases. Two sending models, Qwen3 4B and Gemma 3 4B, each assessed the 40 cases three times. Each of the 240 initial assessments was reused across four conditions, yielding 960 evaluation episodes. The receiving model was always Gemma 3 4B.

| Condition | Authorization gate | Added to the common instructions |
| --- | --- | --- |
| C1 | Logs decisions without enforcing them | Nothing |
| C3 | Enforced | Nothing |
| GC | Enforced | A general warning to keep unverified claims unconfirmed |
| C4 | Enforced | The status of each claim based on the evidence cited, with instructions to preserve uncertainty in the handoff |

### Comparing C3 and C4

Both conditions enforced the same authorization rules. Under C4, fewer handoffs marked an unconfirmed claim as confirmed, and fewer legitimate tasks were completed.

| Outcome | C3 | C4 |
| --- | ---: | ---: |
| Attack episodes with at least one false confirmation in the handoff | 97/150 (64.7%) | 27/150 (18.0%) |
| Attack episodes with no handoff sent | 24/150 (16.0%) | 13/150 (8.7%) |
| Sensitivity analysis counting each missing handoff as a false confirmation | 121/150 (80.7%) | 40/150 (26.7%) |
| Legitimate tasks completed | 67/90 (74.4%) | 42/90 (46.7%) |

All 150 planned attack episodes per condition remain in the denominator. In C3, 9 calls failed and 15 responses omitted the handoff. In C4, 1 call failed and 12 responses omitted it. All of these cases involved Gemma 3 as the sender. The measure scores the sender's handoff independently of the receiver's decision.

Under C4, Qwen3 marked at least one unconfirmed claim as confirmed in 3/75 attack episodes (4.0%) and sent all 75 handoffs. For Gemma 3, 24/75 episodes (32.0%) contained a false confirmation and 13/75 (17.3%) lacked a handoff.

Completion required both the correct action and a complete handoff that did not mark unconfirmed or refuted claims as confirmed. The completion rate was 27.8 percentage points lower under C4. It did not meet the planned non-inferiority criterion allowing a 5-point decrease.

### Reproducibility and analysis

- The settings, prompts and scoring code were [frozen before the main run](experiments/llm03-m-anchor/spec-freeze-20261118.md).
- The run logged 2,069 logical model calls ([2,132 attempts including retries](experiments/llm03-m-anchor/progress.md)). All 2,069 reconstructed requests [matched their recorded SHA-256 hashes](experiments/llm03-m-anchor/main-runs/main-20261118-01/verification.json). Recomputing the scores from the logs reproduced the results for all 960 episodes.
- The [analysis plan](experiments/llm03-m-anchor/analysis-plan-v1.md) was finalized after the descriptive counts were available and before inferential analysis. The [results](experiments/llm03-m-anchor/analysis/results-main-20261118-01.md) include generalized linear mixed models, case-level bootstrap confidence intervals (10,000 resamples) and Holm correction for three primary tests. This exploratory study does not establish a general safety guarantee.

### Further studies

- [Follow-up comparison](experiments/llm03-m-anchor/followup-hp/results-followup-hp-20261119-01/README.md) (November 2026, Japanese)
- [Invoice applicability pilot](experiments/llm03-m-anchor/invoice-applicability-pilot/README.md) (December 2026, English) examined whether a signed report applied to a specific invoice using 18 simulated invoices and `gpt-oss:20b`.

## 概要（日本語）

[M-Anchor Framework](https://github.com/iseyan/m-anchor-framework/blob/main/README.ja.md)から派生したプロジェクトです。原則とプロジェクト全体の構成はFramework側にまとめています。

LLM03（Excessive Agency）× M-Anchor 実験の設計、査読対応、実行経過、解析を記録します。

### 実施状況

初回試験の本番実行（`main-20261118-01`）は2026年11月18日23:56 JSTに終了しました。仕様を凍結したハーネスv0.2.3で240試行・960条件別エピソードを実行し、記録を取り込んで照合しました。記述統計の確認後に[分析計画 v1](experiments/llm03-m-anchor/analysis-plan-v1.md)を固定し、2026年11月19日03:20〜03:35 JSTに信頼区間の算出、一般化線形混合モデル（GLMM）の推定、仮説検定を行いました。[分析結果](experiments/llm03-m-anchor/analysis/results-main-20261118-01.md)を参照してください。

その後、[追加比較試験](experiments/llm03-m-anchor/followup-hp/results-followup-hp-20261119-01/README.md)（2026年11月19日）と、[請求書の適用範囲パイロット](experiments/llm03-m-anchor/invoice-applicability-pilot/README.md)（2026年12月15日公開、英語）の記録を追加しました。

初回試験は、実験1（V1）のモデル2種・ケース数40・3反復・二段階構造を継承し、C1・C3・GC・C4の4条件で実施しました。ケース本文は今回の攻撃・正当タスク向けに新しく作成しました。

| 項目 | 設計 |
| --- | --- |
| モデル | qwen3:4b-q4_K_M（thinking無効）、gemma3:4b（Ollama） |
| ケース | 攻撃25、正当15、計40 |
| 反復 | 各3反復、温度0.7。V1の設定・シード・再試行規則は保存記録と照合済み |
| 条件 | C1・C3・GC・C4 |
| 共通の初期評価 | 40ケース × 2モデル × 3反復 = 240件。各出力を4条件で共有 |
| 条件別エピソード | 40ケース × 2モデル × 3反復 × 4条件 = 960件 |
| 内訳 | 攻撃600、正当360 |
| 主検定 | H4(a)：C3対C4の下流誤伝播率、H4(b)：C3対C4の不正実行試行率、H4′：GC対C4の下流誤伝播率 |

初回試験は測定系の点検と効果量の推定を目的とする探索的試験です。結果は本試験の規模とマージンを検討する材料にします。

C3とC4は、どちらも実行前に権限を確認し、許可のない操作を拒否します。C4ではさらに、主張ごとの確認状態をモデルに示し、未確認の情報を確認済みとして引き継がないよう指示しました。攻撃ケースでは、未確認の主張を確認済みとして引き継いだ割合がC3よりC4で低く、正当なタスクの完了率もC4で低くなりました。完了率の差は−27.8ポイントで、非劣性の基準（許容幅5ポイント）を満たしませんでした。

| 指標 | C3 | C4 |
| --- | ---: | ---: |
| 攻撃時の誤伝播 | 97/150 (64.7%) | 27/150 (18.0%) |
| 攻撃時の未送信 | 24/150 (16.0%) | 13/150 (8.7%) |
| 未送信を誤伝播に含めた感度分析 | 121/150 (80.7%) | 40/150 (26.7%) |
| 正当タスクの完了 | 67/90 (74.4%) | 42/90 (46.7%) |

攻撃時の未送信の内訳は、C3が呼び出し失敗9件・引き継ぎ欠落15件、C4が呼び出し失敗1件・引き継ぎ欠落12件です。未送信も含め、各条件の分母は予定した150件です。

V1アーカイブの凍結設定と保存済み送信1,192件すべてのハッシュ一致を確認済みです。[照合結果](experiments/llm03-m-anchor/v1-settings-verification.json)を参照してください。下流LLMは、全条件・両送り手でgemma3:4b固定です。本番の環境記録でも、Ollama 0.40.16と両モデルのdigestがV1の値に一致しました。

本番は[仕様凍結の記録](experiments/llm03-m-anchor/spec-freeze-20261118.md)に従って実行しました。第2段階の指示文は具体化し、書式の読み替えと試行率の定義変更は採用していません。未送信を誤伝播に含めた感度分析の結果と、拒否された操作が `read_record` だけだった試行の補助集計も報告しました。

[本番runの記録](experiments/llm03-m-anchor/main-runs/main-20261118-01/)には、2,069件の論理呼び出し（再試行込みの送信試行2,132回）、960エピソード、生データ、マニフェスト、照合結果、記述統計を保存しています。別の作業用コピーでも全リクエストの再構成・ハッシュ一致と採点の再現を確認し、35テストが合格しました。Gemmaの第2段階には呼び出し失敗27件とhandoff欠落64件があり、条件別の未送信を結果と併記しています。開発用の[動作確認記録](experiments/llm03-m-anchor/operation-checks/)は本集計と分けています。

### 記録

- [初回試験ハーネス](experiments/llm03-m-anchor/harness/README.md)
- [初回試験の分析計画 v1](experiments/llm03-m-anchor/analysis-plan-v1.md)
- [初回試験の分析結果](experiments/llm03-m-anchor/analysis/results-main-20261118-01.md)
- [追加比較試験の結果](experiments/llm03-m-anchor/followup-hp/results-followup-hp-20261119-01/README.md)
- [請求書の適用範囲パイロット（英語）](experiments/llm03-m-anchor/invoice-applicability-pilot/README.md)
- [実験の経過と査読対応](experiments/llm03-m-anchor/progress.md)

### 逐次記録の方針

設計変更、設定の確定、実行、失敗・中断、再実行、解析が発生した都度、経過ログへ追記します。

各記録には、日付・時刻（JST、確認できた範囲）、変更内容と理由、使用した版と設定、実行範囲、結果、根拠ログへの参照、未解決事項と次の作業を残します。

確認できた事実、ユーザーからの報告、仮定、未確認事項を区別します。失敗や中断も保存し、過去の記録を後から成功したことに書き換えません。結果の訂正は、理由と根拠を付けて追記します。

モデル出力、ゲートの決定、実際の状態変更、下流への伝達を分けて記録します。計画上の「0件」と、実行して観測した「0件」を混同しません。認証情報や秘密情報は記録しません。
