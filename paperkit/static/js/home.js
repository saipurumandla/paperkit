import {linkTo, loadAll} from './saved.js';

const line = document.getElementById('saved');
loadAll().forEach((workflow, i) => {
  const link = document.createElement('a');
  link.href = linkTo(workflow);
  link.textContent = workflow.name;
  line.append(i ? ', ' : '', link);
  line.hidden = false;
});
