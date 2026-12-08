# Lab 5 – Reflective learning answers

**Student:** Aditya Ram · **Registration number:** 24215202 · **Application:** Media Forensics & Deepfake Investigation Squad

> ✏️ Rewrite these in your own words. After the live test run, add what you actually saw in the logs
> (question 7 especially).

## 1. Why did you choose this application?

Fake media is a real, growing problem: old photos re-shared as news, edited images, AI-generated pictures and
cloned voices used for fraud. Verifying one item needs several different skills, which is exactly what a
multi-agent system is for: one agent examines the file, one traces its origin, one questions the conclusion and
one writes the verdict. It is also a good test of AI honesty, because the team must say what it could NOT verify.

## 2. Why several agents instead of one big prompt?

Each agent has one clear job, a short system message and only the tools it needs, so it stays focused and its
output is easy to check. Separating the **analyst** (finds evidence) from the **reviewer** (questions it) copies
how real newsrooms work: the person who did the work does not approve it. The lead investigator only writes, using
facts the others reported. When something goes wrong, the log shows exactly which agent made the mistake.

## 3. How does the group chat work?

All five agents are `AssistantAgent`s in one AutoGen `SelectorGroupChat`. Every chat message is shared with all
agents, so each one builds on the previous ones. The next speaker is chosen by my `select_next_speaker()` function:
coordinator → forensic analyst → provenance investigator → reviewer → lead investigator, with a loop back to an
analyst when the reviewer writes `REVISE`. I used Python rules instead of letting an LLM choose the speaker because
the order is then predictable and it saves one LLM call per turn on a free tier.

## 4. How did you define termination conditions and limits, and why?

Three conditions, joined with OR: the text `CASE CLOSED` from the lead investigator (or the coordinator when
information is missing), a maximum of 16 messages, and a 300-second timeout. The review loop is also limited to two
rounds. Without them, agents can keep politely agreeing or revising forever and use up the free API quota. If a
limit stops the chat before the report, the program still creates an AUTO-SUMMARY from what the agents said plus
the evidence score (test T5 shows this).

## 5. How do the agents use tools, and why not let the LLM decide the facts?

LLMs cannot see pixels or metadata and they can invent convincing details. So the agents call Python tools that
**measure**: EXIF metadata, error level analysis, perceptual-hash search, and a rule-based evidence score. The LLM's
job is to choose the right tools, explain the results and argue about them. The reviewer compares the team's claims
with `compute_evidence_score`, which Python computes from the raw tool outputs, not from the LLM's text. I learned
this in LCA 2, where the model silently changed −5 into 5 in a function argument.

## 6. How did you handle errors?

At three levels. **Before the chat:** empty, too long or unknown-case requests are rejected without spending any
tokens. **Inside the chat:** tools never crash; they return `{"error": ...}` and the agent explains it; an incomplete
request is closed by the coordinator with "NEED MORE INFORMATION". **API level:** invalid key, rate limit,
unavailable model and connection problems become one clear sentence, the log is still saved and an AUTO-SUMMARY is
produced. Calls are spaced and retried for the free tier.

## 7. What did you observe in the communication between the agents?

✏️ *Fill in after the live run (`outputs/logs/`)*: Did each agent stay in its role? Did the reviewer catch a real
gap or only follow the strict rule? Did agents repeat each other? How many messages and tokens did a case need?

Observations from the offline runs and design: the order of speakers was always the expected one; a tool error
(wrong case id) was reported by the agent instead of stopping the team; in the REVISE test the analyst answered only
the reviewer's request; the lead investigator needs the reviewer's score in the chat to state a confidence.

## 8. What challenges did you face and how did you solve them?

| Challenge | Solution |
|-----------|----------|
| My error-catching decorator hid the tools' parameters, so AutoGen could not build their JSON schema (`KeyError: 'args'`) | `functools.wraps`, which keeps the real signature |
| ELA did not find the pasted shark at first: a JPEG re-saved at the same quality barely changes | I tested several compression histories; a heavily compressed original (quality 60) + a new patch saved at 95 gives a 14.9× hotspot exactly on the shark, like a real forwarded photo that was edited |
| The edited image matched its original only 83.6%, under my 85% threshold | Measured unrelated images (60–73%) and set the threshold to 80% |
| A test showed the ELA map path crashed when the output folder was outside the lab folder | Fall back to the full path |
| Free-tier token limits for a 5-agent chat | Compact JSON from tools, short system messages with word limits, paced calls, retries, pauses between tests |
| Some models put `<think>` reasoning in the answer | Removed in the client before other agents see it |

## 9. Limitations and ethics

The evidence is synthetic and simplified; ELA and metadata can be fooled; the audio detector values are simulated;
the local archive is a stand-in for real reverse-image search. A real deepfake investigation needs trained
detectors, content credentials (C2PA) and human experts, and AI verdicts should never be used alone to accuse
someone. All names in the cases are fictional for this reason.

## 10. How would you improve it?

Add a vision-capable model so an agent can describe the image; real reverse search (TinEye, Google Lens APIs);
C2PA content-credential checks; a video agent (frame sampling, face and lip-sync checks); a human-in-the-loop
`UserProxyAgent` that approves the report before it is published; and an evaluation set of real, labelled cases
to measure accuracy.
