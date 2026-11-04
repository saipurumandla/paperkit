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
| 2026-11-03 | qwen2.5:7b | 40 of 43 | 11 of 12 |
| 2026-11-03 | qwen3.8:27b-q4_K_M | 43 of 43 | 12 of 12 |
| 2026-11-03 | qwen3.8:27b-q8_0 | 43 of 43 | 12 of 12 |

With the old rules the model said "not in this document" 14 times when the answer was there. The
new rules were tried on other documents, not on these. Still it is a small set with easy
documents, so your files can be worse.

On a graphics card (RTX 3090) a question took 0.7 seconds with the small model, 2.0 with q4_K_M and 2.7
with q8_0 on two cards. Everything right does not mean that the big one is never wrong, the set is too small
for that.

What the small model got wrong, the same four every time:

- It copied the two calls to Portugal and did not add the minutes.
- It wrote "25 euro for every missing hour" and did not count for two hours.
- It did not find what to do when water comes out of the coffee machine.
- Asked for the price of a boat that is not bought yet, it gave the most it can cost.
- An English question about the German letter got a German answer in 2025. The date is right, so it counts.

# Vision model and tesseract on real scans

45 pages of old books, typed papers and handwriting. They are real scans, not made for this test. The
list with source, license and right text of every page is in `scans.json`. The pictures are public
domain and come from Wikimedia Commons and the Library of Congress. The right text was typed by
volunteers: Wikisource (CC BY-SA 4.0) and "By the People" of the Library (CC0). From every book the
pages were taken in even steps before one was read. One letter was left out, its picture was only a
blur.

    python -m eval.scans FOLDER

The pictures are downloaded into the folder once. It needs tesseract with `eng`, `fra` and `frk`, the
last one is for old German print. Wrong is how many words must be changed, added or removed. Found is
how many words are there in any order, that is what counts for a search.

2026-08-29, Ollama 0.31.1, tesseract 5.5, glm-ocr (0.9B, 2.7 GB, digest 89d735dd9c07) and
qwen3-vl:8b-instruct (6.2 GB, digest 70e58e37beb1). Wrong words:

| pages | words | tesseract | glm-ocr | qwen3-vl |
| --- | --- | --- | --- | --- |
| 13 printed, 1791 to 1915 | 3874 | 13.2% | 3.6% | 5.4% |
| 11 typed, 1859 to 1960 | 2124 | 16.8% | 4.5% | 3.4% |
| 14 handwritten | 2409 | 100.7% | 21.9% | 17.1% |
| 2 tables full of numbers | 1946 | 40.3% | 51.5% | 34.9% |
| 5 in old German letters | 6600 | 12.6% | 46.3% | 28.3% |
| all 45 | 16953 | 28.9% | 28.4% | 19.1% |

Found words, and the time on a computer with a graphics card (RTX 3090):

| pages | tesseract | glm-ocr | qwen3-vl |
| --- | --- | --- | --- |
| 13 printed | 88.2% | 96.9% | 95.3% |
| 11 typed | 86.3% | 96.6% | 97.4% |
| 14 handwritten | 4.8% | 80.7% | 84.5% |
| 2 tables | 82.9% | 87.2% | 88.5% |
| 5 in old German letters | 93.3% | 70.5% | 72.9% |
| all 45 | 77.5% | 83.2% | 84.5% |
| seconds for a page | 3.3 | 2.9 | 7.2 |

So there is no winner for everything. The model stays an option and tesseract stays the default:

- A model is much better with typed paper, handwriting and the long s of 1791. 5 of the 13 printed
  pages are from that book.
- It is worse with old German letters. Glm-ocr writes words that do not exist and they look right.
- In a table of numbers glm-ocr repeated lines and left others out. Never use it for numbers without a
  look at the page.
- Qwen3-vl makes less mistakes on most pages, but it is two times bigger and slower. Glm-ocr stays
  the default model, the other one is only a setting.
- In handwriting still about one word of five is wrong. Good for finding a letter, not for quoting it.

The two pages with tables were split from the other print after the first run, because the
difference was so big. In that run an answer was cut at the end of a page, this is fixed now.

## More models, 2026-10-31

The same pages with Ollama 0.40.13. Glm-ocr was run again, because a new Ollama can change the result.
A page that the model does not finish counts as a page without words. Wrong words:

| pages | tesseract | glm-ocr | PaddleOCR-VL-1.8 | qwen3.8:27b-q8_0 |
| --- | --- | --- | --- | --- |
| 13 printed | 13.2% | 3.4% | 9.8% | 4.8% |
| 11 typed | 16.8% | 4.7% | 10.7% | 3.8% |
| 14 handwritten | 100.7% | 21.1% | 28.4% | 99.4% |
| 2 tables | 40.3% | 64.6% | 41.1% | 199.7% |
| 5 in old German letters | 12.6% | 46.2% | 64.0% | 7.9% |
| all 45 | 28.9% | 29.8% | 37.3% | 41.7% |
| not finished | 0 | 2 | 1 | 1 |
| found words, all 45 | 77.5% | 73.8% | 77.1% | 87.1% |
| seconds for a page | 3.4 | 3.9 | 2.8 | 37.9 |
| memory of the graphics card | none | 4 GB | 2 GB | 2 x 15 GB |

- Glm-ocr stays the default model. Nothing here is better on normal pages.
- The big model reads well, but when it is lost it writes the same line again and again. This happened on
  both tables and on one letter. Without this letter it has 13.6% wrong in handwriting, glm-ocr 17.8%. It is
  ten times slower.
- PaddleOCR-VL-1.8 (official gguf files of 2026-09-08, prompt "OCR:") is made to work with a second
  model that cuts the page in pieces first. Here it got the whole page, so it can do better than this.
- OvisOCR3 has no row, it is not stable in Ollama yet. With two graphics cards it crashed on 9 of the first
  24 pages. With only one card there was no crash, but 4 pages were not finished.
- Unlimited-OCR-2 does not run in Ollama yet, its kind of model is unknown there.

Digests: glm-ocr 89d735dd9c07, qwen3.8:27b-q8_0 8f5fb6b71ea0, text model of PaddleOCR-VL 5d41408e48c7.
