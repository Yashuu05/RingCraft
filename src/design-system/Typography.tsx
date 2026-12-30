import type { HTMLAttributes, ReactNode } from 'react';

export type HeadingLevel = 'h1' | 'h2' | 'h3' | 'h4';

export interface HeadingProps extends HTMLAttributes<HTMLHeadingElement> {
  as?: HeadingLevel;
  size?: HeadingLevel;
  children: ReactNode;
}

export function Heading({
  as: Tag = 'h2',
  size,
  className = '',
  children,
  ...rest
}: HeadingProps) {
  const visual = size ?? Tag;
  return (
    <Tag className={`ds-heading ds-heading--${visual} ${className}`.trim()} {...rest}>
      {children}
    </Tag>
  );
}

export type TextVariant = 'body' | 'lead' | 'muted' | 'caption' | 'eyebrow';

export interface TextProps extends HTMLAttributes<HTMLParagraphElement> {
  as?: 'p' | 'span' | 'div';
  variant?: TextVariant;
  children: ReactNode;
}

export function Text({
  as: Tag = 'p',
  variant = 'body',
  className = '',
  children,
  ...rest
}: TextProps) {
  return (
    <Tag className={`ds-text--${variant} ${className}`.trim()} {...rest}>
      {children}
    </Tag>
  );
}

export function CodeText({
  className = '',
  children,
  ...rest
}: HTMLAttributes<HTMLElement>) {
  return (
    <code className={`ds-code ${className}`.trim()} {...rest}>
      {children}
    </code>
  );
}
