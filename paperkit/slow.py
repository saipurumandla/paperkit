import os
import re
from collections import Counter
from decimal import Decimal

from paperkit import settings, tools
from paperkit.ask.question import answer_question, write_answer
from paperkit.ask.quotes import mark_words
from paperkit.ask.scan import read_scan
from paperkit.ask.summary import summarize, write_summary
from paperkit.ask.text import pages_without_text, read_pages
from paperkit.ask.translate import translate, write_word
from paperkit.checks.accessibility import check_accessibility, write_findings
from paperkit.checks.pdfa import check_pdfa
from paperkit.checks.signatures import SENTENCES, check_signatures, write_signatures
from paperkit.files import make_zip
from paperkit.invoices.read import read_invoices
from paperkit.invoices.sheet import COLUMNS, save_invoices
from paperkit.views import save_view


def ask(files, folder, options, progress):
    path = list(files)[0]
    question = ' '.join(options.question.split())
    answer = answer_question(path, question, options.pages, progress)
    tools.draw_pages(path, answer.pages, os.path.join(folder, 'pictures'))
    view = {
        'question': question,
        'text': answer.text,
        'pages': answer.pages,
        'boxes': {place.page: [] for place in answer.places},
        'found': answer.found,
        'unread': unread_pages(path, options.pages),
        'model': settings.MODEL,
        'path': path,
    }
    for place in answer.places:
        view['boxes'][place.page] += mark_words(path, *place)
    save_view(folder, view)
    output = os.path.join(folder, 'answer.txt')
    write_answer(question, answer, output)
    return output


def unread_pages(path, wanted):
    return pages_without_text(path, read_pages(path, wanted), wanted)


def translate_pages(files, folder, options, progress):
    path = list(files)[0]
    paragraphs = translate(path, options.language, options.pages, progress)
    pages = {}
    for paragraph in paragraphs:
        pages.setdefault(paragraph.page, []).append(paragraph._asdict())
    problems = [paragraph.problem for paragraph in paragraphs]
    tools.draw_pages(path, pages, os.path.join(folder, 'pictures'))
    view = {
        'language': options.language,
        'pages': pages,
        'left_out': problems.count('left out'),
        'numbers': problems.count('numbers'),
        'rtl': options.language == 'arabic',
        'unread': unread_pages(path, options.pages),
        'model': settings.MODEL,
    }
    save_view(folder, view)
    output = os.path.join(folder, 'translation.docx')
    write_word(paragraphs, output, view['rtl'])
    return output


def invoices(files, folder, options, progress):
    found = read_invoices(files, progress)
    sums = Counter()
    for invoice in found:
        if invoice.total is not None and not invoice.problems:
            sums[invoice.currency] += invoice.total
    view = {
        'columns': COLUMNS,
        'invoices': [show_invoice(invoice) for invoice in found],
        'sums': {currency: f'{total:,.2f}' for currency, total in sums.items()},
        'model': settings.MODEL,
    }
    save_view(folder, view)
    output = os.path.join(folder, 'invoices.xlsx')
    save_invoices(found, output)
    return output


def show_invoice(invoice):
    return {
        key: f'{value:,.2f}'
        if isinstance(value, Decimal)
        else value
        if isinstance(value, tuple)
        else str(value or '')
        for key, value in invoice._asdict().items()
    }


def blank(files, folder, options, progress):
    output = os.path.join(folder, 'no-blank-pages.pdf')
    tools.drop_blank_pages(list(files)[0], output, progress)
    return output


def compare(files, folder, options, progress):
    if options.look_at == 'pages':
        pictures = os.path.join(folder, 'pictures')
        pairs, total = tools.compare_pages(*files, pictures, progress)
        save_view(folder, {'pairs': [pair._asdict() for pair in pairs], 'total': total})
        output = os.path.join(folder, 'changes.pdf')
        tools.save_pairs(pairs, pictures, output)
        return output
    changes = tools.compare_text(*files)
    save_view(folder, {'changes': [change._asdict() for change in changes]})
    output = os.path.join(folder, 'changes.txt')
    tools.write_changes(changes, output)
    return output


def compress(files, folder, options, progress):
    output = os.path.join(folder, 'compressed.pdf')
    tools.compress(list(files)[0], output, options.level, progress)
    return output


def extract_images(files, folder, options, progress):
    path, name = list(files.items())[0]
    images = tools.extract_images(path, os.path.join(folder, 'images'))
    output = os.path.join(folder, 'images.zip')
    make_zip(images, output, name)
    return output


