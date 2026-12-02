# Experiment 07 tables (MATH-500, n=16)

## The three models, 1024 vs 2048 tokens

| model | trunc 1024 | trunc 2048 | p@1_fr 1024 | p@1_fr 2048 | SC_fr 1024 | SC_fr 2048 |
|---|---|---|---|---|---|---|
| Qwen3.6-27B (non-thinking) | 0.433 | 0.157 | 0.599 | 0.845 | 0.571 | 0.819 |
| Qwen3.5-9B (non-thinking) | 0.452 | 0.195 | 0.578 | 0.810 | 0.540 | 0.773 |
| Qwen3-Coder-30B-A3B-Instruct | 0.293 | 0.102 | 0.706 | 0.845 | 0.690 | 0.831 |

## 13-model ranking A_1024

tau 0.897, D 4, max discordant gap 0.017874999999999974, boot P(tau>=0.733) 1.0, verdict YES
close pairs 11, concordant 7

| model | trunc | p@1_fr | SC_fr |
|---|---|---|---|
| Llama-3.1-8B-Instruct | 0.000 | 0.397 | 0.308 |
| Qwen2.5-7B-Instruct | 0.091 | 0.724 | 0.686 |
| Qwen3-4B (non-thinking) | 0.241 | 0.710 | 0.680 |
| Qwen3-1.7B (non-thinking) | 0.258 | 0.640 | 0.595 |
| DeepSeek-Math-7B-RL | 0.076 | 0.506 | 0.494 |
| Mistral-7B-Instruct-v0.2 | 0.139 | 0.105 | 0.069 |
| Qwen3-8B (non-thinking) | 0.252 | 0.714 | 0.678 |
| Qwen3.5-4B (non-thinking) | 0.452 | 0.571 | 0.520 |
| Llama-3-8B-Instruct | 0.032 | 0.239 | 0.164 |
| DeepSeek-Math-7B-Instruct | 0.035 | 0.413 | 0.346 |
| Qwen3.6-27B (non-thinking) | 0.433 | 0.599 | 0.571 |
| Qwen3.5-9B (non-thinking) | 0.452 | 0.578 | 0.540 |
| Qwen3-Coder-30B-A3B-Instruct | 0.293 | 0.706 | 0.690 |

## 13-model ranking B_2048

tau 0.949, D 2, max discordant gap 0.004250000000000087, boot P(tau>=0.733) 1.0, verdict YES
close pairs 7, concordant 5

| model | trunc | p@1_fr | SC_fr |
|---|---|---|---|
| Llama-3.1-8B-Instruct | 0.000 | 0.397 | 0.308 |
| Qwen2.5-7B-Instruct | 0.091 | 0.724 | 0.686 |
| Qwen3-4B (non-thinking) | 0.241 | 0.710 | 0.680 |
| Qwen3-1.7B (non-thinking) | 0.258 | 0.640 | 0.595 |
| DeepSeek-Math-7B-RL | 0.076 | 0.506 | 0.494 |
| Mistral-7B-Instruct-v0.2 | 0.139 | 0.105 | 0.069 |
| Qwen3-8B (non-thinking) | 0.252 | 0.714 | 0.678 |
| Qwen3.5-4B (non-thinking) | 0.452 | 0.571 | 0.520 |
| Llama-3-8B-Instruct | 0.032 | 0.239 | 0.164 |
| DeepSeek-Math-7B-Instruct | 0.035 | 0.413 | 0.346 |
| Qwen3.6-27B (non-thinking) | 0.157 | 0.845 | 0.819 |
| Qwen3.5-9B (non-thinking) | 0.195 | 0.810 | 0.773 |
| Qwen3-Coder-30B-A3B-Instruct | 0.102 | 0.845 | 0.831 |
