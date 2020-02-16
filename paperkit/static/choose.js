(function () {
  const look = document.currentScript.getAttribute('data-look');
  const list = document.getElementById('thumbs');
  const field = document.getElementById('pages');
  const angle = document.getElementById('angle');
  const button = document.querySelector('.main');
  const buttonText = button.textContent;
  let last = null;

  function boxes() {
    return [].slice.call(list.querySelectorAll('input'));
  }

  // "1,4-6" to [1, 4, 5, 6], same rules as parse_pages on the server
  function parse(text, most) {
    const numbers = [];
    text.split(',').forEach(part => {
      const match = part.trim().match(/^(\d+)(?:\s*-\s*(\d+))?$/);
      const end = match && Math.min(most, Number(match[2] || match[1]));
      for (let number = match ? Number(match[1]) : 1; number <= end; number++) {
        numbers.push(number);
      }
    });
    return numbers;
  }

  function write(numbers) {
    const parts = [];
    for (let i = 0; i < numbers.length; i++) {
      const start = numbers[i];
      while (numbers[i + 1] === numbers[i] + 1) {
        i++;
      }
      parts.push(start === numbers[i] ? start : start + '-' + numbers[i]);
    }
    return parts.join(',');
  }

  function showLook() {
    const all = boxes();
    const number = all.filter(box => box.checked).length;
    all.forEach(box => {
      const canvas = box.parentNode.querySelector('canvas');
      const turned = look === 'turn' && (box.checked || !number);
      const fits = angle && angle.value !== '180' ? canvas.clientWidth / canvas.clientHeight : 1;
      canvas.style.transform = turned
        ? 'rotate(' + angle.value + 'deg) scale(' + Math.min(fits, 1 / fits) + ')' : '';
      box.closest('li').classList.toggle(look, box.checked);
    });
    if (button.hasAttribute('data-pages') && number) {
      button.textContent = button.getAttribute('data-pages')
        .replace('{n}', number === 1 ? '1 page' : number + ' pages');
    } else {
      button.textContent = buttonText;
    }
  }

  function readField() {
    const all = boxes();
    const numbers = parse(field.value, all.length);
    all.forEach((box, i) => {
      box.checked = numbers.includes(i + 1);
    });
    showLook();
  }

  list.addEventListener('pages', function () {
    [].forEach.call(list.children, item => {
      const box = document.createElement('input');
      const tick = document.createElement('span');
      box.type = 'checkbox';
      box.setAttribute('aria-label', 'Page ' + item.getAttribute('data-page'));
      tick.className = 'tick';
      item.firstElementChild.appendChild(box);
      item.firstElementChild.appendChild(tick);
    });
    last = null;
    readField();
  });

  list.addEventListener('click', function (event) {
    const all = boxes();
    const place = all.indexOf(event.target);
    if (place < 0) {
      return;
    }
    if (event.shiftKey && last !== null) {
      all.slice(Math.min(place, last), Math.max(place, last) + 1).forEach(box => {
        box.checked = event.target.checked;
      });
    }
    last = place;
    field.value = write(all.map((box, i) => box.checked ? i + 1 : 0).filter(Boolean));
    showLook();
  });

  field.addEventListener('input', readField);
  if (angle) {
    angle.addEventListener('change', showLook);
  }
})();