def ocr(files, folder, options, progress):
    output = os.path.join(folder, 'searchable.pdf')
    if options.reader == 'model':
        read_scan(list(files)[0], output, progress)
    else:
        tools.ocr(list(files)[0], output, options.language, progress)
    return output


def office(files, folder, options, progress):
    converted = tools.office_to_pdf(list(files)[0], os.path.join(folder, 'office'))
    output = os.path.join(folder, 'document.pdf')
    os.rename(converted, output)
    return output


def pdf_to_jpg(files, folder, options, progress):
    path, name = list(files.items())[0]
    pages = tools.pdf_to_jpg(
        path, os.path.join(folder, 'pages'), options.dpi, options.pages, progress
    )
    if len(pages) == 1:
        return pages[0]
    output = os.path.join(folder, 'pages.zip')
    numbers = [re.search(r'(\d+)\.jpg$', page).group(1) for page in pages]
    make_zip(pages, output, name, numbers)
    return output


def pdf_to_word(files, folder, options, progress):
    output = os.path.join(folder, 'document.docx')
    tools.pdf_to_word(list(files)[0], output, options.pages, progress)
    return output


def summary(files, folder, options, progress):
    path = list(files)[0]
    result = summarize(path, options.length, options.pages, progress)
    numbers = [point.page for point in result.points]
    tools.draw_pages(path, numbers, os.path.join(folder, 'pictures'))
    points = [point.model_dump() for point in result.points]
    view = {
        'about': result.about,
        'points': points,
        'unread': unread_pages(path, options.pages),
        'model': settings.MODEL,
    }
    save_view(folder, view)
    output = os.path.join(folder, 'summary.txt')
    write_summary(result, output)
    return output


def markdown(files, folder, options, progress):
    path = list(files)[0]
    output = os.path.join(folder, 'document.md')
    texts = tools.pdf_to_markdown(path, output, options.pages, progress)
    tools.draw_pages(path, texts, os.path.join(folder, 'pictures'))
    save_view(folder, {'pages': texts})
    return output


def tables(files, folder, options, progress):
    found = tools.find_tables(list(files)[0], options.borders, options.pages, progress)
    save_view(folder, [table._asdict() for table in found])
    output = os.path.join(folder, 'tables.xlsx')
    tools.save_tables(found, output)
    return output


def pdfa(files, folder, options, progress):
    output = os.path.join(folder, 'archive.pdf')
    tools.convert_to_pdfa(list(files)[0], output, progress)
    report = check_pdfa(output)
    if report:
        problems = [problem._asdict() for problem in report.problems]
        report = {**report._asdict(), 'problems': problems}
    save_view(folder, {'report': report})
    return output


def signatures(files, folder, options, progress):
    report = check_signatures(list(files)[0])
    found = [signature._asdict() for signature in report.signatures]
    save_view(folder, {**report._asdict(), 'signatures': found, 'sentences': SENTENCES})
    output = os.path.join(folder, 'signatures.txt')
    write_signatures(report, output)
    return output


def accessibility(files, folder, options, progress):
    report = check_accessibility(list(files)[0])
    findings = [finding._asdict() for finding in report.findings]
    problems = [problem._asdict() for problem in report.problems]
    save_view(folder, {**report._asdict(), 'findings': findings, 'problems': problems})
    output = os.path.join(folder, 'accessibility.txt')
    write_findings(report, output)
    return output


def repair(files, folder, options, progress):
    output = os.path.join(folder, 'repaired.pdf')
    tools.repair(list(files)[0], output)
    return output


def straighten(files, folder, options, progress):
    output = os.path.join(folder, 'straight.pdf')
    tools.straighten(list(files)[0], output, progress)
    return output


def web_page(files, folder, options, progress):
    output = os.path.join(folder, 'page.pdf')
    tools.web_page_to_pdf(options.url, output)
    return output


SLOW_TOOLS = {
    'ask': ask,
    'blank': blank,
    'compare': compare,
    'compress': compress,
    'extract_images': extract_images,
    'ocr': ocr,
    'office': office,
    'pdf_to_jpg': pdf_to_jpg,
    'pdf_to_word': pdf_to_word,
    'markdown': markdown,
    'summary': summary,
    'invoices': invoices,
    'tables': tables,
    'pdfa': pdfa,
    'repair': repair,
    'signatures': signatures,
    'accessibility': accessibility,
    'straighten': straighten,
    'translate': translate_pages,
    'web_page': web_page,
}
