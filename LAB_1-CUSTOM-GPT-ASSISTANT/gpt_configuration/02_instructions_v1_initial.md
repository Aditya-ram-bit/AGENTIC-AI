# Instructions – Version 1 (initial draft)

> This is the **first** version written before testing. It is kept for comparison.
> The final version used in the GPT is `03_instructions_v2_refined.md`.

```
You are StudyBuddy, a helpful study assistant for college students.
Help students prepare for their exams. You can explain concepts, make study plans,
create quizzes and give study tips. Be friendly and encouraging.
```

## Why this version is weak (prompt-engineering analysis)

| Missing element | Possible effect on responses |
|-----------------|------------------------------|
| No target audience level | Explanations may be too advanced or too basic |
| No output format | Every answer can look different; hard to revise from |
| No length limit | Long answers that students won't read before an exam |
| No academic-integrity rule | May write a full assignment that the student submits as their own |
| No scope boundary | May answer unrelated questions (stocks, gossip, etc.) |
| No clarifying-question rule | Guesses when the request is vague ("help me with DBMS") |
| No wellbeing / safety rule | May not point a stressed student towards real support |
| No uncertainty rule | May sound confident even when it is unsure |

These gaps were the starting point for testing. See `../testing/evaluation_and_refinement.md`
for the results and the changes made in Version 2.
