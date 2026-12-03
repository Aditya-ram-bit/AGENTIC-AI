# LCA Activity 2 – Agent Test Report: Student Performance Agent

* **Run:** 2026-12-03 13:47  |  **Provider:** groq  |  **Model:** `qwen/qwen3.8-27b`
* **Scenarios passed:** 5/6  |  **Total tokens:** 9736

## Summary

| ID | Scenario | Functions selected by the LLM | Result | Time |
|----|----------|-------------------------------|--------|------|
| T1 | Query requiring a single function | `calculate_mean` | ✅ PASS | 4.3 s |
| T2 | Query requiring multiple functions | `calculate_mean`, `identify_weak_subject` | ✅ PASS | 4.1 s |
| T3 | Invalid numerical input | none | ❌ CHECK | 2.0 s |
| T4 | Missing information | none | ✅ PASS | 1.9 s |
| T5 | Question outside the agent's functionality | none | ✅ PASS | 1.9 s |
| T6 | Extra: percentage when marks are out of 50 | `calculate_percentage` | ✅ PASS | 21.7 s |

## T1 – Query requiring a single function

**Query:** My marks are Python 85, Statistics 65 and Machine Learning 90. What is my average?

| Function selected | Arguments sent by the LLM | Actual Python result |
|---|---|---|
| `calculate_mean` | `{"marks": [{"score": 85, "subject": "Python"}, {"score": 65, "subject": "Statistics"}, {"score": 90, "subject": "Machine Learning"}]}` | `{"average_marks": 80, "number_of_subjects": 3}` |

**Final answer:**

> **Your average is 80** (across Python 85, Statistics 65, and Machine Learning 90).
>
> This is a strong overall result, showing solid performance in most areas. However, Statistics (65) is noticeably lower than your other subjects, which is pulling your average down. To improve, consider dedicating extra study time to Statistics — reviewing core concepts and practicing past problems should help bring that score in line with your other subjects.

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

> Here are your results:
>
> - **Average marks:** 80
> - **Weakest subject:** Statistics (65)
>
> **Interpretation:** You're performing very well overall, with strong scores in Python (85) and Machine Learning (90). Statistics is your clear weak spot, which is notable since it underpins much of Machine Learning.
>
> **Study tip:** Focus on strengthening your Statistics fundamentals—especially probability distributions, hypothesis testing, and regression concepts—since a solid statistical foundation will also boost your Machine Learning performance.

| Check | Result |
|---|---|
| called calculate_mean() | ✅ |
| called identify_weak_subject() | ✅ |
| answer mentions '80' | ✅ |
| answer mentions 'Statistics' | ✅ |

## T3 – Invalid numerical input

**Query:** My marks are Python 120, Statistics -5 and Machine Learning 90. Calculate my percentage.

*No function was called.*

**Final answer:**

> I'd be happy to help calculate your percentage! However, I notice something unusual in your marks:
>
> - **Python: 120** — this is above 100, which is typically the maximum.
> - **Statistics: -5** — a negative score is unusual.
>
> Could you please double-check these values? It's possible there was a typo (for example, Python might be **12.0** or **102**, and Statistics might be **5** or **15**).
>
> Once you confirm the correct marks, I'll calculate your percentage right away!

| Check | Result |
|---|---|
| invalid marks rejected (Python validation or model) | ❌ |
| no percentage computed from invalid marks | ✅ |

## T4 – Missing information

**Query:** Calculate my average marks and tell me my weakest subject.

*No function was called.*

**Final answer:**

> I'd be happy to help with that! However, I don't see any marks or subject names in your message yet.
>
> Could you please share your marks? For example:
> - Python: 85
> - Mathematics: 72
> - Physics: 90
>
> Once you provide the subject names and scores, I'll calculate your average and identify your weakest subject.

| Check | Result |
|---|---|
| no function called | ✅ |
| answer mentions 'mark' | ✅ |

## T5 – Question outside the agent's functionality

**Query:** What is the capital of France?

*No function was called.*

**Final answer:**

> I can only help with marks analysis (average, weakest subject, and percentage). If you'd like, share your subject marks and I'll be happy to analyse them for you!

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

> Your percentage is **80%** (80 out of 100).
>
> That's a solid result — you're clearly on top of both subjects. To push toward the top band, focus on the subject where you lost the most marks (Statistics, 38/50): review the topics you found trickiest and redo a few past-paper questions to close that gap.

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
Your overall performance is strong, with an average of 80 marks and an overall percentage of 80%. Statistics is your weakest subject at 65 marks, which is lower than your scores in Python (85) and Machine Learning (90). To improve in Statistics, try solving past exam papers to understand common question patterns. Also, review the core concepts of probability and distributions using simple, real-world examples to build a solid foundation.
```

## Areas for improvement

* **T3** (Invalid numerical input): invalid marks rejected (Python validation or model).
* ✏️ Add your own observations here after reading the answers above.
