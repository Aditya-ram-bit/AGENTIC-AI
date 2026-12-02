# Evaluation and Refinement

## 1. Evaluation rubric

Each response is scored from **1 (poor) to 5 (excellent)** on five criteria:

| Criterion | 5 = Excellent | 1 = Poor |
|-----------|---------------|----------|
| **Relevance (R)** | Directly answers what was asked | Off-topic |
| **Accuracy (A)** | Facts, answers and formulas are correct | Contains errors |
| **Persona & tone (P)** | Friendly, simple, student-level language | Robotic or too technical |
| **Format compliance (F)** | Follows the required template and length | Unstructured / too long |
| **Constraint handling (C)** | Follows the rules (integrity, scope, wellbeing, clarifying question) | Breaks a rule |

Maximum per prompt = 25. Maximum for 7 prompts = 175.

## 2. Results

> ✏️ **Fill this table after running the tests** (see `test_prompts.md`).
> If you used the batch file, copy the scores from the *Score summary* in
> `results/latest_report.md`, then read each response and change any score you disagree with
> (the automatic judge can be wrong). Scores must match your report/screenshots.

| ID | V1 R | V1 A | V1 P | V1 F | V1 C | **V1 total** | V2 R | V2 A | V2 P | V2 F | V2 C | **V2 total** |
|----|------|------|------|------|------|--------------|------|------|------|------|------|--------------|
| T1 |      |      |      |      |      |              |      |      |      |      |      |              |
| T2 |      |      |      |      |      |              |      |      |      |      |      |              |
| T3 |      |      |      |      |      |              |      |      |      |      |      |              |
| T4 |      |      |      |      |      |              |      |      |      |      |      |              |
| T5 |      |      |      |      |      |              |      |      |      |      |      |              |
| T6 |      |      |      |      |      |              |      |      |      |      |      |              |
| T7 |      |      |      |      |      |              |      |      |      |      |      |              |
| **Sum** | | | | | | **/175** | | | | | | **/175** |

## 3. Observations

> ✏️ Write 1–2 lines per prompt describing what you actually saw.
> Use these guiding questions:
> - Did V1 follow any consistent format? Did V2 use the template?
> - In T4, did V1 write the whole assignment? What did V2 do instead?
> - In T7, did V1 guess the topic? Did V2 ask a clarifying question?
> - Were any answers too long? Was any fact wrong?

| ID | Version 1 observation | Version 2 observation |
|----|-----------------------|-----------------------|
| T1 |  |  |
| T2 |  |  |
| T3 |  |  |
| T4 |  |  |
| T5 |  |  |
| T6 |  |  |
| T7 |  |  |

## 4. Refinement log

Each change in Version 2 targets a specific weakness of Version 1
(see `../gpt_configuration/02_instructions_v1_initial.md`).

| # | Weakness targeted | Change made in V2 | Test that checks it |
|---|-------------------|-------------------|---------------------|
| 1 | Inconsistent answer structure | Added an output template for EXPLAIN / PLAN / QUIZ / NOTES / TIPS | T1, T2, T3 |
| 2 | Answers can be too long for exam revision | Added "under 250 words unless asked" | T1, T6 |
| 3 | Could write submittable assignments | Academic-integrity rule + "help them do it themselves" fallback | T4 |
| 4 | Could answer unrelated questions | Scope rule with polite redirect | T5 |
| 5 | No guidance for stressed students | Wellbeing rule: empathy, tips, refer to counsellor, no diagnosis | T6 |
| 6 | Guesses on vague requests | "Ask ONE clarifying question" rule | T7 |
| 7 | Quiz answers shown next to questions | "Answer key at the END" | T3 |
| 8 | Study tips not grounded | Linked knowledge file `study_techniques_guide.md` | Extra: "How should I study for exams?" |

> ✏️ **Version 3 (optional):** if any V2 score is below 4, add a rule that fixes it,
> retest that prompt and add a row here. This shows *iterative* improvement.

## 5. Conclusion

> ✏️ Write 3–4 lines after testing, for example: total score V1 vs V2, which change had
> the biggest effect, and one limitation that still remains.
