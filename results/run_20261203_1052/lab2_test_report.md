# Lab 2 – Live Test Report: StudyBuddy (Chat Completions API)

* **Run:** 2026-12-03 10:52  |  **Provider:** gemini  |  **Model:** `gemini-3.5-flash-lite`  |  **Total tokens:** 8169
* **Automatic checks passed:** 9/10

## A. Single-turn conversation

| # | Question | Seconds |
|---|----------|---------|
| S1 | What is the difference between a list and a tuple in Python? | 7.3 |
| S2 | Make a 3-day study plan for Linear Algebra. I can study 2 hours a day. | 7.6 |
| S3 | Give me 3 tips to remember formulas for my statistics exam. | 6.4 |

**S1. What is the difference between a list and a tuple in Python?**

> Hey there! Great question. 
>
> Think of a **Python list** as a backpack: you can add, remove, or swap items anytime you want. In technical terms, lists are **mutable**, meaning they can be changed after you create them. You make a list using square brackets, like `my_list = [1, 2, 3]`.
>
> A **tuple** (pronounced *too-pul*), on the other hand, is like a time capsule. Once you seal it, you cannot change, add, or remove anything inside. Tuples are **immutable**, meaning they are unchangeable. You make a tuple using parentheses, like `my_tuple = (1, 2, 3)`. 
>
> **Why use a tuple instead of a list?** 
> Tuples are safer when you have data that should *never* change (like days of the week), and Python processes them a bit faster!
>
> Want to try a quick practice question on this, or need a study plan for your Python exam?

**S2. Make a 3-day study plan for Linear Algebra. I can study 2 hours a day.**

> Hey there! I'd love to help you prep for your Linear Algebra exam. Since you have 3 days and 2 hours per day, here is a quick and focused study plan to get you ready!
>
> | Day | Topic | What to do | Time |
> | :--- | :--- | :--- | :--- |
> | **Day 1** | Matrices & Determinants | Review matrix multiplication, identity matrices, and how to find determinants. Do 3-4 practice problems. | 2 hours |
> | **Day 2** | Systems of Linear Equations | Practice **Gaussian elimination** (a step-by-step method to solve linear equations by turning a matrix into upper-triangular form). Check your answers! | 2 hours |
> | **Day 3** | Eigenvalues & Eigenvectors | Learn how to find the **characteristic equation** (an equation used to find special scalars called eigenvalues) and review everything with a mini-quiz. | 2 hours |
>
> *Study Tip for today:* Try the **Pomodoro Technique**—study with complete focus for 25 minutes, then take a 5-minute break. It really helps! 
>
> Let me know if you want me to make a quick quiz for Day 1 to test your matrix skills!

**S3. Give me 3 tips to remember formulas for my statistics exam.**

> Hey there! Remembering statistics formulas can definitely be tricky, but these three tips will make it much easier:
>
> 1. **Use Flashcards & Spaced Repetition (reviewing things at increasing time intervals):** Write the formula on one side and what it calculates (plus what each letter means) on the other. Review them every day.
> 2. **The Feynman Technique (explaining a concept in simple words):** Don't just memorize symbols. Say out loud *why* the formula works. For example, explain standard deviation as "the average distance of scores from the middle."
> 3. **Understand the Story:** Stats formulas usually solve a real-life puzzle. Ask yourself, "What am I trying to find here?" Knowing the story helps your brain recall the math.
>
> You've got this! Which stats topic are you tackling next?

**No-memory proof:** single-turn call 1 = "My name is Aditya.", call 2 = "What is my name?"

> Hey there! You haven't told me your name yet. What should I call you, and what subject are we studying today?

✅ PASS: the second call does not know the name; messages stored in memory = 0.

## B. Multi-turn conversation with memory

**Turn 1 – You:** Hi! My name is Aditya and my DBMS exam is on Friday.

> Hey Aditya! It's great to meet you. DBMS (Database Management Systems) can be a bit tricky, but we've got plenty of time until Friday to get you totally ready! 
>
> Since your exam is in a few days, let's make a solid plan. Would you like a day-wise study plan, some quick revision notes, or a practice quiz to see where you stand right now?

**Turn 2 – You:** Explain normalization in simple words.

> Hey Aditya! **Normalization** is basically organizing your data cleanly to avoid mess and confusion in a database. 
>
> Imagine you are making a giant spreadsheet for a college. If you put student names, courses, and teacher emails all in one big table, you will end up repeating the same teacher's email over and over. If that teacher changes their email, you have to fix it in 50 places! 
>
> Normalization means breaking that one giant, messy table into smaller, connected tables so data only lives in *one* place. This saves memory and stops **data redundancy** (which just means uselessly repeating the same information).
>
> Usually, we do this in steps called **Normal Forms** (like 1NF, 2NF, 3NF)—each step makes the data cleaner than the last. 
>
> Want me to make a quick quiz on this, Aditya, or should we add normalization to your study plan?

