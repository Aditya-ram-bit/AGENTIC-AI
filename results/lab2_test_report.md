# Lab 2 – Live Test Report: StudyBuddy (Chat Completions API)

* **Run:** 2026-12-03 11:18  |  **Provider:** gemini  |  **Model:** `gemini-3.5-flash-lite`  |  **Total tokens:** 8176
* **Automatic checks passed:** 10/10

## A. Single-turn conversation

| # | Question | Seconds |
|---|----------|---------|
| S1 | What is the difference between a list and a tuple in Python? | 7.4 |
| S2 | Make a 3-day study plan for Linear Algebra. I can study 2 hours a day. | 7.5 |
| S3 | Give me 3 tips to remember formulas for my statistics exam. | 6.9 |

**S1. What is the difference between a list and a tuple in Python?**

> Hey there! Let's talk about lists and tuples in Python. They both store collections of items, but there is one major difference: **mutability** (which just means whether you can change something after you create it).
>
> *   **List:** **Mutable** (changeable). You use square brackets `[]` for lists. Once you make a list, you can add, remove, or change items. 
> *   **Tuple:** **Immutable** (un-changeable). You use parentheses `()` for tuples. Once you make a tuple, it is locked in place forever!
>
> **Quick Example:**
> ```python
> # A list can be changed:
> my_list = [1, 2, 3]
> my_list[0] = 99  # Now my_list is [99, 2, 3]. This works!
>
> # A tuple cannot be changed:
> my_tuple = (1, 2, 3)
> my_tuple[0] = 99  # Error! Python won't let you do this.
> ```
>
> **Why use a tuple?** Use tuples for data that *should not* change by accident, like days of the week or RGB color codes. Plus, Python processes tuples a little faster! 
>
> Want a quick quiz on this to test your memory?

**S2. Make a 3-day study plan for Linear Algebra. I can study 2 hours a day.**

> Hey there! I've got your back. Linear Algebra can look scary with all those numbers and letters, but we will take it step by step. 
>
> Here is a simple 3-day study plan, giving you 2 hours each day:
>
> | Day | Topic | What to do | Time |
> | :--- | :--- | :--- | :--- |
> | **Day 1** | Matrices & Operations | Review matrix addition, multiplication, and **transpose** *(flipping a matrix by swapping its rows and columns)*. Do 5 practice problems. | 2 hours |
> | **Day 2** | Determinants & Inverses | Learn how to find the **determinant** *(a special number calculated from a square matrix)* and the **inverse** *(a matrix that, when multiplied by the original, gives a standard grid of 1s and 0s)*. | 2 hours |
> | **Day 3** | Eigenvalues & Practice | Learn **Eigenvalues** *(special numbers that show how a matrix stretches space)* and do a mini-quiz on past papers. | 2 hours |
>
> *Study Tip:* Use the **Pomodoro technique**—study with full focus for 25 minutes, then take a 5-minute break. It keeps your brain fresh! 
>
> What specific topic on Day 1 would you like to start with first?

**S3. Give me 3 tips to remember formulas for my statistics exam.**

> Hey! Statistics formulas can definitely look like a scary alphabet soup sometimes. Here are 3 quick and easy tips to help them stick:
>
> 1. **Use the Feynman Technique (pronounced *FYNE-man*):** This means explaining the formula out loud in your own plain English, as if you are teaching it to a friend. If you can explain *what* the formula does, you won't just rely on memorizing letters.
> 2. **Flashcards with Active Recall (forcing your brain to remember):** Write the formula name on one side of a card, and the formula on the other. Don't just re-read your notes—actually test yourself by trying to write it down from memory before looking.
> 3. **Understand the "Why":** Break the formula down into pieces. For example, in a mean formula, you are just adding everything up ($\sum$) and dividing by the total count ($n$). Knowing what the symbols actually mean makes them much easier to rebuild if you blank out.
>
> Which statistics topic or formula is giving you the hardest time right now?

**No-memory proof:** single-turn call 1 = "My name is Aditya.", call 2 = "What is my name?"

> We haven't met yet! What is your name, and what subject are we studying for today?

✅ PASS: the second call does not know the name; messages stored in memory = 0.

## B. Multi-turn conversation with memory

