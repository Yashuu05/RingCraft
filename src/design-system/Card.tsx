import type { HTMLAttributes, ReactNode } from 'react';

export type CardVariant = 'default' | 'mist' | 'elevated' | 'interactive';

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  children: ReactNode;
}

export function Card({
  variant = 'default',
  className = '',
  children,
  ...rest
}: CardProps) {
  const variantClass = variant === 'default' ? '' : `ds-card--${variant}`;
  return (
    <div className={`ds-card ${variantClass} ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export function CardHeader({
  className = '',
  children,
  ...rest
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`ds-card-header ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export function CardBody({
  className = '',
  children,
  ...rest
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`ds-card-body ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export function CardFooter({
  className = '',
  children,
  ...rest
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`ds-card-footer ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export function Panel({
  className = '',
  children,
  ...rest
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`ds-card ds-card--mist ds-card-body ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}
