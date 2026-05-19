# Case Study
Build an MVP that turns any CSV into a dashboard with insights. Timebox: 1 week. We are not adjusting difficulty — we want to see how much you ship, and how you reason about what you didn’t.

## The Business Problem
A non-technical user uploads a CSV file. The system should automatically produce a dashboard and a short set of insights — without knowing the schema in advance. It must work across different domains, data types, and dataset sizes (hundreds to tens of thousands of rows). Think of it as a product feature, not a notebook.

*Input:* any CSV file. Output: a dashboard + written insights. That’s it.

## What We Want You To Do
Design and build a working MVP. You choose everything: architecture, frameworks, deterministic vs LLM-based, single-agent or multi-agent, hosting, UI. There are no required steps and no required stack. We care more about how you think than how polished the code is. Be explicit about trade-offs, what you cut, and what you’d build next with more time.

## Deliverables
* **Source code** — repository link with a clear README (how to run it).
* **Short presentation (5–10 slides)** — approach, architecture, tech choices, trade-offs, production, considerations, what’s missing.
* **Live walkthrough** — a short call where you demo the MVP and answer questions.

## Suggested Datasets
Test your solution on both. They differ in size, schema, and messiness — we’d like to see how your system adapts.
* **Small *(~891 rows, mixed types, missing values)*:** [Titanic](https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv)
* **Large *(~48,895 rows, 16 columns, dates & geo)*:** [NYC Airbnb 2019](https://raw.githubusercontent.com/erkansirin78/datasets/master/AB_NYC_2019.csv)
* You’re welcome to bring your own datasets too, as long as you test on at least one small and one large file.

## How We Evaluate
We are not scoring features. We are scoring engineering judgment. Roughly equal weight across:
1. **Problem framing** — did you understand the business problem, or just the technical one?
2. **System design** — is the architecture coherent? Does it handle unknown schemas and growing data?
3. **Tech choices** — why these tools? What did you reject, and why?
4. **Production thinking** — scalability, cost, performance, security, failure modes, observability.
5. **Trade-offs & limitations** — what you cut, what breaks, what you’d do with another month.
6. **UX** — would a non-technical user actually use this?
7. **Communication** — can you explain your choices clearly, in writing and live?

## Ground Rules
1. **Timebox:** 1 week. We will not adjust scope — partial is fine if your reasoning is strong.
2. No prescribed stack. Deterministic, LLM-based, agentic — all valid if you can defend it.
3. If you use external APIs *(e.g. LLMs)*, think about cost, latency, and what happens when they fail.
4. Document assumptions. We’d rather see a clear assumption than a clever guess.
5. Feel free to use AI coding agents — but be ready to explain every part of your solution as if you wrote it
yourself.

> Have fun with it. We’re more interested in the version of you that ships thoughtfully than the one that builds everything.