# PREREG: experiment 06, three more models inside the pass@1 gaps, and a thinking-mode Qwen3 run

Dated 2026-11-30 (Mon). Written and committed BEFORE any experiment-06 sampling (pilot, new models or thinking runs) and
before any experiment-06 number is computed on any data. Follows experiment 04 (MATH-500, commit 159e1f5) and experiment 05
(GSM8K, preregistered by Cursor in commit f234d40; sampled by Grok on mercury2 on 2026-11-26/27).

Disclosure: before this file, the exp 05 line in the lab log (`agent-sync` assistants/experiments.md, 2026-11-27) was read: the ten
models on GSM8K gave primary tau 0.956 (1 of 45 discordant) and secondary tau 0.911. Exp 05's own PREREG and results are its own;
this experiment adds models and a mode and does not re-decide exp 05's verdict.

## Questions
- A (second benchmark, no new sampling): the exp-05 GSM8K samples of the ten models are re-scored here with the exp-05 scripts, as an
  independent re-run of its analysis (same rule, same seed 20261126), so the 13-model rows below rest on one analysis code path.
- B (three more models, close pairs): with three more models whose pass@1 sits inside the existing gaps, does format-robust SC
  (SC_fr) still rank like format-robust pass@1 (pass@1_fr)? Tested on GSM8K (the second benchmark, primary) and on MATH-500.
- C (thinking mode): Qwen3-4B and Qwen3-8B with thinking on. Does SC_fr still rank them against the non-thinking models like
  pass@1_fr does?

## Frozen definitions (all from exp 04 / 05, unchanged)
- Extractor `experiments/04_format_robust_sc_and_more_models/scripts/fr_extract.py`; answer key and gold match = exp 03's `canon_key`
  and `gold_ok` (Math-Verify). Unextractable (tier none) = SC 0 and wrong. SC item = fraction of the other n-1 samples with the same key;
  model SC = mean over problems. Sampler: temperature 1.0, top_p 0.95, seed 0, boxed-answer prompt (same text as exp 03-05).
- Benchmarks: MATH-500 (`experiments/tfa-vs-judge/runs/bon_math_tasks.jsonl`, 500 problems) and GSM8K test (1319 problems, frozen by
  exp 05: dataset revision 740312add88f781978c0658806c59bc2815b9866, task hash 2ab55b8ba24d95e56625bf32c8be06010990fce4b0f4c08bb44d289f68cfb587).
- Rule (exp 04 Part B, unchanged), on M models, Kendall tau-b of SC_fr vs pass@1_fr and the discordant pairs:
  YES: tau >= 0.80 AND every discordant pair has a pass@1_fr gap < 0.05 AND bootstrap P(tau >= 0.733) >= 0.80.
  NO: tau < 0.60 OR any discordant gap >= 0.10. INCONCLUSIVE otherwise. Ties are not discordant.
- Bootstrap: 2000 resamples of problems, one resample shared by all models, seed 20261130, written to `results/bootstrap_seed.json`
  before any resample. Close pair = pass@1_fr gap < 0.05.

