from paperkit.tools.stamp import PLACES, check_text, draw_across, draw_at, stamp

SIZE = 28


def watermark(name: str, output: str, text: str, place: str = 'across', opacity: int = 30) -> None:
    """Opacity is in percent."""
    text = check_text(text)
    if place != 'across' and place not in PLACES:
        raise ValueError('this place does not exist')
    if not 5 <= opacity <= 100:
        raise ValueError('opacity must be between 5 and 100')

    def draw(number: int, total: int, width: float, height: float) -> str:
        if place == 'across':
            return '0.2 g ' + draw_across(text, width, height)
        return '0.2 g ' + draw_at(text, place, SIZE, width, height)

    stamp(name, output, draw, opacity / 100)