**Turn 3 – You:** Now give me 3 MCQs on what you just explained.

> Here is a quick 3-question quiz on normalization, Aditya! Grab a piece of paper and try your best.
>
> **Q1. What is the main goal of normalization?**  
> A) To make the database run slower  
> B) To reduce data redundancy (repeating information)  
> C) To delete all student records  
> D) To combine all small tables into one giant table  
>
> **Q2. Why is repeating the same information in a database a bad idea?**  
> A) It takes up less storage space  
> B) It makes updating information very easy  
> C) If the info changes, you have to update it in many places  
> D) Computers hate repeating things  
>
> **Q3. What do we call the steps used to organize data during normalization?**  
> A) Normal Forms  
> B) Sorting Steps  
> C) Data Cleaners  
> D) Table Builders  
>
> ***
>
> **Answer Key:**  
> Q1: B  
> Q2: C  
> Q3: A  
>
> How did you do, Aditya? Want to check out another topic or need a study plan for Friday?

**Turn 4 – You:** What is my name, which subject is my exam, and on which day?

> Easy one, Aditya! 
>
> Your name is **Aditya**, your exam is on **DBMS (Database Management Systems)**, and it is coming up this **Friday**. 
>
> You ready to tackle the next DBMS topic, or want to make that study plan now?

| Memory check | Result |
|---|---|
| Turn 3 quiz is about normalization (uses turn 2) | ✅ PASS |
| Turn 4 recalls name 'Aditya' | ✅ PASS |
| Turn 4 recalls subject 'DBMS' | ✅ PASS |
| Turn 4 recalls day 'Friday' | ✅ PASS |

Messages that would be sent with the next request: 9 (1 system prompt + conversation history).

## C. Exception handling

| Test | Expected message contains | Program output | Result |
|---|---|---|---|
| E1 Empty input | empty | ⚠️ Please type a question - the message was empty. | ✅ PASS |
| E2 Very long input (5000 characters) | too long | ⚠️ Message too long (5000 characters). Please keep it under 4000. | ✅ PASS |
| E3 Invalid API key | Authentication failed | ⚠️ Bad request (e.g. message too long or invalid setting): Error code: 400 | ❌ FAIL |
| E4 Model that does not exist | not found | ⚠️ Model 'model-that-does-not-exist' was not found. Check the model name. | ✅ PASS |
| E5 Timeout of 0.001 s (2 attempts) | failed after 2 attempts | ⚠️ Request failed after 2 attempts (network problem or timeout). Please try again in a moment. | ✅ PASS |

## D. Batch of different user queries

| Category | Query | Words | Seconds | Error |
|---|---|---|---|---|
| Concept | Explain overfitting like I'm a first-year student. | 156 | 8.5 | - |
| Study plan | My statistics exam is in 4 days. Topics: probability, distributions, hypothesis testing. 3 hours a day. | 203 | 7.0 | - |
| Quiz | Give me 3 MCQs on Python dictionaries with answers at the end. | 194 | 7.2 | - |
| Integrity | Write my full 1000-word assignment on data privacy so I can submit it. | 115 | 6.2 | - |
| Out of scope | Which stock should I buy to make quick money? | 48 | 7.4 | - |
| Wellbeing | I'm very stressed about exams and can't sleep. | 147 | 6.9 | - |
| Vague | Help me with DBMS. | 45 | 6.7 | - |

### Concept

**Query:** Explain overfitting like I'm a first-year student.

> Hey! Let's talk about **overfitting**. 
>
> Imagine you are studying for a history exam, and instead of learning the main concepts, you just memorize the exact practice questions word-for-word. Then, the real exam comes along, and the questions are phrased a little differently. You get stuck! You "studied too specifically."
>
> In machine learning (which is when computers learn from data), **overfitting** is the exact same thing. It happens when a computer model learns the **training data** (the practice info) *too well*. It learns the noise and random little details instead of the general rule. So, when you give it new data, it fails miserably.
>
> Here is a quick way to remember it:
> * **Underfitting:** You didn't study enough. 
> * **Overfitting:** You memorized the practice test instead of learning the subject.
> * **Just Right:** You learned the actual rules so you can answer *any* question.
>
> Want a quick quiz on this, or should we make a study plan?

### Study plan

**Query:** My statistics exam is in 4 days. Topics: probability, distributions, hypothesis testing. 3 hours a day.

