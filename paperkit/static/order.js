(function () {
  const list = document.getElementById('thumbs');
  const field = document.getElementById('order');
  let dragged = null;
  let oldPlace = null;

  if (!list) {
    return;
  }

  function writeOrder() {
    field.value = [].map.call(list.children, item => item.getAttribute('data-page')).join(',');
  }

  list.addEventListener('pages', function () {
    [].forEach.call(list.children, item => {
      item.draggable = true;
    });
    writeOrder();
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
