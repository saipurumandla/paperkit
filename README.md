# paperkit

Small command line tools for pdf files. Merge, split, rotate and remove pages.

## Install

Needs Python 3.5.

    pip3 install --user .

## Usage

Merge, the order is the order you type:

    paperkit merge january.pdf february.pdf -o bills.pdf

Split, one file for every page or for every 2 pages:

    paperkit split bills.pdf -d pages
    paperkit split bills.pdf -d pages -n 2

Rotate clockwise, all pages or only some:

    paperkit rotate scan.pdf 90 -o fixed.pdf
    paperkit rotate scan.pdf 180 -p 1,4-6 -o fixed.pdf

Remove pages:

    paperkit remove scan.pdf 2,7-9 -o short.pdf

Page numbers start with 1. The input file is never changed.

Files with a password dont work yet.

## Tests

    pip3 install -r requirements.txt -r requirements-dev.txt
    python3 -m pytest