## Part B: choosing the three models (rule frozen now, pilot run after this commit)
Existing ten models: MATH-500 pass@1_fr from exp 04 (0.724 Qwen2.5-7B, 0.714 Qwen3-8B, 0.710 Qwen3-4B, 0.640 Qwen3-1.7B, 0.571
Qwen3.5-4B, 0.506 DeepSeek-Math-7B-RL, 0.413, 0.397, 0.239, 0.105). The target range from exp 04's Next step is pass@1 in [0.55, 0.70].
Candidate list, fixed in this order (all non-thinking / default chat mode, bf16, on skampere1; Phi-3-mini and Qwen3-32B-AWQ are not on
the host in usable form; base-only checkpoints are excluded):
1. Qwen/Qwen3.5-9B  2. Qwen/Qwen3-Coder-30B-A3B-Instruct  3. Qwen/Qwen3.6-27B  4. Qwen/Qwen3-14B  5. Qwen/Qwen3.5-2B  6. Qwen/Qwen3.5-0.8B
Pilot: every candidate, MATH-500, all 500 problems, n = 2, the exp-03 sampler (max 1024 tokens; Qwen3.x in non-thinking mode),
pass@1_fr only (no SC computed from the pilot). The pilot's samples are not reused for SC.
Selection: eligible = pilot pass@1_fr in [0.55, 0.70]. Score of an eligible candidate = number of the ten existing models within 0.05 of it
in MATH-500 pass@1_fr (the close pairs it creates). Take the three with the highest score; ties by candidate-list order. If fewer than
three are eligible, fill the remainder with the non-eligible candidates nearest to the range, taken in order of distance, and report them
as outside the range. The selection is not revisited after the n = 16 samples exist. A selected model that fails to run is replaced by the next
candidate in the same ordering, and RESULTS says so.
Selected models are then sampled with n = 16, the exp-03 sampler, on BOTH MATH-500 (500 problems) and GSM8K (1319 problems).

## Part B endpoint
Primary: GSM8K, the ten exp-05 models + the three new ones (M = 13, 78 pairs), SC_fr vs pass@1_fr, rule above.
Secondary (same rule, own verdict): MATH-500, the ten exp-04 models + the three new ones (M = 13).
Also reported for each benchmark: close pairs before (10 models) and after (13), and the share of close pairs that are concordant;
SC_fr vs the benchmark's own scoring as in exp 05 (GSM8K official grader: extracted answer equal to the gold string after `####`, commas removed)
as a secondary column; S1 (no fallback on samples cut at max_tokens) and S2 (boxed and phrase tiers only) as descriptive sensitivities.
Truncation rate (finish_reason length) is reported per model.

## Part C: thinking-mode Qwen3
Models: Qwen/Qwen3-4B and Qwen/Qwen3-8B with `enable_thinking=True`. Same sampler (temperature 1.0, top_p 0.95, seed 0) and prompt.
max_tokens 8192 (max_model_len 10240). n = 8 samples per problem (cost). Problems: the first 200 problems of the MATH-500 task file and the
first 300 of the GSM8K task file (file order), fixed now.
Answer text of a thinking sample = the text after the last `</think>`. A sample with no `</think>` (cut off inside the thinking) has no answer text
and is unextractable (tier none; SC 0 and wrong). The fallback extractor is applied to the answer text. Sensitivity C-S1: the extractor on the whole
text when `</think>` is missing.
Comparison set per benchmark: the 13 non-thinking models, scored on the same first 200 / 300 problems with their first 8 samples, plus the two thinking
models (M = 15, 105 pairs). SC_fr vs pass@1_fr, same rule, reported as "subset, n = 8" and labelled so; the bootstrap is over the 200 / 300 problems.
Also reported: for each thinking model against its non-thinking sibling, whether SC_fr and pass@1_fr order them the same way; the truncation rate
(finish length) and the share of samples without `</think>`; mean generated characters.

## Overall takeaway rule (written now)
Takeaway "yes" when the primary (GSM8K, 13 models) is YES. "No" when the primary is NO. "Inconclusive" otherwise. MATH-500 secondary and Part C are
reported beside it with their own verdicts and never change the takeaway; if the secondary or Part C is NO the takeaway line says so.

## Predictions (frozen guesses)
- Part B GSM8K: YES about 45%, INCONCLUSIVE about 40%, NO about 15% (GSM8K pass rates compress at the top, so close pairs are many).
- Part B MATH-500: YES about 55%, INCONCLUSIVE 35%, NO 10%.
- Part C: thinking models rank above their non-thinking siblings on both scores about 85%; verdict YES about 40% (the top of the ranking is
  compressed and n = 8 on 200-300 problems is noisy), INCONCLUSIVE about 45%, NO 15%.
- At least 2 of the 6 candidates land in [0.55, 0.70] about 70%.

## Deviations
Any change after this commit is listed under "Deviations" in RESULTS.md with its reason; the frozen rules above are not edited.
