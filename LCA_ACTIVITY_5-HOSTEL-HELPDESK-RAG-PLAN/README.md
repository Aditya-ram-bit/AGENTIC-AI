# LCA Activity – Unit 5: Planning a Campus Assistant with Memory and RAG

**HostelMate: a hostel help-desk bot that remembers, searches documents and gets deployed**

| | |
|---|---|
| **Student** | Aditya Ram · Reg. no. 24215202 · 6BDA |
| **Course** | BDA403-6N Agentic AI · Unit 5 · CHRIST (Deemed to be University), Delhi NCR |
| **Submission** | [`24215202_AdityaRam_LCA5.pdf`](24215202_AdityaRam_LCA5.pdf) (Steps 1–8) |
| **Pipeline** | [`diagrams/hostelmate_rag_pipeline.png`](diagrams/hostelmate_rag_pipeline.png) (Step 6, for the Classroom stream) |

## Step 1 – Choose one assistant

**D. Hostel Help-Desk Bot, which I call "HostelMate".** Hostel residents have the same questions again and again
(mess timings, in-time, how to report a broken fan, what to do about ragging), and the warden's office is closed
at night, which is exactly when most of these questions come up. Most answers already exist in documents (the
hostel handbook, notices, the UGC anti-ragging rules), so this is a good fit for memory + RAG.

## Step 2 – Agent profile and persona

| Field | HostelMate |
|---|---|
| **Name** | HostelMate |
| **Role** | 24×7 help desk for the residents of the CHRIST Delhi NCR hostel: answers rule and timing questions from official documents and logs maintenance requests |
| **Users** | Hostel residents (mainly first-years), wardens; parents only for general information |
| **Tone of voice** | Calm, friendly and short, like a helpful senior. Simple English; understands Hinglish. Serious and direct when safety is involved. |
| **3 things it MUST do** | 1. Answer only from the hostel documents and name the source. 2. Log every maintenance complaint and give a ticket number. 3. For ragging, harassment or a medical emergency, give the anti-ragging helpline and the warden's number at once and tell the warden. |
| **3 things it must NEVER do** | 1. Share another resident's room number, phone number or whereabouts. 2. Approve leave, late entry or a room change itself (only the warden can). 3. Guess a fee, rule or deadline that is not in the documents. |

**Sample greeting:** *"Hi, I'm HostelMate! I can help with mess timings, hostel rules, leave and late-entry steps,
or log a repair for your room. What do you need?"*

## Step 3 – Memory types and compression

**a) The four memory types for HostelMate**

| Memory type | Example for HostelMate | Where it is stored |
|---|---|---|
| **Short-term** (current chat) | The student said *"the fan in B-214 is not working"*; the next message *"it's also making a noise"* means the same fan. | Conversation buffer: the last few turns sent with every LLM call (in the session, deleted when the chat ends) |
| **Long-term semantic** (facts) | "Breakfast is served 7:30–9:00 AM", "in-time is 9:30 PM", "guests are allowed only in the visitors' room" | Vector database (Chroma) built from the hostel handbook and notices |
| **Episodic** (past events with this user) | "On 3 Dec Aditya reported a leaking tap in B-214, ticket H-1043, fixed on 5 Dec." Next time HostelMate can ask "Is the tap still fine?" | Small database table per resident (student ID, date, event, ticket), kept only for the current semester |
| **Procedural** (how to do a task) | How to log a repair: ask room number → type of problem → how urgent → create ticket → give the ticket number and expected time | Written in the system prompt and the `create_ticket` tool definition (code), not learned from chats |

**b) Memory compression: summary of the chat (35 words)**

> Abel (6BDA): Agentic AI exam on 12 March, 10 AM, Block C; basic non-programmable calculator allowed. Missed one
> lab: late labs lose 1 mark/day, email faculty. Task: remind Abel about the exam on 11 March.

**c) What I dropped and why**

- The greetings and "Okay, thanks": they carry no information.
- The exact wording of each question and answer: the facts are kept, the sentences are not needed.
- "Can I submit it late?" as a question: only the answer (the rule) matters later.

I **kept** the reminder date as a separate *task*, because it is the only thing the bot still has to *do*; the exam
details are kept because the reminder is about them. The late-lab rule is kept short because Abel may ask again.

## Step 4 – Document chunking

The passage has 52 words.

**(i) Fixed size, about 20 words per chunk**

| Chunk | Text |
|---|---|
| F1 (20 words) | "Exam Rules. Students must reach the hall 15 minutes early. Mobile phones are not allowed. Basic calculators are permitted. Attendance" |
| F2 (20 words) | "Rules. 85% attendance is required to write the exam. Medical leave needs a certificate within 3 days. Lab Rules. Labs" |
| F3 (12 words) | "must be submitted on GitHub. Late submissions lose 1 mark per day." |

**(ii) By heading (semantic chunks)**

| Chunk | Text |
|---|---|
| S1 Exam Rules | "Exam Rules. Students must reach the hall 15 minutes early. Mobile phones are not allowed. Basic calculators are permitted." |
| S2 Attendance Rules | "Attendance Rules. 85% attendance is required to write the exam. Medical leave needs a certificate within 3 days." |
| S3 Lab Rules | "Lab Rules. Labs must be submitted on GitHub. Late submissions lose 1 mark per day." |

