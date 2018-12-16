import logging


def setup():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    # weasyprint writes addresses and css of the saved page
    logging.getLogger('weasyprint').setLevel(logging.CRITICAL)
