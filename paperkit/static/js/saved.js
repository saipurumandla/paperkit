const KEY = 'paperkit-workflows';

// everything is checked here, a shared workflow can come from anybody
export function checkWorkflow(data, tools) {
  if (!data || !Array.isArray(data.steps) || !data.steps.length || data.steps.length > 12) {
    throw new Error('This is not a workflow.');
  }
  const steps = data.steps.map(step => {
    const name = String(step && step.tool).replace(/-/g, '_');
    const tool = tools.get(name);
    if (!tool) {
      throw new Error(`This workflow has a tool that is not here: ${name.slice(0, 40)}`);
    }
    const options = {};
    Object.entries(step.options || {}).forEach(([option, value]) => {
      if (!Object.hasOwn(tool.fields, option) || !['string', 'number', 'boolean'].includes(typeof value)) {
        throw new Error(`${tool.title} has a wrong option: ${option.slice(0, 40)}`);
      }
      options[option] = value;
    });
    return {tool: name, options};
  });
  return {name: typeof data.name === 'string' ? data.name.slice(0, 60) : '', steps};
}

export function loadAll() {
  try {
    const all = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(all) ? all : [];
  } catch (error) {
    return [];
  }
}

export function saveAll(workflows) {
  localStorage.setItem(KEY, JSON.stringify(workflows));
}

// after the # it is not sent to the server
export function linkTo(workflow) {
  return `${location.origin}/workflow#${encodeURIComponent(JSON.stringify(workflow))}`;
}
