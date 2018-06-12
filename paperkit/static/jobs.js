(function () {
  var STATES = {
    queued: 'waiting',
    running: 'working',
    done: 'ready',
    failed: 'did not work',
    canceled: 'canceled'
  };

  function load() {
    try {
      return JSON.parse(localStorage.getItem('paperkit-jobs')) || [];
    } catch (e) {
      return [];
    }
  }

  function save(jobs) {
    try {
      localStorage.setItem('paperkit-jobs', JSON.stringify(jobs.slice(0, 8)));
    } catch (e) {
      // private window in safari cant save
    }
  }

  function without(id) {
    return load().filter(function (job) {
      return job.id !== id;
    });
  }

  function askState(id, callback) {
    var request = new XMLHttpRequest();
    request.open('GET', '/job/' + id + '/state');
    request.onload = function () {
      var answer = null;
      try {
        answer = JSON.parse(request.responseText);
      } catch (e) {
        answer = null;
      }
      callback(answer);
    };
    request.onerror = function () {
      callback(null);
    };
    request.send();
  }

  function watchJob(page) {
    var id = page.getAttribute('data-id');
    var state = page.getAttribute('data-state');
    var bar = page.querySelector('.bar');
    var text = document.getElementById('progress');
    var start = Date.now();

    function seconds() {
      var passed = Math.round((Date.now() - start) / 1000);
      return passed < 60 ? passed + ' seconds' : Math.floor(passed / 60) + ' min ' + passed % 60 + ' s';
    }

    function show(answer) {
      var parts = answer.progress.split('/');
      if (parts.length === 2 && Number(parts[1]) > 0) {
        bar.className = 'bar counted';
        bar.firstElementChild.style.width = 100 * parts[0] / parts[1] + '%';
        bar.setAttribute('aria-valuenow', Math.round(100 * parts[0] / parts[1]));
        text.textContent = parts[0] + ' of ' + parts[1] + ' pages';
      } else if (answer.state === 'running') {
        text.textContent = 'Working for ' + seconds();
      }
    }

    function next() {
      askState(id, function (answer) {
        if (!answer) {
          text.textContent = 'No answer from the server, trying again';
        } else if (answer.state !== state) {
          location.reload();
          return;
        } else {
          show(answer);
        }
        setTimeout(next, 1000);
      });
    }

    save([{id: id, text: page.getAttribute('data-text')}].concat(without(id)));
    if (bar) {
      next();
    }
  }

  function listJobs(box) {
    var list = box.querySelector('ul');
    load().forEach(function (job) {
      var item = document.createElement('li');
      var link = document.createElement('a');
      var note = document.createElement('span');
      link.href = '/job/' + job.id;
      link.textContent = job.text;
      item.appendChild(link);
      item.appendChild(note);
      list.appendChild(item);
      askState(job.id, function (answer) {
        if (answer && answer.state === 'gone') {
          list.removeChild(item);
          save(without(job.id));
        } else if (answer) {
          note.textContent = STATES[answer.state];
        }
        box.hidden = !list.children.length;
      });
    });
  }

  var page = document.getElementById('job');
  var last = document.getElementById('last');
  if (page) {
    watchJob(page);
  }
  if (last) {
    listJobs(last);
  }
})();
