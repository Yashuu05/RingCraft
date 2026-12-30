import { useTheme } from '../context/ThemeContext';
import mark from '../assets/ringcraft-mark.png';
import wordmarkLight from '../assets/ringcraft-wordmark.png';
import wordmarkDark from '../assets/ringcraft-wordmark-dark.png';
import fullLight from '../assets/ringcraft-logo.png';
import fullDark from '../assets/ringcraft-logo-dark.png';

export interface BrandLogoProps {
  variant?: 'lockup' | 'full';
  markSize?: number;
  wordWidth?: number;
  wordHeight?: number;
  fullWidth?: number;
  fullHeight?: number;
  hideWordmark?: boolean;
  lazy?: boolean;
}

export default function BrandLogo({
  variant = 'lockup',
  markSize = 40,
  wordWidth = 118,
  wordHeight = 26,
  fullWidth = 190,
  fullHeight = 54,
  hideWordmark = false,
  lazy = false,
}: BrandLogoProps) {
  const { theme } = useTheme();
  const isDark = theme === 'dark';

  if (variant === 'full') {
    return (
      <img
        src={isDark ? fullDark : fullLight}
        alt="RingCraft, installable agentic workflows"
        width={fullWidth}
        height={fullHeight}
        loading={lazy ? 'lazy' : undefined}
        style={{ background: 'transparent' }}
      />
    );
  }

  return (
    <>
      <img
        className="brand-mark"
        src={mark}
        alt=""
        width={markSize}
        height={markSize}
        style={{ background: 'transparent' }}
      />
      {!hideWordmark && (
        <img
          className="brand-word"
          src={isDark ? wordmarkDark : wordmarkLight}
          alt="RingCraft"
          width={wordWidth}
          height={wordHeight}
          style={{ background: 'transparent' }}
        />
      )}
    </>
  );
}
