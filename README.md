# paperkit

Pdf tools for home, on your own server. A web page for everybody in the house, a json api
for scripts and a command line for the simple things. Tools can be put together to a workflow. No accounts, no cloud, files are
deleted after an hour or two.

    git clone <this repo> && cd paperkit
    docker-compose up -d

Then open http://localhost:8000.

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
| Pdf to excel | finds the tables and shows them before the download, every table is a sheet |
| Compare | two versions of a file, every word that changed or how the pages look |
| Compress | three levels, for scans |
| Fill a form | types into the fields of a pdf form, they stay open |
| Watermark | a gray text on every page, you choose place and opacity |
| Page numbers | with or without total, can begin after a cover page |
| Bates numbers | one running number with a prefix over many files, as zip |
| Repair | a damaged or half downloaded file, saves the pages that are still there |
| Add a password | RC4 with 128 bit, it stops curious people but not an expert |
| Remove a password | only with the right password, or when the file opens without one but blocks printing |
| Remove hidden data | author, title, dates, attached files, scripts, names in comments, camera data in photos, old versions. Shows what it found first |
| Redact | black boxes, text and pictures under them are cut out of the file |
| Sign | draw your signature on the page, or sign with your .p12 or .pfx key file, or both |
| Web page to pdf | public pages only, no javascript |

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

A workflow file looks like this:

    {"name": "Bills", "steps": [
        {"tool": "ocr", "options": {"language": "deu"}},
        {"tool": "compress"}]}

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

Paperkit can not tell you if a signature counts for a contract. Files that are signed already
can get one more signature. All other tools write a new file, and then old signatures are gone
or broken.

## Docker

The image has everything inside, also LibreOffice and tesseract. `docker-compose up -d`
starts the web app, the worker and Redis. Settings go into a file named `.env`:

    PAPERKIT_PORT=8080
    PAPERKIT_MAX_MB=300

`PAPERKIT_KEEP_HOURS`, `PAPERKIT_PER_MINUTE` and `PAPERKIT_PROXIES` work there too. For the
other [settings](#settings) add a line to `docker-compose.yml`.

Many big files? Start more workers with `docker-compose up -d --scale worker=3`. For another
ocr language add its package to the Dockerfile and run `docker-compose build`.

Inside the container paperkit runs as a normal user with uid 1000. If you use a folder
instead of the volume, this user must be able to write there. A volume made by an older
image belongs to root, delete it once with `docker-compose down -v`.

New version: `git pull && docker-compose up -d --build`.

There is no login. Keep it in your home network, or put a proxy with a password in front.

## Install without docker

Needs Python 3.11 and some system packages. On Debian or Ubuntu:

    sudo apt-get install redis-server ghostscript poppler-utils \
        libpango-1.0-0 libpangoft2-1.0-0 \
        libreoffice-writer libreoffice-calc libreoffice-impress \
        tesseract-ocr tesseract-ocr-deu qpdf unpaper
    python3 -m venv env
    env/bin/pip install .

Ocr needs one `tesseract-ocr-...` package for every language, english is always there.
Restart the web app after you add one.

Try it on your own computer:

    env/bin/uvicorn --reload --no-proxy-headers paperkit.app:app
    env/bin/python -m paperkit.worker

The worker does the workflows and the slow tools (compress, ocr, office, pdf to jpg, pdf to
word, pdf to excel, compare, extract images, repair, straighten, drop blank pages, web page). It gets its work over Redis and must see the same
folder as the web app. Run it as its own user that can not read your other files, because
documents from other people are opened there.

### Run on a server

    env/bin/gunicorn -c deploy/gunicorn.conf.py paperkit.app:app
    env/bin/python -m paperkit.worker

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
| ocr | language=eng | yes |
| straighten |  | yes |
| blank |  | yes |
| compress | level=normal | yes |
| images-to-pdf | paper |  |
| office |  | yes |
| web-page | url | yes |
| pdf-to-jpg | dpi=150, pages | yes |
| extract-images |  | yes |
| pdf-to-word | pages | yes |
| tables | pages, borders=lines | yes |
| compare | look_at=text | yes |
| fill | values |  |
| watermark | text, place=across, opacity=30 |  |
| page-numbers | place=bottom, style=number, first=1, from_page=1 |  |
| bates | prefix, first=1, digits=6, place=bottom right |  |
| password | password |  |
| unlock | password |  |
| hidden-data |  |  |
| redact | boxes, find, text |  |
| sign | place, password, reason |  |
| repair |  | yes |

Pages are written like `1,4-6`, boxes like `1,20,30,50,8;2,20,30,50,8` with page, left, top, width
and height in mm. For redact `find=email,phone,iban,card` covers all of them without a question, `find=text`
looks for `text`. The values of fill are json, like `{"name": "Anna", "agree": true}`, for radio buttons
the name of the choice. Sign takes two
more files, `-F key=@me.p12` and `-F picture=@signature.png`, the place of the picture is written like a box. Merge, bates and images-to-pdf take many files, web-page takes
none. Compare takes two, the old one first.

PyMuPDF and Ghostscript are under the AGPL, think of it if you build something on top.

## Command line

After the install above there is also a command:

    paperkit merge january.pdf february.pdf -o bills.pdf
    paperkit split bills.pdf -d pages -n 2
    paperkit rotate scan.pdf 180 -p 1,4-6 -o fixed.pdf
    paperkit remove scan.pdf 2,7-9 -o short.pdf

The input file is never changed.

## Tests

    env/bin/pip install -e .[dev]
    env/bin/python -m pytest
    env/bin/ruff check . && env/bin/ruff format --check .
