const KEY = 'paperkit-jobs';

export function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || [];
  } catch (e) {
    return [];
  }
}

function save(jobs) {
  try {
    localStorage.setItem(KEY, JSON.stringify(jobs.slice(0, 8)));
  } catch (e) {
    // private window in safari cant save
  }
}

export function forget(id) {
  save(load().filter(job => job.id !== id));
}

export function remember(id, text) {
  save([{id, text}, ...load().filter(job => job.id !== id)]);
}
