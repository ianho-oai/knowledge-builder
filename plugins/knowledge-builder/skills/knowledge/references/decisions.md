# Human decisions

Ask when multiple credible interpretations change the audience, answer, authority, sources, recurring spend or release destination. Search in-scope evidence and saved decisions first. A permission failure calls for a concrete source or owner, never a guessed answer. A formatting preference can use a reversible default.

Write a direct question, why it matters, two or more meaningful choices where appropriate, what each changes, and which work can proceed. The user may correct the premise, give a free-text answer, defer, or refer the question to someone else. Keep related decisions on the same run. Use an authorized native reviewer if the decision owner is a different person. The local operator recording an answer does not establish external identity.

For bounded branches, attach `when: {"decision":"definition","answer":"Show both separately"}` to a later decision. The engine activates it only for that exact answer. Free text is preserved; interpret the text before adding a genuinely necessary follow-up. A changed upstream response clears dependent decisions. Restore relevant source and case checks after material changes. Defer keeps the branch pending. Silence never accepts a consequential choice. Continue unaffected questions and tell the user what will happen next.

Ask directly in chat. Capture the human's exact answer with `kb_respond`, stable request_id and expected_revision. Confirm readback and report what changed. The coordinator re-reads after a response; inactive conversations need a resumed turn to do new work.

Give a choice `action: "hold"` when that answer intentionally parks the work. For a choice with a known, authorized reader-facing consequence, set its `reader_instruction` and the decision's `reader_audience`. The builder includes that instruction only for the matching audience and eligible sources. Free text, qualifications and rulings without an approved instruction return the question to design. Save a reader-safe plan with `decisions: ["decision-id"]` to bind it to the exact current answers. Raw comments and private decision records stay out of the reader guide.
