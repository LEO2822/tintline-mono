// Opaque ranges follow native edits. Reuse matching ranges so a keystroke
// usually changes only one or two, even when later offsets have moved.
export function liveColors(field, toggle) {
  if (!field.createValueRange || !globalThis.Highlight || !globalThis.CSS?.highlights) return;
  const groups = new Map();
  toggle.parentElement.hidden = false;
  function paint(tokens = []) {
    const next = new Map();
    for (const token of tokens) next.set(token[0], token);
    for (const [role, group] of groups) {
      for (const range of group) {
        const token = next.get(range.startOffset);
        if (token && token[1] === range.endOffset && token[2] === role) next.delete(token[0]);
        else {
          group.delete(range);
          range.disconnect();
        }
      }
      if (!group.size) {
        CSS.highlights.delete(`tl-${role}`);
        groups.delete(role);
      }
    }
    for (const [start, end, role] of next.values()) {
      let group = groups.get(role);
      if (!group) {
        group = new Highlight();
        groups.set(role, group);
        CSS.highlights.set(`tl-${role}`, group);
      }
      group.add(field.createValueRange(start, end));
    }
  }
  return (tokens) => {
    try {
      paint(tokens ?? []);
    } catch {
      // A partial browser implementation must never block typing or Preview.
      toggle.checked = false;
      toggle.parentElement.hidden = true;
      for (const [role, group] of groups) {
        CSS.highlights.delete(`tl-${role}`);
        for (const range of group) range.disconnect?.();
      }
      groups.clear();
    }
  };
}
