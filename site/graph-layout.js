const margin = 12;
const lineHeight = 19;
const targetSize = 44;
const rowGap = 8;

export function wrapLabel(text, width, measure) {
  const lines = [];
  let line = "";
  for (const word of text.split(/\s+/u)) {
    const joined = line ? line + " " + word : word;
    if (measure(joined) <= width) {
      line = joined;
      continue;
    }
    if (line) lines.push(line);
    line = "";
    for (const letter of word) {
      if (line && measure(line + letter) > width) {
        lines.push(line);
        line = "";
      }
      line += letter;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function box(text, x, y, width, measure) {
  const lines = wrapLabel(text, width - 20, measure);
  return { x, y, width, height: Math.max(targetSize, lines.length * lineHeight + 14), lines };
}

function column(section, x, y, width, actionX, measure) {
  const captions = [];
  const items = [];
  function caption(text, type) {
    const lines = wrapLabel(text, width, (value) => measure(value, type));
    captions.push({ x, y, lines, type });
    y += lines.length * lineHeight + 8;
  }
  caption(section.title, "direction");
  if (!section.groups.length) caption("없습니다.", "group");
  for (const group of section.groups) {
    caption(group.label, "group");
    for (const entry of group.entries) {
      const node = box(entry.concept.name, x, y, width, (value) => measure(value, "node"));
      const middle = y + node.height / 2;
      items.push({ entry, node, action: { x: actionX, y: middle - targetSize / 2 }, middle });
      y += node.height + rowGap;
    }
  }
  return { captions, items, bottom: y };
}

function pin(center, index, count) {
  return center.y + 6 + (center.height - 12) * (index + 1) / (count + 1);
}

function shift(lane, distance) {
  for (const caption of lane.captions) caption.y += distance;
  for (const item of lane.items) {
    item.node.y += distance;
    item.action.y += distance;
    item.middle += distance;
  }
  lane.bottom += distance;
}

function desktop(concept, sections, width, measure) {
  // Evidence buttons sit on the outer edges so that the lines between concepts stay clear.
  const gap = Math.max(64, Math.round(width * .13));
  const centerWidth = Math.min(220, Math.round(width * .24));
  const actionSpace = targetSize + 5;
  const nodeWidth = Math.min(280, Math.floor((width - centerWidth - gap * 2 - margin * 2) / 2) - actionSpace);
  const centerX = Math.round((width - centerWidth) / 2);
  const leftX = centerX - gap - nodeWidth;
  const rightX = centerX + centerWidth + gap;
  const left = column(sections[0], leftX, margin, nodeWidth, leftX - actionSpace, measure);
  const right = column(sections[1], rightX, margin, nodeWidth, rightX + nodeWidth + 5, measure);
  const center = box(concept.name, centerX, margin, centerWidth, (value) => measure(value, "center"));
  const height = Math.max(left.bottom, right.bottom, center.height + margin * 2) + margin;
  for (const lane of [left, right]) shift(lane, Math.round((height - margin - lane.bottom) / 2));
  center.y = Math.round((height - center.height) / 2);
  const paths = [left, right].flatMap(({ items }, side) => items.map((item, index) => {
    const { node, middle } = item;
    const incoming = side === 0;
    const centralY = pin(center, index, items.length);
    const startX = incoming ? node.x + node.width : center.x + center.width;
    const endX = (incoming ? center.x : node.x) - 3;
    const startY = incoming ? middle : centralY;
    const endY = incoming ? centralY : middle;
    const controlX = (startX + endX) / 2;
    return { entry: item.entry, d: `M ${startX} ${startY} C ${controlX} ${startY}, ${controlX} ${endY}, ${endX} ${endY}` };
  }));
  return { first: left, second: right, center, paths, width, height };
}

function mobile(concept, sections, width, measure) {
  const entries = sections.map(({ groups }) => groups.reduce((count, group) => count + group.entries.length, 0));
  const trackGap = Math.min(4, 42 / Math.max(1, ...entries));
  const rail = margin + 8 + Math.ceil(Math.max(...entries) * trackGap);
  const nodeWidth = width - rail * 2 - targetSize - 4;
  const left = column(sections[0], rail, margin, nodeWidth, rail + nodeWidth + 4, measure);
  const center = box(concept.name, rail + 24, left.bottom + 12, nodeWidth, (value) => measure(value, "center"));
  const right = column(sections[1], rail + 48, center.y + center.height + 20, nodeWidth, rail, measure);
  const paths = [left, right].flatMap(({ items }, side) => items.map((item, index) => {
    const { node, middle } = item;
    const centralY = pin(center, index, items.length);
    if (side === 0) {
      const track = rail - 6 - (items.length - index) * trackGap;
      return { entry: item.entry, d: `M ${node.x} ${middle} H ${track} V ${centralY} H ${center.x - 3}` };
    }
    const track = width - rail + 6 + (index + 1) * trackGap;
    return { entry: item.entry, d: `M ${center.x + center.width} ${centralY} H ${track} V ${middle} H ${node.x + node.width + 3}` };
  }));
  return { first: left, second: right, center, paths, width, height: right.bottom + margin };
}

export function layoutGraph(concept, sections, width, compact, measure) {
  return compact ? mobile(concept, sections, width, measure) : desktop(concept, sections, width, measure);
}
