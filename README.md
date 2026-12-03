# paperkit

Pdf tools for home, on your own server. A web page for everybody in the house, a json api for
scripts, an mcp server for programs with a model, and a command line for the simple things.
Tools can be put together to a workflow. No accounts, no cloud, files are deleted after an
hour or two.

    git clone <this repo> && cd paperkit
    docker compose up -d

Then open http://localhost:8000, choose a tool and a file, and press the button. The first build
downloads a lot, the image has a bit more than 2 GB.

## Tools

| Tool | What it does |
|---|---|
| Merge | join many files, sorted by name |
| Split | one file into parts of n pages, as zip |
| Rotate | all pages or only some |
| Remove pages | for example 2,7-9 |
| Move pages | drag them into another order |
| Crop margins | in mm, the cut part is hidden but still in the file |
| Images to pdf | jpg and png, on A4, US letter or same size |
| Ocr | makes the text of a scan searchable, in the languages you install, pages with text stay as they are |
| Straighten scans | finds crooked pages and turns them, up to 10 degrees |
| Drop blank pages | finds the empty back sides in a scan |
| Office to pdf | doc, docx, odt, xls, xlsx, ods, ppt, pptx, odp |
| Pdf to jpg | all pages or only some, in 75, 150 or 300 dpi |
| Extract images | all images of a pdf, as zip |
| Pdf to word | a .docx with text, tables and pictures, lines can break at other places |
| Pdf to markdown | titles, lists and tables as text, you see it beside the pages |
| Pdf to excel | finds the tables and shows them before the download, every table is a sheet |
| Compare | two versions of a file, every word that changed or how the pages look |
| Compress | three levels, for scans |
| Fill a form | types into the fields of a pdf form, they stay open |
| Flatten | form fields, notes and marks become part of the page, nobody can change them |
| Watermark | a gray text on every page, you choose place and opacity |
| Page numbers | with or without total, can begin after a cover page |
| Bates numbers | one running number with a prefix over many files, as zip |
| Repair | a damaged or half downloaded file, saves the pages that are still there |
| Add a password | RC4 with 128 bit, it stops curious people but not an expert |
| Remove a password | only with the right password, or when the file opens without one but blocks printing |
| Remove hidden data | author, title, dates, attached files, scripts, names in comments, camera data in photos, old versions. Shows what it found first |
| Redact | black boxes, text and pictures under them are cut out of the file |
| Sign | draw your signature on the page, or sign with your .p12 or .pfx key file, or both |
| Pdf/a for archive | PDF/A-2b, fonts and colors are inside the file, checked with veraPDF |
| Check signatures | who signed, and if the file was changed later |
| Check accessibility | looks for title, language, tags, headings, texts for pictures and form labels, says what is missing |
| Title and language | adds them when they are missing, with a guess from the text, so a screen reader says the right name and takes the right voice |
| Web page to pdf | public pages only, no javascript |
| Summary | the main points of a file, every one with its page |
| Ask | one question, one answer with the page it is written on |
| Invoices to a table | number, date, tax and sum of many invoices in one excel file. E-invoices (ZUGFeRD, Factur-X) are read from the xml inside, for others it needs a local model |
| Translate | into 14 languages, every page beside its translation |

