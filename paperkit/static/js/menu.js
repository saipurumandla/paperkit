const menu = document.getElementById('menu');
const files = document.querySelector('.files');
let inside = 0;

document.addEventListener('click', event => {
  if (menu.open && !menu.contains(event.target)) {
    menu.open = false;
  }
});
menu.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.open) {
    menu.open = false;
    menu.querySelector('summary').focus();
  }
});

if (files) {
  // dragleave comes for the text inside too, so count them
  files.addEventListener('dragenter', () => files.classList.toggle('over', ++inside > 0));
  files.addEventListener('dragleave', () => files.classList.toggle('over', --inside > 0));
  files.addEventListener('drop', () => {
    inside = 0;
    files.classList.remove('over');
  });
}
