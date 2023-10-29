// "from_page" to "From page", when the schema has no better title
function nameOf(name, field) {
  const text = field.title && !/^[A-Z]\w* [A-Z]/.test(field.title) ? field.title : name.replace(/_/g, ' ');
  return text[0].toUpperCase() + text.slice(1);
}

function choices(field) {
  const parts = field.anyOf || [field];
  return parts.flatMap(part => part.enum || (part.const ? [part.const] : []));
}

function makeInput(field, value) {
  const values = choices(field);
  const input = document.createElement(values.length ? 'select' : 'input');
  values.forEach(text => input.append(new Option(text === '' ? 'as it is' : text, text)));
  if (!values.length && ['integer', 'number'].includes(field.type)) {
    input.type = 'number';
    input.step = field.type === 'integer' ? 1 : 'any';
    input.min = field.minimum ?? '';
    input.max = field.maximum ?? '';
  }
  input.value = value ?? field.default ?? values[0] ?? '';
  return input;
}

// draws one input for every option of a tool, from its json schema
export function drawFields(box, id, tool, values) {
  Object.entries(tool.fields).forEach(([name, field]) => {
    const row = document.createElement('div');
    const label = document.createElement('label');
    const input = makeInput(field, values[name]);
    row.className = 'field';
    input.id = label.htmlFor = `${id}-${name}`;
    input.dataset.option = name;
    input.required = tool.required.includes(name);
    label.textContent = nameOf(name, field);
    row.append(label, input);
    if (field.description) {
      const hint = document.createElement('p');
      hint.className = 'hint';
      hint.textContent = field.description;
      row.append(hint);
    }
    box.append(row);
  });
}

// only what is not the default, so a workflow stays short
export function readFields(box, tool) {
  const values = {};
  box.querySelectorAll('[data-option]').forEach(input => {
    const name = input.dataset.option;
    const standard = tool.fields[name].default;
    if (String(input.value) !== String(standard ?? '')) {
      values[name] = typeof standard === 'number' ? Number(input.value) : input.value;
    }
  });
  return values;
}
