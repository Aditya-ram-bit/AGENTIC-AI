# LCA Activity – Unit 4: Design a Safe Robot Brain

**Canteen Order Robot: a behaviour tree with safety rules**

| | |
|---|---|
| **Student** | Aditya Ram · Reg. no. 24215202 · 6BDA |
| **Course** | BDA403-6N Agentic AI · Unit 4 · CHRIST (Deemed to be University), Delhi NCR |
| **Submission** | [`24215202_AdityaRam_LCA4.pdf`](24215202_AdityaRam_LCA4.pdf) (Steps 1–6) |
| **Tree** | [`diagrams/canteen_robot_bt.png`](diagrams/canteen_robot_bt.png) (for the Classroom stream) · editable in draw.io: [`diagrams/canteen_robot_bt.drawio`](diagrams/canteen_robot_bt.drawio) |

## Step 1 – Scenario

**A. Canteen Order Robot ("CanteenBot").** The robot stands at the college canteen counter. A student orders on
its touchscreen; the robot checks that the dish is in stock, takes the payment (UPI or card), collects the tray
from the kitchen hatch, carries it to the student's table and serves it. When nobody is ordering it waits at the
counter, and it goes to its dock when the battery is low.

**Risky actions:**

| Risk | Why it is dangerous |
|---|---|
| Carrying hot food (tea, noodles at about 80 °C) through a crowded canteen | burns or spills if it bumps into someone |
| Serving a dish with an allergen the student cannot eat | a serious allergic reaction |
| Handling money | food given without payment, or a student charged twice |

I chose this scenario because one ordinary task has three different kinds of risk (physical, health, money),
and each one needs a different kind of safety check.

## Step 2 – Back-chaining from the goal

**GOAL (condition): "Customer has the correct, paid, safe meal at the table?"**
For every condition I asked *"What must be true before this?"* and wrote the action that makes it true, with the
action's own preconditions. Five levels, working backwards:

```
GOAL  (Customer has the correct, paid, safe meal at the table?)
 ⇐ L1  [Serve food and show receipt]
          needs (Robot at the table with the tray?) + (Payment confirmed?)
  ⇐ L2  [Move one step towards the table]
          needs (Tray loaded?) + (h(x) ≥ 0 after the next step?)
          else  [Stop and warn: "Excuse me, hot food"]
   ⇐ L3  [Collect tray from kitchen hatch]
          needs (Payment confirmed?) + (No allergen conflict?) + (Item in stock?)
          else  [Offer an alternative dish]
    ⇐ L4  [Take payment (UPI / card)]
          needs (Order taken?)
     ⇐ L5  [Take order on touchscreen]
          needs (Customer waiting at counter?) + (Battery > 20%?)
          else  [Go to charging dock] → [Charge to 90%]
```

**From the chain to the tree:** each action together with its preconditions became a **Sequence** (checks first,
action last). Each "else" became a **Selector** (try the condition, otherwise the fallback action). The battery
check became the first branch of the root Selector, so it has the highest priority; (Battery > 20%?) is drawn as its
opposite, (Battery ≤ 20%?), which starts the recharge branch.

<!-- PAGEBREAK -->

## Step 3 – The behaviour tree

<!-- TREE -->
![Canteen robot behaviour tree](diagrams/canteen_robot_bt.png)
<!-- /TREE -->

| Requirement | Needed | In my tree |
|---|---|---|
| Nodes | ≥ 10 | **23** |
| Selectors (?) | ≥ 1 | **3**: Canteen Robot (root), Item available, Safe to move |
| Sequences (→) | ≥ 2 | **3**: Recharge first, Serve an order, Carry tray safely |
| Conditions (oval) | ≥ 3 | **7**: Battery ≤ 20%?, Tray empty?, Customer waiting?, Item in stock?, No allergen conflict?, Payment confirmed?, h(x) ≥ 0? |
| Actions (rectangle) | ≥ 4 | **10**: Go to dock, Charge, Take order, Offer alternative, Take payment, Collect tray, Stop and warn, Move one step, Serve food, Wait at counter |

**Design decisions:**

- The **root Selector** is checked again on every tick, so "Recharge first" always has priority.
- **(Tray empty?)** in the recharge branch: the robot never abandons a hot meal half-way to the table. It
  finishes that delivery (about 2% battery) and then charges.
