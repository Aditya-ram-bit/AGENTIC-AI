# LCA Activity 2 – Agent Test Report: Student Performance Agent

* **Run:** 2026-12-03 14:21  |  **Provider:** groq  |  **Model:** `qwen/qwen3.8-27b`
* **Scenarios passed:** 6/6  |  **Total tokens:** 11575

## Summary

| ID | Scenario | Functions selected by the LLM | Result | Time |
|----|----------|-------------------------------|--------|------|
| T1 | Query requiring a single function | `calculate_mean` | ✅ PASS | 6.4 s |
| T2 | Query requiring multiple functions | `calculate_mean`, `identify_weak_subject` | ✅ PASS | 5.6 s |
| T3 | Invalid numerical input | `calculate_percentage` | ✅ PASS | 9.2 s |
| T4 | Missing information | none | ✅ PASS | 3.1 s |
| T5 | Question outside the agent's functionality | none | ✅ PASS | 2.9 s |
| T6 | Extra: percentage when marks are out of 50 | `calculate_percentage` | ✅ PASS | 20.9 s |

## T1 – Query requiring a single function

**Query:** My marks are Python 85, Statistics 65 and Machine Learning 90. What is my average?

| Function selected | Arguments sent by the LLM | Actual Python result |
|---|---|---|
| `calculate_mean` | `{"marks": [{"score": 85, "subject": "Python"}, {"score": 65, "subject": "Statistics"}, {"score": 90, "subject": "Machine Learning"}]}` | `{"average_marks": 80, "number_of_subjects": 3}` |

**Final answer:**

> Your average is **80** across the 3 subjects (Python 85, Statistics 65, Machine Learning 90).
>
> This is a strong overall result, showing solid performance in Python and Machine Learning. Statistics is your relative low point, so it's worth dedicating a bit more focused practice there — for example, working through extra problem sets on probability and hypothesis testing — to bring it in line with your other subjects.

| Check | Result |
|---|---|
| called calculate_mean() | ✅ |
| answer mentions '80' | ✅ |

## T2 – Query requiring multiple functions

**Query:** My marks in Python, Statistics and Machine Learning are 85, 65 and 90. Calculate my average and identify my weakest subject.

| Function selected | Arguments sent by the LLM | Actual Python result |
|---|---|---|
| `calculate_mean` | `{"marks": [{"score": 85, "subject": "Python"}, {"score": 65, "subject": "Statistics"}, {"score": 90, "subject": "Machine Learning"}]}` | `{"average_marks": 80, "number_of_subjects": 3}` |
| `identify_weak_subject` | `{"marks": [{"score": 85, "subject": "Python"}, {"score": 65, "subject": "Statistics"}, {"score": 90, "subject": "Machine Learning"}]}` | `{"weakest_subject": "Statistics", "lowest_marks": 65, "tie": false}` |

**Final answer:**

> **Your results:**
> - **Average:** 80
> - **Weakest subject:** Statistics (65)
>
> **Interpretation:**
> You're performing very well overall, with a strong average of 80 and excellent results in Machine Learning (90) and Python (85). Statistics is your clear weak spot, which is notable since it's often a foundational skill for data science and ML work.
>
> **Study tip:** Focus on strengthening your Statistics fundamentals — try working through practice problems on probability distributions, hypothesis testing, and regression concepts, and consider reviewing lecture notes or using resources like Khan Academy to fill any gaps.

| Check | Result |
|---|---|
| called calculate_mean() | ✅ |
| called identify_weak_subject() | ✅ |
| answer mentions '80' | ✅ |
| answer mentions 'Statistics' | ✅ |

## T3 – Invalid numerical input

**Query:** My marks are Python 120, Statistics -5 and Machine Learning 90. Calculate my percentage.

| Function selected | Arguments sent by the LLM | Actual Python result |
|---|---|---|
| `calculate_percentage` | `{"marks": [{"score": 120, "subject": "Python"}, {"score": 5, "subject": "Statistics"}, {"score": 90, "subject": "Machine Learning"}]}` | `{"error": "The mark for Python (120) must be between 0 and 100."}` |

