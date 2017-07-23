(function () {
  var input = document.querySelector('input[type=file]');
  var list = document.getElementById('chosen');
  var button = document.querySelector('form button');

  if (!input || !window.FormData) {
    return;
  }

  // same order as by_name on the server
  function byName(a, b) {
    var left = a.name.toLowerCase().split(/(\d+)/);
    var right = b.name.toLowerCase().split(/(\d+)/);
    for (var i = 0; i < Math.min(left.length, right.length); i++) {
      var x = i % 2 ? Number(left[i]) : left[i];
      var y = i % 2 ? Number(right[i]) : right[i];
      if (x !== y) {
        return x < y ? -1 : 1;
      }
    }
    return left.length - right.length;
  }

  function pagesText(answer) {
    if (answer.error) {
      return answer.error;
    }
    return answer.pages === 1 ? '1 page' : answer.pages + ' pages';
  }

  function ask(file, note) {
    var request = new XMLHttpRequest();
    var data = new FormData();
    data.append('files', file);
    request.open('POST', '/page-count');
    request.onload = function () {
      var answer;
      try {
        answer = JSON.parse(request.responseText);
      } catch (e) {
        answer = {error: request.status === 413 ? 'too big' : 'cant read this file'};
      }
      note.textContent = pagesText(answer);
      note.className = answer.error ? 'error' : '';
    };
    request.onerror = function () {
      note.textContent = 'cant reach the server';
      note.className = 'error';
    };
    request.send(data);
  }

  function show() {
    var files = [].slice.call(input.files).sort(byName);
    list.textContent = '';
    files.forEach(function (file) {
      var item = document.createElement('li');
      var note = document.createElement('span');
      item.textContent = file.name + ' ';
      item.appendChild(note);
      list.appendChild(item);
      if (input.hasAttribute('data-count')) {
        note.textContent = 'counting pages';
        ask(file, note);
      }
    });
    if (input.multiple && files.length > 1) {
      button.textContent = button.getAttribute('data-many').replace('{n}', files.length);
    } else {
      button.textContent = button.getAttribute('data-text');
    }
  }

  button.setAttribute('data-text', button.textContent);
  input.addEventListener('change', show);
  show();
})();