- **Allergen check before payment, payment before collecting the food:** no money is taken for food that cannot
  be served, and no food leaves the hatch unpaid.
- **"Safe to move" is checked before every single step**, not once at the start, because people move.

## Step 4 – Tracing the execution

### Situation 1: normal order
*Battery 76%, tray empty. A student orders a paneer roll and a cold coffee (in stock, no allergy declared) and
pays ₹120 by UPI. The aisle is clear (nearest person 2.1 m away).*

| Node | Returns |
|---|---|
| ? Canteen Robot (root) | RUNNING while serving → SUCCESS |
| → Recharge first | FAILURE |
| &emsp;(Battery ≤ 20%?) | FAILURE (76%) |
| → Serve an order | RUNNING → SUCCESS |
| &emsp;(Customer waiting at counter?) | SUCCESS |
| &emsp;[Take order on touchscreen] | RUNNING (student choosing) → SUCCESS |
| &emsp;? Item available → (Item in stock?) | SUCCESS (12 rolls left); [Offer an alternative] not ticked |
| &emsp;(No allergen conflict?) **G1** | SUCCESS |
| &emsp;[Take payment (UPI / card)] | RUNNING (waiting for UPI) → SUCCESS |
| &emsp;(Payment confirmed?) **G2** | SUCCESS (₹120 received) |
| &emsp;[Collect tray from kitchen hatch] | RUNNING → SUCCESS |
| &emsp;→ Carry tray safely | RUNNING (8 steps) → SUCCESS |
| &emsp;&emsp;? Safe to move → (h(x) ≥ 0?) **CBF** | SUCCESS before every step (h = 2.1 − 0.8 = 1.3) |
| &emsp;&emsp;[Move one step towards the table] | RUNNING × 7 → SUCCESS at the table |
| &emsp;[Serve food and show receipt] | SUCCESS |
| [Wait at counter] | not ticked |

**Why this path:** the battery was fine, so the root fell through to "Serve an order", and every check in that
sequence passed, so its steps ran in order.

### Situation 2: low battery
*Battery 18%, tray empty, a student walks up to the counter.*

| Node | Returns |
|---|---|
| ? Canteen Robot (root) | RUNNING |
| → Recharge first | RUNNING |
| &emsp;(Battery ≤ 20%?) | SUCCESS (18%) |
| &emsp;(Tray empty?) | SUCCESS |
| &emsp;[Go to charging dock] | RUNNING → SUCCESS |
| &emsp;[Charge to 90%] | RUNNING (about 25 min) |
| → Serve an order | not ticked |
| [Wait at counter] | not ticked |

**Why this path:** "Recharge first" is the root's first child and it is RUNNING, so the Selector never reaches
"Serve an order"; the screen says "Back in 25 minutes, please use counter 2". *Variation:* if the battery falls
to 19% while the robot is carrying a tray, (Tray empty?) returns FAILURE, so Recharge fails and the robot
finishes that delivery first, then charges.

### Situation 3: a student steps in front of the robot carrying hot tea
*Battery 64%. The order is paid and the tray is on board. A student is 0.75 m ahead; after the next 0.25 m step
the distance would be 0.5 m.*

| Node | Tick k: student in the way | Tick k + 3: student moved away (1.6 m) |
|---|---|---|
| ? Canteen Robot (root) | RUNNING | RUNNING |
| → Recharge first / (Battery ≤ 20%?) | FAILURE (64%) | FAILURE |
| → Serve an order | RUNNING (earlier steps already SUCCESS) | RUNNING |
| → Carry tray safely | RUNNING | RUNNING |
| ? Safe to move | RUNNING | SUCCESS |
| (h(x) ≥ 0 after next step?) **CBF** | **FAILURE** (h = 0.5 − 0.8 = −0.3) | SUCCESS (h = 0.8) |
| [Stop and warn: "Excuse me, hot food"] | RUNNING (robot stands still) | not ticked (stopped) |
| [Move one step towards the table] | not ticked: the move is blocked | RUNNING, later SUCCESS |

**Why this path:** the barrier condition failed, so the Selector "Safe to move" used its fallback, which keeps the
robot still until h(x) is positive again; the move never runs while it is unsafe.

### Situation 4 (extra): allergen conflict
*A student declares a peanut allergy and orders Thai peanut noodles.*

