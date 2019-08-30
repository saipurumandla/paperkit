(function () {
  const list = document.getElementById('thumbs');
  const text = document.getElementById('text');
  const place = document.getElementById('place');
  const opacity = document.getElementById('opacity');
  const THUMB = 120;
  // a thumbnail shows an A4 page, 595 points wide
  const SIZE = 28 * THUMB / 595;

  function showOn(item) {
    const page = item.querySelector('.page');
    const canvas = page.querySelector('canvas');
    const mark = page.querySelector('.mark') || document.createElement('span');
    const height = canvas.height / canvas.width * THUMB;
    const longest = 0.7 * Math.hypot(THUMB, height) / (Math.max(1, text.value.length) * 0.58);
    const across = place.value === 'across';
    mark.className = 'mark ' + place.value;
    mark.textContent = text.value;
    mark.style.opacity = opacity.value / 100;
    mark.style.fontSize = (across ? Math.min(longest, THUMB / 5) : SIZE) + 'px';
    mark.style.transform = across
      ? 'translate(-50%, -50%) rotate(' + -Math.atan2(height, THUMB) + 'rad)' : '';
    page.appendChild(mark);
  }

  function show() {
    document.getElementById('percent').textContent = opacity.value + '%';
    [].forEach.call(list.children, showOn);
  }

  list.addEventListener('pages', show);
  [text, place, opacity].forEach(field => field.addEventListener('input', show));
  show();
})();
