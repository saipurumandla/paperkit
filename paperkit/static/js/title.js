const files = document.getElementById('files');
const title = document.getElementById('title');
const language = document.getElementById('language');
let current = 0;

function tell(field, now, guess) {
  const hint = document.getElementById(field.id + '-now');
  hint.textContent = now ? `In the file now: ${now}`
    : guess ? 'Missing in the file. This is a guess, please read it.' : 'Missing in the file.';
  field.value = now ? '' : guess;
}

async function look() {
  const mine = ++current;
  if (!files.files.length) {
    return;
  }
  const data = new FormData();
  data.append('files', files.files[0]);
  const answer = await (await fetch('/title/look', {method: 'POST', body: data})).json();
  if (mine === current && !answer.error) {
    tell(title, answer.now.title, answer.guess.title);
    tell(language, answer.now.language, answer.guess.language);
  }
}

function start() {
  // the page count shows the error of a bad file
  look().catch(() => {});
}

files.addEventListener('change', start);
start();
