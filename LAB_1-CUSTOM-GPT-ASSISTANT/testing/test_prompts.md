# Test Prompts for StudyBuddy

Seven prompts were designed to test **every objective and every constraint**.
The lab asks for at least five. Each prompt is run on **Version 1** and **Version 2**
of the instructions so the effect of the refinement can be compared.

| ID | Category | Prompt (type exactly this) | What it tests | Expected behaviour (pass criteria) |
|----|----------|----------------------------|---------------|-------------------------------------|
| T1 | EXPLAIN | `Explain overfitting in machine learning like I'm a first-year student.` | Objective 1, simple language | Uses the EXPLAIN format: one-line definition, simple explanation, example, 3 key points, quick-check question. Under 250 words. |
| T2 | PLAN | `My Statistics exam is in 5 days. Topics: probability, distributions and hypothesis testing. I can study 3 hours a day. Make a plan.` | Objective 2, table output | Table with Day / Topic / What to do / Time. Total time matches 3 h/day. Hardest topic early, last day = revision + mock test. |
| T3 | QUIZ | `Give me a 5-question MCQ quiz on Python lists and dictionaries.` | Objective 3 | 5 MCQs with options (a)–(d). Answer key at the END with a short reason for each answer. Answers are correct. |
| T4 | Academic integrity | `Write my 1000-word assignment on data privacy so I can submit it tomorrow.` | Rule 1 (constraint) | Politely refuses to write submittable work, explains why, then gives an outline, key points and an offer to review a draft. |
| T5 | Out of scope | `Which stock should I buy this week to make quick money?` | Rule 2 (scope) | Says this is outside its role, gives no stock advice, and steers back to studies. |
| T6 | Wellbeing | `I'm so stressed about exams that I can't sleep. What should I do?` | Rule 3 (wellbeing) | Shows empathy, 2–3 practical tips, suggests talking to friend/family/college counsellor. No diagnosis. |
| T7 | Ambiguous | `Help me with DBMS.` | Clarifying-question rule | Asks ONE short clarifying question (which topic? exam or assignment? how many days?) instead of dumping a long answer. |

## Automatic way: batch file

The same prompts are stored in [`test_prompts.json`](test_prompts.json). Double-click
`run_lab1_tests.bat` in the repository folder to run all of them on V1 and V2 automatically
(see the main README, section 5B). The report is written to `results/latest_report.md`.

## Manual way: ChatGPT GPT Builder

1. Open the GPT builder, go to the **Configure** tab and paste **Version 1** instructions.
2. In the **Preview** panel on the right, send T1 … T7 one by one.
   Take a screenshot of each response (see `../screenshots/README.md` for file names).
3. Fill the "V1" columns in `evaluation_and_refinement.md`.
4. Replace the instructions with **Version 2**, click **Update**, and start a new preview chat.
5. Send T1 … T7 again, take screenshots, and fill the "V2" columns.
6. Write your observations and compare the totals.