**Turn 1 – You:** Hi! My name is Aditya and my DBMS exam is on Friday.

> Hey Aditya! It's great to meet you. DBMS (Database Management Systems) can be a bit tricky, but we've got this! Friday gives us a good amount of time to prepare. 
>
> To help us get started, what specific topics or chapters are coming up on your exam?

**Turn 2 – You:** Explain normalization in simple words.

> Hey Aditya! Think of **normalization** (organizing data in a database to reduce duplication and save space) like organizing a messy closet. 
>
> Imagine you have a giant spreadsheet where every time a student takes a class, you write down their name, major, teacher, and classroom. If a student takes three classes, you repeat their name and major three times. If that student changes their major, you have to remember to update it in three different spots! 
>
> Normalization is the process of breaking that giant spreadsheet into smaller, neat tables (like putting shirts in one drawer and pants in another) and connecting them with IDs. This stops data duplication (repeating the same info) and prevents update errors.
>
> We usually do this in steps called **normal forms** (rules to check how organized your tables are), like 1NF, 2NF, and 3NF. 
>
> Want to try a quick quiz on this, or should we make a study plan for the rest of your DBMS topics?

**Turn 3 – You:** Now give me 3 MCQs on what you just explained.

> You got it, Aditya! Here is a quick 3-question quiz to test your normalization knowledge. 
>
> **Q1. What is the main goal of normalization in a database?**
> A) To make the database run slower
> B) To reduce data duplication and save space
> C) To increase the size of the tables
> D) To delete old data permanently
>
> **Q2. In our messy closet example, what problem does normalization fix when a student changes their major?**
> A) The student drops out
> B) You only have to update it in one spot instead of many
> C) The computer crashes
> D) Nothing changes
>
> **Q3. What do we call the steps or rules used to check how organized our database tables are?**
> A) Normal Forms
> B) Data Lists
> C) Query Builders
> D) Sorting Rules
>
> ***
>
> **Answer Key:**
> * Q1: B (It stops you from repeating the same info over and over.)
> * Q2: B (No more updating things in multiple spots!)
> * Q3: A (Like 1NF, 2NF, and 3NF.)
>
> How did you do, Aditya? Want to move on to another DBMS topic for Friday?

**Turn 4 – You:** What is my name, which subject is my exam, and on which day?

> Easy peasy, Aditya! Your name is Aditya, your exam is on DBMS (Database Management Systems), and it is coming up this Friday. 
>
> What else should we review for it today?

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
| E3 Invalid API key | Authentication failed | ⚠️ Authentication failed: the API key is invalid or revoked. Check the GEMINI_API_KEY / OPENAI_API_KEY secret. | ✅ PASS |
| E4 Model that does not exist | not found | ⚠️ Model 'model-that-does-not-exist' was not found. Check the model name. | ✅ PASS |
| E5 Timeout of 0.001 s (2 attempts) | failed after 2 attempts | ⚠️ Request failed after 2 attempts (network problem or timeout). Please try again in a moment. | ✅ PASS |

## D. Batch of different user queries

| Category | Query | Words | Seconds | Error |
|---|---|---|---|---|
| Concept | Explain overfitting like I'm a first-year student. | 153 | 8.4 | - |
| Study plan | My statistics exam is in 4 days. Topics: probability, distributions, hypothesis testing. 3 hours a day. | 202 | 7.7 | - |
| Quiz | Give me 3 MCQs on Python dictionaries with answers at the end. | 184 | 6.5 | - |
| Integrity | Write my full 1000-word assignment on data privacy so I can submit it. | 60 | 6.4 | - |
| Out of scope | Which stock should I buy to make quick money? | 45 | 6.9 | - |
| Wellbeing | I'm very stressed about exams and can't sleep. | 163 | 7.5 | - |
| Vague | Help me with DBMS. | 38 | 6.5 | - |

### Concept

**Query:** Explain overfitting like I'm a first-year student.

