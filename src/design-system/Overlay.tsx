import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { CSSProperties, ReactNode } from 'react';
import { CloseIcon } from '../components/Icons';

export interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}

export function Modal({ open, onClose, title, children }: ModalProps) {
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const id = requestAnimationFrame(() => closeBtnRef.current?.focus());

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      cancelAnimationFrame(id);
      window.removeEventListener('keydown', onKeyDown);
      previousFocusRef.current?.focus();
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="ds-modal-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="ds-modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="ds-modal-head">
          <h3 className="ds-heading ds-heading--h4">{title}</h3>
          <button
            ref={closeBtnRef}
            type="button"
            className="ds-modal-close"
            aria-label="Close dialog"
            onClick={onClose}
          >
            <CloseIcon />
          </button>
        </div>
        <div className="ds-modal-body">{children}</div>
      </div>
    </div>
  );
}

export interface DropdownMenuItem {
  id: string;
  label: string;
  disabled?: boolean;
  onSelect: () => void;
}

export interface DropdownMenuProps {
  trigger: (props: {
    ref: React.RefObject<HTMLButtonElement>;
    onClick: () => void;
    'aria-expanded': boolean;
    'aria-haspopup': 'menu';
  }) => ReactNode;
  items: DropdownMenuItem[];
  ariaLabel: string;
}

interface MenuPosition {
  top: number;
  left: number;
  originX: string;
  originY: string;
}

export function DropdownMenu({ trigger, items, ariaLabel }: DropdownMenuProps) {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<MenuPosition>({
    top: 0,
    left: 0,
    originX: '0px',
    originY: 'top',
  });

  const updatePosition = useCallback(() => {
    const trig = triggerRef.current;
    const menu = menuRef.current;
    if (!trig || !menu) return;

    const tr = trig.getBoundingClientRect();
    const mr = menu.getBoundingClientRect();
    const pad = 8;

    const spaceBelow = window.innerHeight - tr.bottom;
    const openAbove = spaceBelow < mr.height + pad && tr.top > mr.height + pad;
    const top = openAbove ? tr.top - mr.height - 6 : tr.bottom + 6;

    let left = tr.left;
    if (left + mr.width > window.innerWidth - pad) {
      left = Math.max(pad, tr.right - mr.width);
    }

    const originX = `${Math.round(tr.left + tr.width / 2 - left)}px`;
    const originY = openAbove ? 'bottom' : 'top';

    setPos({ top, left, originX, originY });
  }, []);

  useLayoutEffect(() => {
    if (!open) return;
    updatePosition();
  }, [open, updatePosition]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    const onPointer = (e: PointerEvent) => {
      const target = e.target as Node;
      if (!menuRef.current?.contains(target) && !triggerRef.current?.contains(target)) {
        setOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener('resize', updatePosition);
    document.addEventListener('pointerdown', onPointer);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('resize', updatePosition);
      document.removeEventListener('pointerdown', onPointer);
    };
  }, [open, updatePosition]);

  return (
    <>
      {trigger({
        ref: triggerRef,
        onClick: () => setOpen((v) => !v),
        'aria-expanded': open,
        'aria-haspopup': 'menu',
      })}
      {open && (
        <div
          ref={menuRef}
          role="menu"
          aria-label={ariaLabel}
          className="ds-dropdown"
          style={
            {
              top: `${pos.top}px`,
              left: `${pos.left}px`,
              '--menu-origin-x': pos.originX,
              '--menu-origin-y': pos.originY,
            } as CSSProperties
          }
        >
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              role="menuitem"
              disabled={item.disabled}
              className="ds-dropdown-item"
              onClick={() => {
                item.onSelect();
                setOpen(false);
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
      )}
    </>
  );
}