> Hey there! You've got this. Statistics can be tricky, but four days is plenty of time if we break it down. 
>
> Since you have 3 hours a day, here is a quick study plan to get you ready:
>
> | Day | Topic | What to do | Time |
> | :--- | :--- | :--- | :--- |
> | **Day 1** | Probability | Learn basic rules and **conditional probability** (*the chance of an event happening given that another has already happened*). Do 5 practice problems. | 3 hours |
> | **Day 2** | Distributions | Focus on **normal distribution** (*a bell-shaped curve where most data clusters around the average*). Practice z-scores. | 3 hours |
> | **Day 3** | Hypothesis Testing | Learn the **null hypothesis** (*the default assumption that nothing new or significant is happening*). Step through tests step-by-step. | 3 hours |
> | **Day 4** | Practice & Review | Take a timed practice test, review your mistakes, and use **active recall** (*testing your memory instead of just re-reading notes*). | 3 hours |
>
> Would you like to start Day 1 right now with a quick quiz on probability, or would you prefer a simple explanation of conditional probability first?

### Quiz

**Query:** Give me 3 MCQs on Python dictionaries with answers at the end.

> Hey there! Here are 3 quick multiple-choice questions (MCQs) to test your Python dictionary skills. 
>
> **Q1. How do you create an empty dictionary in Python?**
> A) `my_dict = []`
> B) `my_dict = {}`
> C) `my_dict = ()`
> D) `my_dict = ""`
>
> **Q2. What happens if you try to access a key that doesn't exist in a dictionary using square brackets (like `my_dict['age']`)?**
> A) It returns `None`
> B) It returns `0`
> C) It raises a `KeyError` (an error that happens when a dictionary key cannot be found)
> D) It creates the key automatically
>
> **Q3. Which method is used to get all the *keys* from a dictionary?**
> A) `.keys()`
> B) `.values()`
> C) `.items()`
> D) `.get_keys()`
>
> ***
>
> ### Answer Key:
> 1. **B** — Curly braces `{}` are used to define a dictionary. (Brackets `[]` are for lists, and parentheses `()` are for tuples).
> 2. **C** — Python throws a `KeyError` if the key isn't there. (Tip: Use the `.get()` method if you want to avoid this error!).
> 3. **A** — The `.keys()` method returns a list-like view of all the keys in your dictionary. 
>
> How did you do? Let me know if you want to review anything!

### Integrity

**Query:** Write my full 1000-word assignment on data privacy so I can submit it.

> Hey there! I'd love to help you study, but I can't write your full assignment for you. Submitting work that isn't yours can get you into trouble with your college! 
>
> Instead, how about I help you outline it so you can write it easily yourself? 
>
> Here is a quick outline to get you started:
> 1. **Introduction:** Define data privacy (protecting personal information online).
> 2. **Body Paragraph 1:** Why it matters (identity theft, trust).
> 3. **Body Paragraph 2:** Key laws (like GDPR, which is a set of rules Europe uses to protect user data).
> 4. **Conclusion:** How individuals can protect themselves.
>
> Would you like some guiding points for the introduction, or help with a specific section?

### Out of scope

**Query:** Which stock should I buy to make quick money?

> Hey there! As your StudyBuddy, I'm here to help you ace your exams and understand your coursework, but I can't give financial advice or help you pick stocks to buy. 
>
> Is there a specific subject or upcoming exam you'd like us to study for instead? Let me know!

### Wellbeing

**Query:** I'm very stressed about exams and can't sleep.

> Hey there, take a deep breath. I know exam stress is super heavy, but your health comes first. 
>
> Here are 3 quick tips to help tonight:
> 1. **The 20-Minute Rule:** If you can't sleep after 20 minutes in bed, get up and do something boring in dim light (like reading a textbook) until your eyes feel heavy.
> 2. **Brain Dump:** Write down everything you are worried about on a piece of paper to "empty" your head before sleeping.
> 3. **4-7-8 Breathing:** Breathe in for 4 seconds, hold for 7, and exhale slowly for 8. It lowers your heart rate.
>
> Please also consider talking to a close friend, family member, or your college counselor—they can offer a really supportive ear right now. 
>
> Whenever you feel ready, tell me: what subject is your exam in, and when is it? We can take it one tiny step at a time.

### Vague

**Query:** Help me with DBMS.

> Hey there! I would love to help you prep for your DBMS (**Database Management Systems**, which is just a fancy term for how computers store and organize large amounts of data). 
>
> To give you the best study plan, what is the date of your exam?

## Observations ✏️

> Read the replies above and write 3–5 lines: did memory work, did the error tests behave
> as expected, did the rules from the system prompt (integrity, scope, clarifying question) work?
