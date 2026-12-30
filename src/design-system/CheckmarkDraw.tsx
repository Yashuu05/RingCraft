export interface CheckmarkDrawProps {
  size?: number;
  label?: string;
  className?: string;
}

/**
 * Animated SVG checkmark drawn smoothly after confirmed operation success.
 * Respects prefers-reduced-motion via global CSS rules.
 */
export function CheckmarkDraw({
  size = 44,
  label = 'Confirmed',
  className = '',
}: CheckmarkDrawProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      role="img"
      aria-label={label}
      className={`ds-checkmark-draw ${className}`.trim()}
    >
      <circle
        className="ds-checkmark-circle"
        cx="24"
        cy="24"
        r="20"
        stroke="currentColor"
        strokeWidth="2.8"
      />
      <path
        className="ds-checkmark-path"
        d="M15 24.5 21.5 31 33.5 18"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