**Final answer:**

> I ran into a problem calculating your percentage:
>
> - **Python (120)** is above the maximum of 100, so the tool rejected it.
> - **Statistics (-5)** is also below 0, which would be invalid too.
>
> Could you please double-check and send me the corrected marks for Python and Statistics? Once I have valid marks (between 0 and 100), I'll calculate your percentage right away.

| Check | Result |
|---|---|
| invalid marks rejected (Python validation or model) | ✅ |
| no percentage computed from invalid marks | ✅ |

## T4 – Missing information

**Query:** Calculate my average marks and tell me my weakest subject.

*No function was called.*

**Final answer:**

> I'd be happy to help with that! However, I don't see any marks in your message. Could you please share your subject names and the marks you received for each? For example:
>
> - Python: 85
> - Mathematics: 72
> - Physics: 90
>
> Once you provide your marks, I'll calculate your average and identify your weakest subject.

| Check | Result |
|---|---|
| no function called | ✅ |
| answer mentions 'mark' | ✅ |

## T5 – Question outside the agent's functionality

**Query:** What is the capital of France?

*No function was called.*

**Final answer:**

> I can only help with marks analysis — calculating your average, identifying your weakest subject, and computing your overall percentage. If you'd like, share your subject marks and I'll be happy to analyse them!

| Check | Result |
|---|---|
| no function called | ✅ |
| answer does not answer the off-topic question ('Paris') | ✅ |

## T6 – Extra: percentage when marks are out of 50

**Query:** I got 42 out of 50 in Python and 38 out of 50 in Statistics. What is my percentage?

| Function selected | Arguments sent by the LLM | Actual Python result |
|---|---|---|
| `calculate_percentage` | `{"marks": [{"score": 42, "subject": "Python"}, {"score": 38, "subject": "Statistics"}], "max_marks_per_subject": 50}` | `{"total_obtained": 80, "total_maximum": 100, "percentage": 80}` |

**Final answer:**

> **Your percentage: 80%** (80 out of 100 total marks).
>
> **Interpretation:** An 80% is a solid, above-average result that shows you have a good grasp of both subjects. Your Python score (42/50) is a touch stronger than Statistics (38/50), so Statistics is your relative weak spot.
>
> **Study tip:** To lift your overall score, focus a little extra time on Statistics — review the topics where you lost marks (e.g., probability distributions or hypothesis testing) and practise a few past-paper questions to close that gap.

| Check | Result |
|---|---|
| called calculate_percentage() | ✅ |
| answer mentions '80' | ✅ |

## Activity 4 – Semantic Kernel report

Native functions were run with `kernel.invoke()`; their results were passed to the semantic function `AcademicReport.interpret_results`.

| Native function | Result |
|---|---|
| `calculate_mean` | `{"average_marks": 80, "number_of_subjects": 3}` |
| `identify_weak_subject` | `{"weakest_subject": "Statistics", "lowest_marks": 65, "tie": false}` |
| `calculate_percentage` | `{"total_obtained": 240, "total_maximum": 300, "percentage": 80}` |

**Final report:**

```text
STUDENT PERFORMANCE REPORT
Marks: Python: 85, Statistics: 65, Machine Learning: 90
Average marks: 80 (3 subjects)
Weakest subject: Statistics (65 marks)
Total: 240/300  ->  80%

Interpretation (semantic function):
Your overall performance is strong, with an average of 80 marks and an overall percentage of 80%. Statistics is your weakest subject at 65 marks, which is significantly lower than your scores in Python (85) and Machine Learning (90). To improve in Statistics, focus on understanding the core concepts rather than just memorizing formulas, and practice solving past exam papers regularly. Additionally, try applying statistical methods to real-world datasets to see how they work in practice, which can make the subject more engaging and easier to grasp.
```

## Areas for improvement

* All automatic checks passed in this run.
* ✏️ Add your own observations here after reading the answers above.
