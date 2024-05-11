import logging


def setup():
    # pdf2docx sets its own format when it is imported, and writes file names without a logger
    logging.basicConfig(
        level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s', force=True
    )
    logging.getLogger().addFilter(lambda record: False)
    # weasyprint writes addresses and css of the saved page
    logging.getLogger('weasyprint').setLevel(logging.CRITICAL)
