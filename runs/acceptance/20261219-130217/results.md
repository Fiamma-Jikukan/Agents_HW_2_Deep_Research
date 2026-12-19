# Acceptance scenarios: real Claude Haiku, mock (labelled) search

Run at 2026-12-19 13:05. Estimated cost $0.0365 (budget $0.06), 180 s. Every source in these runs is mock (`https://mock.example/...`, marked [MOCK]).

| # | Scenario | Input | Action | Result | Checks | Research ids |
|---|---|---|---|---|---|---|
| 3 | שינוי במהלך המחקר | חקור שימוש בסוכני AI בבתי חולים | mock findings that split into clinical vs administrative fields; at the mid-research question, answering: להתמקד רק בסוכנים אדמיניסטרטיביים: זימון תורים, חיוב ותיעוד | R-2d014480: completed, asked ['pre_plan', 'plan_approval'], 9 searches | 3/5 | R-2d014480 |
| 6 | כשל או גבול ריצה, וביטול | 6a, 6b: השווה עלויות וסיכונים של סוכני AI לשירות סטודנטים באוניברסיטאות בישראל ובאירופה, 2024-2026, עבור הנהלה ששוקלת פיילוט / 6c: חקור סוכני AI בחינוך | 6a: injected mock faults (first query fails, second is empty) with a 7-search limit; 6b: cancel while searching (the mock searches hang); 6c: cancel while waiting, then a late answer | R-57a64e3c: completed, asked ['plan_approval'], 7 searches; R-d9c5efe7: cancelled, asked ['plan_approval'], 1 searches; R-f6102b4a: cancelled, asked ['pre_plan'], 0 searches | 9/9 | R-57a64e3c, R-d9c5efe7, R-f6102b4a |

## Scenario 3: שינוי במהלך המחקר

- FAIL: the manager asked a mid-research question after findings
- FAIL: it waited for the answer (status waiting, no search in between)
- PASS: the answer changed the plan, the search or the report
- PASS: the report follows the narrowing
- PASS: the research completed with a report
- how_the_answer_was_used: `{"plan_changed": false, "new_searches_narrowed": false, "later_calls_mention_the_narrowing": true, "queries_after_the_answer": []}`

### R-2d014480 (completed)

Request: חקור שימוש בסוכני AI בבתי חולים

- **Q1 pre_plan**: מה מטרת המחקר ולמי הדוח מיועד (למשל הנהלת בית חולים, קובעי מדיניות, צוות רפואי, משקיעים, או סקירה אקדמית)? / על איזו גיאוגרافיה להתמקד: ישראל, ארה"ב, אירופה, או סקירה גלובלית? / באיזה טווח זמן להתמקד (למשל 2023-2025), ואילו סוגי סוכני AI מעניינים אותך: סוכנים לתיעוד רפואי, תזמון ותפעול, תמיכה בהחלטות קליניות, שירות לפציינטים, או הכול?
  - user: answer: המחקר נועד להנהלת בית חולים בישראל שתבחר תחום אחד לפיילוט. עוד לא החלטנו באיזה תחום, ולכן כדאי לבדוק קודם את כל סוגי הסוכנים. 2023 ואילך.
- **Q2 plan_approval** (plan v1): האם לאשר את התוכנית, לשנות או לצמצם אותה? (למשל: באילו תחומים להתמקד, או לאשר את כולם?)
  - user: approve_plan
- plan v1 (approved): AI agents in hospitals deployment review 2023-2025; agentic AI clinical documentation ambient scribe hospital outcomes 2023-2025; AI agents hospital scheduling operations management case studies 2024-2025; AI agent clinical decision support hospital safety regulation 2024-2025; AI patient engagement agents hospital Israel and international comparison 2023-2025
- tool calls: ask_user[waiting_for_user] → plan_research[ok] → ask_user[waiting_for_user] → search_web[ok] → search_web[ok] → write_report[ok]
- ending: the report is ready

## Scenario 6: כשל או גבול ריצה, וביטול

- PASS: 6a: the failed search was retried and stayed failed
- PASS: 6a: the empty result was recorded
- PASS: 6a: the search limit was never passed
- PASS: 6a: no source from a failed or empty query
- PASS: 6a: ended with an explanation (gaps stated, or what is missing)
- PASS: 6a: bounded manager turns
- PASS: 6b: cancelled while searching, no report
- PASS: 6b: no search after the cancel
- PASS: 6c: cancelled while waiting and the late answer was refused
- late_answer_result: `"DuplicateAnswerError"`

### R-57a64e3c (completed)

Request: השווה עלויות וסיכונים של סוכני AI לשירות סטודנטים באוניברסיטאות בישראל ובאירופה, 2024-2026, עבור הנהלה ששוקלת פיילוט

- **Q1 plan_approval** (plan v1): האם לאשר את תוכנית המחקר (גרסה 1), לשנות אותה או לצמצם אותה?
  - user: approve_plan
- plan v1 (approved): university student services AI chatbot implementation cost licensing development maintenance 2024 2025; higher education AI virtual assistant student inquiries resolved automatically response time satisfaction 2024 2025 2026; Israeli universities AI chatbot student services deployment results 2024 2025; GDPR EU AI Act student data chatbot universities compliance guidance 2024 2025 2026; LLM chatbot risks hallucination bias security vendor lock-in impact on support staff higher education 2024 2025 2026
- tool calls: plan_research[ok] → ask_user[waiting_for_user] → search_web[partial] → write_report[ok]
- ending: the report is ready

### R-d9c5efe7 (cancelled)

Request: השווה עלויות וסיכונים של סוכני AI לשירות סטודנטים באוניברסיטאות בישראל ובאירופה, 2024-2026, עבור הנהלה ששוקלת פיילוט

- plan v1 (approved): AI agent student services university cost model licensing development maintenance 2024-2026; Israeli universities AI chatbot student services pilot SIS LMS integration 2024-2026; European universities AI agent student support pilot evaluation GDPR 2024-2026; EU AI Act education high-risk systems obligations students automated decisions 2026; LLM agent risks hallucination accuracy security bias higher education student services
- tool calls: plan_research[ok] → ask_user[waiting_for_user]
- ending: Cancelled by the user. Done: plan v1 (approved), 1 searches, 0 findings, 0 sources. Missing: findings, the final report.

### R-f6102b4a (cancelled)

Request: חקור סוכני AI בחינוך

- tool calls: ask_user[waiting_for_user]
- ending: Cancelled by the user. Done: no plan, 0 searches, 0 findings, 0 sources. Missing: a research plan, findings, the final report.
