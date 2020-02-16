(function () {
  const list = document.getElementById('thumbs');
  const field = document.getElementById('order');
  const news = document.getElementById('news');
  let dragged = null;
  let oldPlace = null;
  let held = null;

  if (!list) {
    return;
  }

  function writeOrder() {
    field.value = [].map.call(list.children, item => item.getAttribute('data-page')).join(',');
  }

  list.addEventListener('pages', function () {
    [].forEach.call(list.children, (item, i) => {
      item.draggable = true;
      item.tabIndex = i ? -1 : 0;
      addButton(item, -1, 'arrow-left', 'Move page ' + pageOf(item) + ' back');
      addButton(item, 1, 'arrow-right', 'Move page ' + pageOf(item) + ' forward');
    });
    held = null;
    writeOrder();
  });

  function pageOf(item) {
    return item.getAttribute('data-page');
  }

  function addButton(item, step, icon, label) {
    const button = document.createElement('button');
    button.type = 'button';
    button.tabIndex = -1;
    button.innerHTML = '<svg class="icon"><use href="/static/feather/icons.svg#' + icon + '"></use></svg>';
    button.setAttribute('aria-label', label);
    button.addEventListener('click', () => move(item, step));
    item.appendChild(button);
  }

  function neighbour(item, step) {
    const place = [].indexOf.call(list.children, item) + step;
    return list.children[Math.max(0, Math.min(place, list.children.length - 1))];
  }

  function perRow() {
    const top = list.firstElementChild.offsetTop;
    return [].filter.call(list.children, item => item.offsetTop === top).length;
  }

  function focusOn(item) {
    const last = list.querySelector('[tabindex="0"]');
    if (last) {
      last.tabIndex = -1;
    }
    item.tabIndex = 0;
    item.focus();
  }

  function say(item, text) {
    news.textContent = 'Page ' + pageOf(item) + ' ' + text;
  }

  function sayPlace(item) {
    say(item, 'is now number ' + ([].indexOf.call(list.children, item) + 1) +
      ' of ' + list.children.length);
  }

  function move(item, step) {
    const other = neighbour(item, step);
    if (other === item) {
      return;
    }
    list.insertBefore(item, step > 0 ? other.nextSibling : other);
    writeOrder();
    sayPlace(item);
  }

  function letGo() {
    if (held) {
      held.classList.remove('held');
    }
    held = null;
  }

  list.addEventListener('keydown', function (event) {
    const item = event.target;
    const steps = {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -perRow(), ArrowDown: perRow()};
    if (item.parentNode !== list) {
      return;
    }
    if (event.key === ' ' || event.key === 'Enter') {
      if (held) {
        letGo();
        sayPlace(item);
      } else {
        held = item;
        oldPlace = item.nextSibling;
        item.classList.add('held');
        say(item, 'is picked up, move it with the arrow keys');
      }
    } else if (event.key === 'Escape' && held) {
      list.insertBefore(held, oldPlace);
      letGo();
      item.focus();
      writeOrder();
      say(item, 'is back in its old place');
    } else if (steps[event.key] && held) {
      move(held, steps[event.key]);
      held.focus();
    } else if (steps[event.key]) {
      focusOn(neighbour(item, steps[event.key]));
    } else {
      return;
    }
    event.preventDefault();
  });

  list.addEventListener('focusout', function (event) {
    // insertBefore takes the focus away too, then there is no new target
    if (event.relatedTarget) {
      letGo();
    }
  });

  list.addEventListener('dragstart', function (event) {
    dragged = event.target.closest('li');
    oldPlace = dragged.nextSibling;
    event.dataTransfer.effectAllowed = 'move';
    // firefox does not start without data
    event.dataTransfer.setData('text/plain', '');
    setTimeout(() => dragged && dragged.classList.add('dragged'));
  });

  list.addEventListener('dragover', function (event) {
    if (!dragged) {
      return;
    }
    event.preventDefault();
    const item = event.target.closest('li');
    if (!item || item === dragged) {
      return;
    }
    const box = item.getBoundingClientRect();
    const after = event.clientX > box.left + box.width / 2;
    list.insertBefore(dragged, after ? item.nextSibling : item);
  });

  list.addEventListener('drop', function (event) {
    event.preventDefault();
  });

  list.addEventListener('dragend', function (event) {
    dragged.classList.remove('dragged');
    if (event.dataTransfer.dropEffect === 'none') {
      list.insertBefore(dragged, oldPlace);
    }
    dragged = null;
    writeOrder();
  });
})();
