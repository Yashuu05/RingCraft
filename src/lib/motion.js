// Small motion helpers kept in plain JavaScript so they can be reused anywhere.

/** Keep a number between min and max. */
export const clamp = (value, min = 0, max = 1) => Math.min(max, Math.max(min, value));

/** Linear blend between a and b. */
export const lerp = (a, b, t) => a + (b - a) * t;

/**
 * Progress of an element drifting through the viewport.
 * 0 when its top edge enters at the bottom, 1 when its bottom edge leaves at the top.
 * @param {number} top      element top relative to the viewport
 * @param {number} height   element height
 * @param {number} viewport viewport height
 */
export function passProgress(top, height, viewport) {
  return clamp((viewport - top) / (viewport + height));
}

/**
 * Progress through a tall section that holds a sticky child.
 * @param {number} top
 * @param {number} height
 * @param {number} viewport
 */
export function stickyProgress(top, height, viewport) {
  const run = Math.max(1, height - viewport);
  return clamp(-top / run);
}

// Each ring is a circle hinged on its own axis. Scrolling twists them against each other.
const RINGS = [
  { y: 0, z: 0, spin: 70 },
  { y: 62, z: 0, spin: -90 },
  { y: 124, z: 0, spin: 55 },
  { y: 28, z: 90, spin: -45 },
];

/**
 * CSS transform for ring number `index`.
 * @param {number} index  ring number, 0 to 3
 * @param {number} scroll eased scroll progress, 0 to 1
 */
export function ringTransform(index, scroll) {
  const ring = RINGS[index % RINGS.length];
  return `rotateZ(${ring.z}deg) rotateY(${(ring.y + ring.spin * scroll).toFixed(2)}deg)`;
}

/**
 * CSS transform for the whole ring cluster.
 * @param {number} scroll  eased scroll progress, 0 to 1
 * @param {number} pointerX -1 to 1 across the window
 * @param {number} pointerY -1 to 1 down the window
 */
export function worldTransform(scroll, pointerX, pointerY) {
  const tiltX = -16 - pointerY * 9 + scroll * 24;
  const turnY = pointerX * 14 + scroll * 70 - 12;
  return `rotateX(${tiltX.toFixed(2)}deg) rotateY(${turnY.toFixed(2)}deg)`;
}

export const RING_COUNT = RINGS.length;