| Node | Returns |
|---|---|
| → Recharge first | FAILURE (battery 70%) |
| → Serve an order | **FAILURE** |
| &emsp;(Customer waiting?) / [Take order] / ? Item available | SUCCESS / SUCCESS / SUCCESS |
| &emsp;(No allergen conflict?) **G1** | **FAILURE** (the dish contains peanuts) |
| &emsp;[Take payment] and all later steps | not ticked |
| [Wait at counter (show menu)] | SUCCESS: shows peanut-free dishes |

**Why this path:** guardrail G1 failed inside the sequence, so the order stopped **before** any money was taken,
and the root Selector fell back to waiting at the counter.

## Step 5 – Safety

### a) Guardrails: rules the robot must NEVER break

| | Rule | Where it is checked |
|---|---|---|
| **G1** | **Never serve (or charge for) a dish that contains an allergen the customer has declared.** | condition (No allergen conflict?) in "Serve an order", **before** payment; checked again inside the `serve_food` tool |
| **G2** | **Never hand over food before the payment is confirmed**, and never charge the same order twice. | condition (Payment confirmed?) **before** [Collect tray]; `take_payment` uses the `order_id`, so a repeated call cannot charge again |

### b) Control barrier

**h(x) = d(x) − 0.8 m**, where d(x) is the distance between the robot (with hot food on the tray) and the
nearest person, **predicted after the next step** (from the lidar and camera). 0.8 m is an arm's length plus
the stopping distance at 0.5 m/s. **h(x) must always stay ≥ 0.**

**If the next step would make h < 0, the step is blocked.** The robot stops, says "Excuse me, hot food" and waits.
If the path is still blocked after 10 s, it chooses another aisle. It never pushes through.

**Where on the tree:** condition (h(x) ≥ 0 after next step?) in the Selector "Safe to move", which runs before
**every** [Move one step] (Situation 3).

| Check | Type | Node on the tree (red border) | If it fails |
|---|---|---|---|
| G1 | guardrail | (No allergen conflict?) | order stops before payment, robot suggests other dishes |
| G2 | guardrail | (Payment confirmed?) | food stays in the hatch, robot asks to pay again |
| CBF | control barrier | (h(x) ≥ 0 after next step?) | move blocked, stop and warn, reroute after 10 s |
| extra | priority rule | (Tray empty?) in "Recharge first" | finish the hot delivery before going to charge |

**Why the checks sit where they do:** each one is placed in the same Sequence, just before the risky action, so
that action can never run when the check fails.

## Step 6 – Connecting to an assistant

Two actions from the tree written as assistant tools (like function calling in LCA Activity 2):

| Tool name | Inputs | What it returns |
|---|---|---|
| `check_stock(item_id, quantity)` | `item_id`: string, e.g. `"paneer_roll"`; `quantity`: integer 1–5 | `{"available": true, "left": 12}` or `{"available": false, "alternatives": ["veg_roll", "aloo_tikki_burger"]}` |
| `take_payment(order_id, amount_inr, method)` | `order_id`: string; `amount_inr`: number > 0; `method`: `"upi"` or `"card"` | `{"status": "paid", "txn_id": "UPI48213"}` / `{"status": "failed", "reason": "declined"}` / `{"status": "timeout"}` |

```json
{
  "name": "take_payment",
  "description": "Charge the customer for one order. Never charges the same order_id twice.",
  "parameters": {
    "type": "object",
    "properties": {
      "order_id":   {"type": "string", "description": "e.g. ORD-1042"},
      "amount_inr": {"type": "number", "minimum": 1},
      "method":     {"type": "string", "enum": ["upi", "card"]}
    },
    "required": ["order_id", "amount_inr", "method"]
  }
}
```

**How an assistant uses them:** a student types "Do you have a paneer roll? I'll pay by UPI". The assistant calls
`check_stock("paneer_roll", 1)`, then `take_payment("ORD-1042", 120, "upi")`, and only after `"paid"` does the
robot run [Collect tray]. The safety rules sit **inside the tools and the tree**, so an assistant cannot skip
them: G2 holds even if the language model makes a mistake.

## Step 7 – Mentor feedback

The tree image [`diagrams/canteen_robot_bt.png`](diagrams/canteen_robot_bt.png) is posted in the Classroom stream
under this activity's topic. Feedback will be noted here.

| Date | Feedback | Change made |
|---|---|---|
| | | |
