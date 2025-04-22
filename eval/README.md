# Answers on a small set

Six short documents (25 pages) with 55 questions, all written for this test. 43 have an answer in the
document and 12 do not. The answers and pages in `questions.json` were written before the first run.

    python -m eval.answers

It needs a running Ollama. An answer is right when the expected words are in it and one of the pages is
right. For a question without an answer only "not in this document" is right.

| day | model | answer in it | no answer in it |
| --- | --- | --- | --- |
| 2025-04-22, old rules | qwen2.5:7b | 28 of 43 | 11 of 12 |
| 2025-04-22 | qwen2.5:7b | 40 of 43 | 11 of 12 |

With the old rules the model said "not in this document" 14 times when the answer was there. The
new rules were tried on other documents, not on these. Still it is a small set with easy
documents, so your files can be worse.

What went wrong at the last run:

- It copied the two calls to Portugal and did not add the minutes.
- It wrote "25 euro for every missing hour" and did not count for two hours.
- It did not find what to do when water comes out of the coffee machine.
- Asked for the price of a boat that is not bought yet, it gave the most it can cost.
- An English question about the German letter got a German answer. The date is right, so it counts.
