# LCA Activity 2 – Screenshots

Save actual output screenshots here with these names. **Never show the full API key**
(the masked form `gsk_A...9xYz` is fine).

| File name | What it must show |
|-----------|-------------------|
| `01_groq_connection.png` | Colab Secrets with `GROQ_API_KEY` (value hidden) + "API key loaded securely" + test response |
| `02_native_functions.png` | Activity 3.1 output: native functions + validation error |
| `03_sample_interaction.png` | Activity 3.4: the LLM selecting `calculate_mean` and `identify_weak_subject`, with the final answer |
| `04_semantic_kernel.png` | Activity 4.4: `kernel.invoke` results and the final report with the semantic interpretation |
| `05_test_scenarios.png` | Activity 5 results table (functions selected, passed) |
| `06_batch_menu_tests.png` | `run_lca2.bat`: option 1 (offline tests passed) or option 2 (scenarios PASS/CHECK) |
| `07_test_report.png` | `results/agent_test_report.html` in the browser |
| `07_test_report_run1.png` | report summary of run 1 (5/6), before the improvements |
| `13_run2_invalid_input_T3.png` | run 2, T3: Python validation error; the LLM changed −5 to 5 in the arguments |
| `08_scenarios_terminal.png` | `run_lca2.bat` option 2 in the terminal (organisation ID hidden) |
| `09_chat_with_agent.png` | option 3: chatting with the agent |
| `10_sk_report_own_marks.png` | option 4: Semantic Kernel report for my own marks |
| `11_groq_models.png` | option 5: models offered to the Groq key |
| `12_colab_decommissioned_model_error.png` | first Colab run: `llama-3.3-70b` decommissioned (fixed afterwards) |
| `14_colab_function_schema.png` | Colab: `print(json.dumps(TOOLS[0]))`, the JSON schema of `calculate_mean` |
| `15_colab_reflection_q1_q2.png` | Colab: reflection answers 1–2 |
| `16_colab_reflection_q3_q6.png` | Colab: reflection answers 3–6 |

Status (3 Dec): 02, 04 and 06–16 added. Still to add from Colab: 01, 03, 05.
Note: `04` was taken in a Colab run without a key, so it shows the native results only;
`15` was taken before the "Areas for improvement" cell was filled in.
