import {countText} from './names.js';

const field = document.getElementById('search');
const nothing = document.getElementById('nothing');
const rows = Array.from(document.querySelectorAll('.tools li')).map(item => {
  const link = item.querySelector('a');
  const title = link.querySelector('strong').firstChild.textContent.toLowerCase();
  const text = [title, link.lastElementChild.textContent, item.dataset.words].join(' ').toLowerCase();
  return {item, link, title, words: text.split(/[\s,]+/)};
});

function fits(row, asked) {
  return asked.every(part => row.words.some(word => word.startsWith(part)));
}

function shown() {
  return rows.filter(row => !row.item.hidden);
}

function best() {
  const asked = field.value.trim().toLowerCase();
  const found = shown();
  return found.find(row => row.title.startsWith(asked)) || found[0];
}

function search() {
  // small words say nothing, like in "black out a name"
  const asked = field.value.toLowerCase().split(/[\s,]+/)
    .filter(word => word && !/^(an?|the|my|to|in|of|from|with|pdfs?|files?)$/.test(word));
  rows.forEach(row => {
    row.item.hidden = !fits(row, asked);
    row.item.classList.remove('first');
  });
  document.querySelectorAll('.groups section').forEach(section => {
    section.hidden = !section.querySelector('li:not([hidden])');
  });
  const number = shown().length;
  const searching = asked.length > 0;
  document.getElementById('found').textContent = searching ? countText(number, 'tool') : '';
  nothing.hidden = number > 0;
  nothing.textContent = `There is no tool for "${field.value.trim()}". Try one short word, like cut or photo.`;
  if (searching && number) {
    best().item.classList.add('first');
  }
}

document.getElementById('finder').hidden = false;
field.addEventListener('input', search);
field.addEventListener('keydown', event => {
  if (event.key === 'Enter' && field.value.trim() && shown().length) {
    best().link.click();
  } else if (event.key === 'ArrowDown' && shown().length) {
    event.preventDefault();
    shown()[0].link.focus();
  } else if (event.key === 'Escape') {
    field.value = '';
    search();
  }
});
document.addEventListener('keydown', event => {
  if (event.key === '/' && !event.target.closest('input, textarea, select')) {
    event.preventDefault();
    field.focus();
    field.select();
  }
});
// the browser keeps the text after going back
search();