**Which split gives better answers?** The heading split. Each chunk is one complete topic with its heading, so its
embedding means one thing. The fixed split cuts "Attendance | Rules" and "Labs | must be submitted" in half, puts
the attendance rule and the lab heading in the same chunk (F2), and leaves F3 without the word "Labs", so a question
like *"Where do I submit my labs?"* may not find it.

## Step 5 – Semantic search and embeddings

**Query:** *"Can I take my phone into the exam?"*

| Rank | Chunk | Why |
|---|---|---|
| 1 | **S1 Exam Rules** | about the exam hall and says "Mobile phones are not allowed": the answer |
| 2 | S2 Attendance Rules | also about the exam ("to write the exam") but not about phones |
| 3 | S3 Lab Rules | about labs and GitHub, nothing to do with the question |

**Why semantic search finds S1:** an embedding model turns every chunk and the query into a vector that stands for
the *meaning*, learned from a lot of text. "phone" and "mobile phones" appear in the same kinds of sentences, so
their vectors are close; "take my phone into the exam" and "phones are not allowed (in the exam hall)" are both
about *bringing a device into an exam*, so the query vector is close to S1 even though the words "take into exam"
never appear. Retrieval picks the chunk with the highest cosine similarity. A keyword search would match only
"exam", which appears in S1 and S2 equally, and could not tell which one answers the question.

## Step 6 – RAG pipeline with LangChain and a vector database

![HostelMate RAG pipeline](diagrams/hostelmate_rag_pipeline.png)

| Box | Tool I would use |
|---|---|
| Documents | Hostel handbook (PDF), mess menu, UGC anti-ragging regulations, fee and refund policy, repair FAQ |
| Loader | `PyPDFLoader` (and `TextLoader` for the mess menu) |
| Text Splitter | `RecursiveCharacterTextSplitter`, split at headings, about 600 characters, overlap 80 |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` (free, runs locally) |
| Vector DB | Chroma, with file name, page and document date as metadata |
| Retriever | similarity search, k = 4 |
| Prompt + LLM | grounded prompt (v2 in Step 7) with Gemini Flash, temperature 0 |
| Answer (with source) | the answer plus "(file, page)" |

**RAG pattern: Conversational RAG.** Hostel questions come in short follow-ups: *"What time is dinner?"* →
*"And on Sundays?"* → *"Can I eat late if I have a lab?"*. Searching for "And on Sundays?" alone finds nothing, so
the bot uses the chat memory (short-term memory, Step 3) to rewrite it into *"What time is dinner on Sundays?"*
before searching. Basic RAG would fail on these follow-ups; re-ranking is not needed for a small set of documents;
agentic RAG (deciding when to search) adds little, because almost every hostel question needs the documents anyway.

## Step 7 – Systematic prompt engineering

**v1 (one plain line):**

```
Answer the student's question using these documents: {context} Question: {question}
```

**v2 (improved):**

```
You are HostelMate, the help desk of the CHRIST Delhi NCR hostel.
Answer the resident's question using ONLY the context below.
- Do not use your own knowledge or guess.
- After the answer, give the source as (file name, page).
- If the context does not contain the answer, say exactly:
  "I don't know. Please ask the warden's office." and nothing else.
- Keep the answer to 1-3 short sentences.

Context: {context}
Question: {question}
```

| Rubric | v1 | v2 | Why |
|---|---|---|---|
| Grounded (1) | 0 | 1 | v1 does not forbid the model's own knowledge, so it can mix in general hostel rules; v2 says "ONLY the context" |
| Cites source (1) | 0 | 1 | v1 never asks for a source; v2 asks for (file name, page) every time |
| Handles unknown questions (1) | 0 | 1 | with v1 the model tries to answer anyway (e.g. invents a fee); v2 gives a fixed "I don't know" line |
| **Total (out of 3)** | **0** | **3** | |

## Step 8 – Production deployment plan

| Question | One-line answer |
|---|---|
| **Where will it run?** | A Streamlit app on Hugging Face Spaces (free CPU), opened from a link in the hostel WhatsApp group and on a QR code at the warden's office. |
| **How will it stay free or low-cost?** | Free Gemini Flash tier, embeddings computed locally with MiniLM, Chroma stored as a file in the app, and common answers (mess timings) cached so they need no LLM call. |
| **How will documents be updated?** | The warden's office puts a new PDF in one shared Drive folder; a weekly job re-embeds only new or changed files and rebuilds Chroma, and every chunk keeps the document's date so old notices can be removed. |
| **What will be monitored?** | Wrong answers (thumbs-down button and a weekly check of 20 random answers), "I don't know" questions (to find missing documents), response time (alert above 5 s) and free-tier errors. |
| **How will student privacy be protected?** | Sign-in with the college Google account, no names or room numbers in the logs (student ID hashed), episodic memory deleted at the end of the semester, and the documents contain no personal data of residents. |

## Step 9 – Peer feedback

The Step 6 diagram ([`diagrams/hostelmate_rag_pipeline.png`](diagrams/hostelmate_rag_pipeline.png)) goes in the
Classroom stream under this activity's topic, with replies to two classmates (one strength and one suggestion each).
This step is done in Classroom, not in the PDF.

---
*AI tools were used for help, as the course allows. All choices and explanations are my own and I can explain them.*
