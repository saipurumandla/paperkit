const button = document.getElementById('copy');
const note = document.getElementById('copy-note');

button.addEventListener('click', async () => {
  const text = Array.from(document.querySelectorAll('.pairs pre'), page => page.textContent).join('\n\n');
  try {
    // the browser allows it only with https or on the same computer
    await navigator.clipboard.writeText(text);
    note.textContent = 'All text is copied.';
  } catch (error) {
    note.textContent = 'This browser does not let me copy, use the download.';
  }
});
