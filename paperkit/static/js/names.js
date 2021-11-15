// an error with a text for the visitor
export class Problem extends Error {}

// same order as by_name on the server
export function byName(a, b) {
  const left = a.name.toLowerCase().split(/(\d+)/);
  const right = b.name.toLowerCase().split(/(\d+)/);
  for (let i = 0; i < Math.min(left.length, right.length); i++) {
    const x = i % 2 ? Number(left[i]) : left[i];
    const y = i % 2 ? Number(right[i]) : right[i];
    if (x !== y) {
      return x < y ? -1 : 1;
    }
  }
  return left.length - right.length;
}

export function errorText(file, error) {
  return file.name + (error.name === 'PasswordException'
    ? ' has a password, remove it first' : ' can not be read, maybe it is damaged');
}

export function countText(number, word) {
  return number + ' ' + word + (number === 1 ? '' : 's');
}

// same as safe_name on the server
export function safeName(name) {
  return name.normalize('NFKD').replace(/[^\x00-\x7f]/g, '').replace(/[\s/]+/g, '_')
    .replace(/[^\w.-]/g, '').replace(/^[._]+|[._]+$/g, '');
}
