import {Problem} from './names.js';

// "1,4-6" to [1, 4, 5, 6], same rules as parse_pages on the server
export function parsePages(text, most) {
  const numbers = [];
  text.split(',').forEach(part => {
    const match = part.trim().match(/^(\d+)(?:\s*-\s*(\d+))?$/);
    const end = match && Math.min(most, Number(match[2] || match[1]));
    for (let number = match ? Number(match[1]) : 1; number <= end; number++) {
      numbers.push(number);
    }
  });
  return numbers;
}

// same as above but a mistake is an error, for tools without the server
export function readPages(text, total) {
  text.split(',').map(part => part.trim()).forEach(part => {
    const match = part.match(/^(\d+)(?:\s*-\s*(\d+))?$/);
    if (!match) {
      throw new Problem(`can not read pages "${text}", use for example 1,4-6`);
    }
    const first = Number(match[1]);
    const last = Number(match[2] || match[1]);
    if (first > last) {
      throw new Problem(`"${part}" is backwards`);
    }
    if (first < 1 || last > total) {
      throw new Problem(`no page ${part}, the file has ${total}`);
    }
  });
  return parsePages(text, total);
}

export function writePages(numbers) {
  const parts = [];
  for (let i = 0; i < numbers.length; i++) {
    const start = numbers[i];
    while (numbers[i + 1] === numbers[i] + 1) {
      i++;
    }
    parts.push(start === numbers[i] ? start : start + '-' + numbers[i]);
  }
  return parts.join(',');
}
