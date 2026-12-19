# Licensing code assistant: first version

**What works.** Staff can ask a question in plain English and get a short answer based only on the
Northfield licensing code (Title 12, Chapter 1, Food Vendors). Each answer lists the sections it relies
on, with the exact wording. Before showing an answer, the tool checks that every cited section exists,
that every quote really appears in it, and that every dollar amount comes from the code. If a check
fails, it shows no answer rather than a doubtful one. When the code does not cover a question, such as
operating hours, it says so instead of guessing. It treats the repealed temporary-permit section as
repealed and does not quote its old $25 fee as current.

**What does not work yet.** It only knows the six sections we received, so most questions outside food
vendor licensing will get "not covered". Some answers turn on words the code does not define, such as
"special event", so the tool flags these instead of deciding them. It is a research aid. Staff should
still confirm against the official code.

**What we need from you.**
1. Section 12-1-106 sends appeals to §12-1-109, but that section, and 107–108, are missing. Can you send the full chapter?
2. §12-1-105 (temporary permits) is marked repealed. When was it repealed, and did anything replace it?
3. Are all sections not marked "repealed" currently in force, and as of what date?
4. Is "special event" defined anywhere else, and when does a license renewal count as late?
5. Where are vendor operating hours regulated? Staff are likely to ask.