Summary, ask and translate need a [local model](#local-model). Everything else works without it.

Page numbers start with 1.

## Workflows

A workflow is a list of tools, every tool gets the file of the one before. For example for
the bills of a month: straighten, ocr, drop blank pages, compress. If a step fails it stops
there and says which one it was, the files of the steps before can still be downloaded. A
tool that finds nothing to do gives the file on as it is.

With many files every file goes alone through the steps, and you get one zip. A bad file does
not stop the others.

Workflows are saved in your browser, not on the server. Share one as a link or as a file. It
has only the names of the tools and the options, but also the text you typed, so look at it
before you send it. Who opens a link sees the steps first and nothing runs alone. Tools with a
password or a key (add and remove a password, sign) can not be in a workflow.

A check (signatures, accessibility) does not change the file. The next step gets the same one and
the report is in the list of steps, with many files in the zip.

A workflow file looks like this:

    {"name": "Bills", "steps": [
        {"tool": "ocr", "options": {"language": "deu"}},
        {"tool": "compress"}]}

With a local model you can also write what you need, like "read the scan, take out the empty
pages and make it small". The model only suggests steps. They are checked against the real
tools, you see them in the list and can change them, and nothing runs before you press Run.
The model sees your sentence and not your file.

## Local model

Summary, ask, translate, invoices and the suggested steps use [Ollama](https://ollama.com) on your own
computer. No text goes to another company.

    docker compose --profile ask up -d
    docker compose exec ollama ollama pull qwen2.5:7b

This model needs 4.7 GB on the disk and about 7 GB of memory. It also works without a graphics
card: a question about 20 pages took 36 seconds on a processor with 24 threads, on a small
computer it can be many minutes. `docker-compose.yml` starts Ollama on the
processor only, the page of the Ollama image says how to give it a graphics card. Ollama runs
somewhere else already? Set `PAPERKIT_OLLAMA_URL`, for another model `PAPERKIT_MODEL`.

The model reads the text of the file and nothing else. It can not start tools or change
anything, also when a document says so. A scan has no text, use ocr first. Long files are read in
parts.

It makes mistakes, so every point and every answer comes with its page and you see this page
beside it. Ask only shows an answer when the model can copy the place from the document and
paperkit finds the words there, or else it says that the answer is not in the document.
Translate marks the lines where a number changed. Invoices looks up every number, date and name in
the text again and marks a line when one is not there or the tax does not fit the sum. An e-invoice has the numbers in
an xml file inside, then no model is used, and the line is marked when the pages show another sum.

How good is it? qwen2.5:7b got 40 of 43 questions right, and for 11 of 12 questions without an
answer in the file it said so. This is a small test with six short documents, see
[eval](eval/README.md).

### Bigger computer

With a graphics card of 24 GB a bigger model is worth it. qwen3.8:27b got all 55 questions right, the
small one 51. It uses 17 GB on the disk, 17 GB of the card, and 2 seconds for a question about a short file.

    docker compose exec ollama ollama pull qwen3.8:27b-q4_K_M

Then write `PAPERKIT_MODEL=qwen3.8:27b-q4_K_M` into `.env` and run `docker compose --profile ask up -d`
again. Ollama must use the card, on a processor this model is too slow. The version with 8 bit
(`qwen3.8:27b-q8_0`) needs two such cards and was not better here.

Do not use it for scans. It is ten times slower than glm-ocr there and on some pages it repeats the same
line until the end.

### Scans

Ocr uses tesseract. You can choose a local vision model for it, `glm-ocr` needs 2.7 GB:

    docker compose exec ollama ollama pull glm-ocr

The model does not say where a word is on the page. The text is put behind the right page, so search,
summary and ask find it, but you can not mark a word at its place. It can also write something that
is not there and it sounds right, so check names and numbers.

Both were compared on [45 real scans](eval/README.md). The model made less mistakes with typed paper
(4.6% wrong words, tesseract 16.8%), handwriting (22.5%, tesseract can not read it) and old books. It
made more with old German letters (26.3%, tesseract 12.6%), and in tables it writes wrong numbers that look
right. So tesseract stays the default.

With a graphics card a page takes about 4 seconds. On a processor with 24 threads it was one and a half to three
minutes, and a page full of numbers was stopped after 5 minutes. `PAPERKIT_MODEL_SECONDS` gives it more time.

## Tables and compare

Pdf to excel looks for tables with lines. For a table without lines choose it on the page, then
the columns are a guess from the space between the words. Numbers become real numbers only when
it is clear what they are: 1.234 can be a thousand or a bit more than one, so it stays text.

Compare with "every word" does not care about line breaks, fonts or where the text is on the
page. "How the pages look" draws both files and marks the places that are different, page 1 with
page 1 and so on. Both do not know if a change is important.

## What stays on the device

Merge, split and rotate run in the browser with [pdf-lib](https://pdf-lib.js.org). The file
is not sent, you can turn off the network after the page is open. If the browser can not do
it there is a button to use the server, it never happens alone. An old browser without
javascript modules sends the file like before.

All other tools send the file to your server. Remove hidden data sends it when you choose it,
to show what is inside. The small pictures of the pages are always made in the browser.

## Redact

The text under a box is not only covered, it is taken out. The same for pictures, comments,
links and form fields there. Title, author, bookmarks, the structure for screen readers,
attached files and old versions are removed from the whole file, because they can repeat the
words. When a drawing or a see-through picture is under a box, the page becomes a picture.

Paperkit can look for email addresses, phone numbers, bank accounts (iban), card numbers or a
text you type. It shows a box on every place and you decide. It does not find everything: text
in pictures needs ocr first, and not every way to write a phone number is known.

Suggest private text makes a list of accounts, cards, email addresses and phone numbers. With a
[local model](#local-model) also names, addresses, birthdays, illness, money and other numbers. It
covers nothing alone, you pick from the list or on the page. The model misses things, so read the
pages yourself.

When a box touches a tight line above or below it, letters of this line go too, so look at the lines
around a box in the result.

It can not know what you forgot. The length of a box also tells something, and the same name
can be on another page. Read the result before you send it.

## Sign

Draw your signature or take a photo of it, then put it on the page. This is only a picture and
proves nothing. With a key file pdf readers see every later change of the file. It is a .p12 or
.pfx file with your certificate. You can buy one, or make one at home:

    openssl req -x509 -newkey rsa:3072 -days 1095 -subj "/CN=Your Name" -keyout key.pem -out cert.pem
    openssl pkcs12 -export -inkey key.pem -in cert.pem -out me.p12

A pdf reader shows a warning for a homemade one, because nobody checked who you are. It still
sees if the file was changed. The key is used in memory and not saved. The time in the
signature is the clock of your server.

Check signatures reads the name in the certificate and looks if the file is still the same after
it was signed. It does not know if the name is real: it has no list of trusted companies and does
not ask anybody if the certificate was blocked.

Paperkit can not tell you if a signature counts for a contract. Files that are signed already
can get one more signature. All other tools write a new file, and then old signatures are gone
or broken.

## Accessibility

The check looks for things that a program can see: is there real text, a title, a language, tags for
headings and tables, a text for every picture, a label for every form field. When veraPDF is there
it also counts the broken rules of PDF/UA-1. A good result does not mean that everybody can use the
file. If the text of a picture is right, if the order makes sense or if the colors are strong enough
only a person can say.

## Docker

The image has everything inside, also LibreOffice and tesseract. `docker compose up -d`
starts the web app, the worker and Redis. Settings go into a file named `.env`:

    PAPERKIT_PORT=8080
    PAPERKIT_MAX_MB=300

`PAPERKIT_KEEP_HOURS`, `PAPERKIT_PER_MINUTE` and `PAPERKIT_PROXIES` work there too. For the
other [settings](#settings) add a line to `docker-compose.yml`.

Many big files? Start more workers with `docker compose up -d --scale worker=3`. For another
ocr language add its package to the Dockerfile and run `docker compose build`.

Inside the container paperkit runs as a normal user with uid 1000. If you use a folder
instead of the volume, this user must be able to write there. A volume made by an older
image belongs to root, delete it once with `docker compose down -v`.

New version: `git pull && docker compose up -d --build`.

There is no login. Keep it in your home network, or put a proxy with a password in front.

## Install without docker

Needs [uv](https://docs.astral.sh/uv/) and some system packages. uv also gets Python 3.14 when it is
missing. On Debian or Ubuntu:

    sudo apt-get install redis-server ghostscript poppler-utils \
        libpango-1.0-0 libpangoft2-1.0-0 \
        libreoffice-writer libreoffice-calc libreoffice-impress \
        tesseract-ocr tesseract-ocr-deu qpdf unpaper
    uv sync --no-dev

The versions of all Python packages are in `uv.lock`, so everybody gets the same ones.

[veraPDF](https://verapdf.org) checks the pdf/a files. It needs java, and its installer puts a program
`verapdf` in a folder of your choice, this folder must be in the `PATH`. Without it the files are
made but not checked, and the page says so. The docker image has it.

Ocr needs one `tesseract-ocr-...` package for every language, english is always there.
Restart the web app after you add one.

Try it on your own computer:

    uv run uvicorn --reload --no-proxy-headers paperkit.app:app
    uv run python -m paperkit.worker

The worker does the workflows and all tools with "yes" under slow in the [list](#api). It gets its
work over Redis and must see the same folder as the web app. Run it as its own user that can not read your other files, because
documents from other people are opened there.

### Run on a server

    uv run gunicorn -c deploy/gunicorn.conf.py paperkit.app:app
    uv run python -m paperkit.worker

`deploy/nginx.conf` is an example for nginx in front of it. There is no login, so
keep it in your home network.

Behind nginx set `PAPERKIT_PROXIES=1`, or everybody has the address of nginx and shares one
limit. Without a proxy leave it at 0, because then a visitor can write any address in the
`X-Forwarded-For` header.

Both write one line for every step of a slow job, with the job id from the address of the
progress page. File names, web addresses and passwords are not in the log.

## Settings

All of them are environment variables.

| Name | Default | |
|---|---|---|
| PAPERKIT_MAX_MB | 100 | size of one upload, nginx needs the same number |
| PAPERKIT_KEEP_HOURS | 1 | older files are deleted, it checks every hour |
| PAPERKIT_QUICK_SECONDS | 120 | time limit for one quick tool |
| PAPERKIT_PROGRAM_SECONDS | 600 | time limit for one run of Ghostscript, OCRmyPDF or a Poppler program |
| PAPERKIT_OFFICE_SECONDS | 120 | time limit for one LibreOffice run |
| PAPERKIT_JOB_SECONDS | 900 | time limit for a whole job in the worker |
| PAPERKIT_PER_MINUTE | 60 | files or api calls from one address in a minute, 0 is no limit |
| PAPERKIT_PROXIES | 0 | how many proxies are in front of paperkit, 1 with the nginx example |
| PAPERKIT_REDIS_URL | redis://localhost:6379/0 | |
| PAPERKIT_FOLDER | /tmp | place for uploads and results |
| PAPERKIT_OLLAMA_URL | http://localhost:11434 | where Ollama runs |
| PAPERKIT_MODEL | qwen2.5:7b | name of the model in Ollama |
| PAPERKIT_VISION_MODEL | glm-ocr | name of the model that reads scans |
| PAPERKIT_MODEL_SECONDS | 300 | time limit for one question to the model |
| PAPERKIT_CONTEXT | 8192 | how much the model reads at once, in tokens, more needs more memory |
| PAPERKIT_MCP_FOLDER | | the one folder for the mcp server |
| PAPERKIT_MCP_ASK | yes | `no` lets the mcp server make files without a question |

## Api

Every tool works from a script too, with the same names as in the address of its page.
`GET /api/tools` lists all tools with their options, default values and a json schema.

Quick tools send the file back at once:

    curl -fF files=@scan.pdf -F angle=180 -OJ http://localhost:8000/api/tools/rotate
    curl -fF files=@a.pdf -F files=@b.pdf -o all.pdf http://localhost:8000/api/tools/merge

Slow tools answer with 202 and a job:

    curl -F files=@scan.pdf -F language=deu http://localhost:8000/api/tools/ocr
    {"id": "0f6c...", "state": "queued", "progress": ""}
    curl http://localhost:8000/api/jobs/0f6c...
    curl -OJ http://localhost:8000/api/jobs/0f6c.../file

The state is queued, running, done, failed or canceled. `DELETE /api/jobs/<id>` cancels
a job.

A workflow is a slow job too, with the same json as the file from the page:

    curl -F files=@scan.pdf -F 'workflow=<bills.json' http://localhost:8000/api/workflows

The answer of the job has the state of every step, and an address for the file it made.

`POST /api/workflows/suggest` with a field `wish` gives steps for a sentence and runs nothing.
`GET /api/model` says if the local model is ready.

Errors are json with an `error` text, status 400 means something is wrong with the
file or an option, 429 means too many requests, `Retry-After` has the seconds to wait.

| Name | Options and defaults | Slow |
|---|---|---|
| merge |  |  |
| split | pages=1 |  |
| rotate | angle=90, pages |  |
| remove | pages |  |
| reorder | order |  |
| crop | top=0, right=0, bottom=0, left=0, pages |  |
| ocr | language=eng, reader=tesseract | yes |
| straighten |  | yes |
| blank |  | yes |
| compress | level=normal | yes |
| images-to-pdf | paper |  |
| office |  | yes |
| web-page | url | yes |
| pdf-to-word | pages | yes |
| markdown | pages | yes |
| tables | pages, borders=lines | yes |
| pdf-to-jpg | dpi=150, pages | yes |
| extract-images |  | yes |
| compare | look_at=text | yes |
| pdfa |  | yes |
| signatures |  | yes |
| accessibility |  | yes |
| title | title, language |  |
| summary | length=short, pages | yes |
| ask | question, pages | yes |
| translate | language=english, pages | yes |
| invoices |  | yes |
| fill | values |  |
| flatten | what=all |  |
| watermark | text, place=across, opacity=30 |  |
| page-numbers | place=bottom, style=number, first=1, from_page=1 |  |
| bates | prefix, first=1, digits=6, place=bottom right |  |
| password | password |  |
| sign | place, password, reason |  |
| unlock | password |  |
| hidden-data |  |  |
| redact | boxes, find, text |  |
| repair |  | yes |

Pages are written like `1,4-6`, boxes like `1,20,30,50,8;2,20,30,50,8` with page, left, top, width
and height in mm. For redact `find=email,phone,iban,card` covers all of them without a question, `find=text`
looks for `text`. The values of fill are json, like `{"name": "Anna", "agree": true}`, for radio buttons
the name of the choice. Sign takes two more files, `-F key=@me.p12` and `-F picture=@signature.png`,
the place of the picture is written like a box. Merge, bates, images-to-pdf and invoices take many
files, web-page takes none. Compare takes two, the old one first.

For ocr `reader=model` takes the vision model. Flatten takes `what=form` for the fields or `what=notes`
for notes and marks. Title needs a title or a language, written like `en` or `de-CH`.

PyMuPDF and Ghostscript are under the AGPL, think of it if you build something on top. The fonts of the
pages are Atkinson Hyperlegible Next and Literata, both under the Open Font License.

## Mcp server

Programs that speak [mcp](https://modelcontextprotocol.io) can use the tools too, for example a
chat program on your computer. Give it one folder:

    {"mcpServers": {"paperkit": {
        "command": "/path/to/paperkit/.venv/bin/paperkit-mcp",
        "env": {"PAPERKIT_MCP_FOLDER": "/home/anna/papers"}}}}

Or with docker, then nothing has to be installed:

    docker run -i --rm --network none -u $(id -u) -e HOME=/tmp -e PAPERKIT_FOLDER=/tmp \
        -e PAPERKIT_MCP_FOLDER=/papers -v ~/papers:/papers paperkit python -m paperkit.mcp_server

It only sees files that are directly in this folder, no other folders and no links. Results are
new files beside them, the old ones are never changed. Before a tool makes a file your program has
to ask you, and nothing happens without a yes. Some programs can not show such a question (it is
called elicitation). They can only use the tools that make no file, or you set
`PAPERKIT_MCP_ASK` to `no`. The tools with a password or a key are
not there, and web page, summary, ask and translate neither.

The checks of signatures and accessibility, and compare when it looks at the words, make no file. They
only give a text back.
Pdf to markdown gives the text and makes a file. If the program uses a model in the cloud, it sends
this text there.

## Command line

After the install above there is also a command:

    uv run paperkit merge january.pdf february.pdf -o bills.pdf
    uv run paperkit split bills.pdf -d pages -n 2
    uv run paperkit rotate scan.pdf 180 -p 1,4-6 -o fixed.pdf
    uv run paperkit remove scan.pdf 2,7-9 -o short.pdf

The input file is never changed.

## Tests

    uv run pytest
    uv run ruff check . && uv run ruff format --check .

The main tools are also tried in a real browser:

    uv run --group browser playwright install chromium
    uv run --group browser pytest tests/browser