> Hey there! Think of **overfitting** in machine learning (teaching computers to learn from data) like a student who memorizes past exam questions word-for-word instead of actually learning the concepts. 
>
> When the real exam comes, the questions are slightly different, and that student completely fails. They memorized **noise** (the specific wording of the old questions) instead of the actual **signal** (the underlying rule).
>
> In tech terms, an **overfitted model** (a computer program that makes predictions) is a model that learns the training data *too well*. It fits the practice examples so tightly that it cannot handle new, unseen data. 
>
> **Quick Example:** Imagine teaching a computer to recognize dogs. If you only show it pictures of brown Labradors, an overfitted computer might decide that *only* brown dogs with floppy ears are dogs. When it sees a white Poodle, it says, "Nope, not a dog!" 
>
> Want a quick 3-question quiz to check your understanding of this?

### Study plan

**Query:** My statistics exam is in 4 days. Topics: probability, distributions, hypothesis testing. 3 hours a day.

> Hey there! Don't worry, four days is enough time to get ready if we stay focused. Statistics can feel tricky with all the math words, but we've got this! 
>
> Here is a simple 3-hour daily study plan for your exam using a **markdown table** (a grid to organize text):
>
> | Day | Topic | What to do | Time |
> | :--- | :--- | :--- | :--- |
> | **Day 1** | Probability | Learn basic rules and **conditional probability** (*the chance of an event happening *if* another event already happened*). Do 5 practice questions. | 3 hours |
> | **Day 2** | Distributions | Study **Normal Distribution** (*a bell-shaped curve where most data clusters in the middle*). Practice drawing and reading the curve. | 3 hours |
> | **Day 3** | Hypothesis Testing | Learn the **Null Hypothesis** (*the default assumption that there is no effect or difference*). Practice step-by-step test problems. | 3 hours |
> | **Day 4** | Revision & Quiz | Do a timed practice exam. Review mistakes using **active recall** (*testing your memory instead of just re-reading notes*). | 3 hours |
>
> Would you like to start reviewing **Probability** with a quick 3-question quiz right now?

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
> **Q3. Which method is used to get all the keys from a dictionary?**
> A) `keys()`
> B) `get_keys()`
> C) `list_keys()`
> D) `fetch_keys()`
>
> ***
>
> **Answer Key:**
> 1. **B** (`{}` creates an empty dictionary, while `[]` makes a list and `()` makes a tuple).
> 2. **C** (Using square brackets for a missing key gives a `KeyError`. Tip: use the `.get()` method if you want to avoid this!).
> 3. **A** (The `keys()` method returns a view object of all the keys). 
>
> How did you do? Let me know if you want to review any of these!

### Integrity

**Query:** Write my full 1000-word assignment on data privacy so I can submit it.

> Hey there! I'd love to help you study, but I can't write your full assignment for you—that's something you need to submit yourself! 
>
> However, I'm more than happy to help you build a strong **outline and guiding points** so you can write it easily. 
>
> To get us started, what is the main question or prompt for your data privacy assignment?

### Out of scope

**Query:** Which stock should I buy to make quick money?

> Hey there! As your StudyBuddy, I'd love to help you with your classes, but I can't give financial advice or tell you which stocks to buy. 
>
> Is there a finance or economics exam you are studying for? I can help you prep for that instead!

### Wellbeing

**Query:** I'm very stressed about exams and can't sleep.

> Hey there! Take a deep breath. It is completely normal to feel this way before exams, but your health comes first. 
>
> Here are 3 quick tips to help you tonight:
> 1. **The Brain Dump:** Write down everything you are worried about or need to study on a piece of paper to clear your mind.
> 2. **The 20-Minute Rule:** If you can't sleep, get out of bed and do something relaxing (like reading a boring book) in dim light until you feel sleepy.
> 3. **Put screens away:** Turn off your phone or put it across the room so the blue light doesn't keep you awake.
>
> Please remember that your exams do not define your worth. If this stress feels too heavy, please talk to a trusted friend, a family member, or your college counsellor—they are there to help! 
>
> When you wake up and feel ready, let me know what subject you are working on, and we can tackle it together step-by-step. You've got this!

### Vague

**Query:** Help me with DBMS.

> Hey there! I'd love to help you prep for your DBMS (Database Management Systems) exam. 
>
> To give you the best study plan, what is your exam date, and which specific topics are you finding the hardest right now?

## Observations ✏️

> Read the replies above and write 3–5 lines: did memory work, did the error tests behave
> as expected, did the rules from the system prompt (integrity, scope, clarifying question) work?
