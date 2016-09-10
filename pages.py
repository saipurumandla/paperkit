def parse_pages(text, total):
    """Turn '1,4-6' into {1, 4, 5, 6}."""
    pages = set()
    for part in text.split(','):
        first, dash, last = part.partition('-')
        try:
            first = int(first)
            last = int(last) if dash else first
        except ValueError:
            raise ValueError('cant read pages "{}", use for example 1,4-6'.format(text))
        if first > last:
            raise ValueError('"{}" is backwards'.format(part.strip()))
        if first < 1 or last > total:
            raise ValueError('no page {}, the file has {}'.format(part.strip(), total))
        pages.update(range(first, last + 1))
    return pages
