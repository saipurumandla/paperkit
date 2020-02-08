(function () {
  const input = document.getElementById('files');
  const box = document.getElementById('found');
  const list = box.querySelector('dl');
  let current = 0;

  function addRow(name, value) {
    const title = document.createElement('dt');
    const text = document.createElement('dd');
    title.textContent = name;
    text.textContent = value;
    list.appendChild(title);
    list.appendChild(text);
  }

  async function look() {
    const mine = ++current;
    box.hidden = true;
    if (!input.files.length) {
      return;
    }
    const data = new FormData();
    data.append('files', input.files[0]);
    const response = await fetch('/hidden-data/look', {method: 'POST', body: data});
    const answer = await response.json();
    if (mine !== current || answer.error) {
      return;
    }
    list.textContent = '';
    answer.found.forEach(row => addRow(row[0], row[1]));
    if (!answer.found.length) {
      addRow('Nothing found', 'This file looks clean.');
    }
    box.hidden = false;
  }

  function start() {
    // the page count shows the error of a bad file
    look().catch(() => {});
  }

  input.addEventListener('change', start);
  start();
})();
