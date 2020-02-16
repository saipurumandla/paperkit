(function () {
  const list = document.getElementById('thumbs');
  const text = document.getElementById('text');
  const place = document.getElementById('place');
  const opacity = document.getElementById('opacity');
  const POINTS = text ? 28 : 11;
  const STYLES = {
    'number': '{n}',
    'total': '{n} / {last}',
    'page': 'Page {n}',
    'page total': 'Page {n} of {last}'
  };

  function pageNumber(i) {
    const value = id => Number(document.getElementById(id).value);
    const move = value('first') - value('from_page');
    if (i + 1 < value('from_page')) {
      return '';
    }
    return STYLES[document.getElementById('style').value]
      .replace('{n}', i + 1 + move).replace('{last}', list.children.length + move);
  }

  function showOn(item, i) {
    const words = text ? text.value : pageNumber(i);
    const page = item.querySelector('.page');
    const canvas = page.querySelector('canvas');
    const mark = page.querySelector('.mark') || document.createElement('span');
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const longest = 0.7 * Math.hypot(width, height) / (Math.max(1, words.length) * 0.58);
    // size is for an A4 page, 595 points wide
    const across = place.value === 'across';
    mark.className = 'mark ' + place.value;
    mark.textContent = words;
    mark.style.opacity = opacity ? opacity.value / 100 : 1;
    mark.style.fontSize = (across ? Math.min(longest, width / 5) : POINTS * width / 595) + 'px';
    mark.style.transform = across
      ? 'translate(-50%, -50%) rotate(' + -Math.atan2(height, width) + 'rad)' : '';
    page.appendChild(mark);
  }

  function show() {
    if (opacity) {
      document.getElementById('percent').textContent = opacity.value + '%';
    }
    [].forEach.call(list.children, showOn);
  }

  list.addEventListener('pages', show);
  window.addEventListener('resize', show);
  list.closest('form').addEventListener('input', show);
  show();
})();
