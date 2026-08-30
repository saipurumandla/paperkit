const box = document.getElementById('suggest');
const wish = document.getElementById('wish');
const button = document.getElementById('suggest-steps');
const note = document.getElementById('suggest-note');

function say(text, bad = false) {
  note.textContent = text;
  note.classList.toggle('bad', bad);
}

async function askModel() {
  const body = new FormData();
  body.append('wish', wish.value);
  const answer = await fetch('/api/workflows/suggest', {method: 'POST', body});
  const data = await answer.json().catch(() => ({}));
  if (!answer.ok) {
    throw new Error(data.error || 'The server did not answer, try it again.');
  }
  return data;
}

// open puts the steps in the list on the page, where they can be changed
export function startSuggest(open) {
  button.addEventListener('click', async () => {
    if (!wish.value.trim()) {
      wish.focus();
      return;
    }
    button.disabled = true;
    say('Looking for the steps. It can take a minute.');
    try {
      const {steps, not_possible: missing, changed} = await askModel();
      if (steps.length) {
        open({steps});
      }
      const start = steps.length
        ? 'These are only a suggestion. Look at every step and press Run when it is right.'
        : 'No tool here can do this, the list did not change.';
      say([
        start,
        missing && `Not possible here: ${missing}`,
        ...changed.map(problem => `${problem}.`)
      ].filter(Boolean).join(' '), !steps.length);
    } catch (error) {
      say(error.message, true);
    }
    button.disabled = false;
  });

  fetch('/api/model').then(answer => answer.json()).then(({ready, problem}) => {
    box.hidden = false;
    if (!ready) {
      box.className = 'off';
      say(problem.replace('this tool needs', 'A model can suggest the steps. It needs') + '.');
    }
  }).catch(() => {});
}
