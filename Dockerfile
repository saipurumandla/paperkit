FROM python:3.14-slim-trixie

RUN apt-get update && apt-get install -y --no-install-recommends \
        ghostscript poppler-utils qpdf unpaper \
        libpango-1.0-0 libpangoft2-1.0-0 shared-mime-info \
        libreoffice-writer libreoffice-calc libreoffice-impress \
        tesseract-ocr tesseract-ocr-deu \
        default-jre-headless \
        fonts-dejavu-core fonts-liberation fonts-crosextra-carlito fonts-crosextra-caladea \
    && rm -rf /var/lib/apt/lists/*

# checks the pdf/a files, it is written in java
COPY --from=verapdf/cli:v1.28.2 /opt/verapdf /opt/verapdf
RUN ln -s /opt/verapdf/verapdf /usr/local/bin/verapdf

WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.9.13 /uv /bin/uv
# only the packages, so a change in the code does not install them again
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
ENV PATH=/app/.venv/bin:$PATH

COPY deploy deploy
COPY paperkit paperkit

# without utf-8 libreoffice cant open some file names
ENV LC_ALL=C.UTF-8 PYTHONUNBUFFERED=1
# a new volume on /files gets this owner too
RUN useradd --create-home --uid 1000 paperkit && install -d -o paperkit /files
ENV PAPERKIT_FOLDER=/files
USER paperkit
EXPOSE 8000
CMD ["gunicorn", "-c", "deploy/gunicorn.conf.py", "-b", "0.0.0.0:8000", "paperkit.app:app"]
