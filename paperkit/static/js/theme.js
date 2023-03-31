const sheet = document.getElementById('dark');
const button = document.getElementById('theme');
const system = matchMedia('(prefers-color-scheme: dark)');

function isDark() {
  return matchMedia(sheet.media).matches;
}

function show() {
  button.setAttribute('aria-pressed', isDark());
}

button.hidden = false;
button.addEventListener('click', () => {
  const dark = !isDark();
  sheet.media = dark ? 'all' : 'not all';
  try {
    // same as the system, so follow it again
    if (dark === system.matches) {
      localStorage.removeItem('theme');
    } else {
      localStorage.setItem('theme', sheet.media);
    }
  } catch (error) {
    console.warn('the theme is not saved', error);
  }
  if (dark === system.matches) {
    sheet.media = system.media;
  }
  show();
});
system.addEventListener('change', show);
show();
