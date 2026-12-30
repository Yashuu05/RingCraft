# RingCraft Design System

Built directly from the approved RingCraft landing page palette, typography, and motion language.  
**CSS Entry Points:** [tokens.css](../src/styles/tokens.css), [design-system.css](../src/styles/design-system.css)  
**React Barrel Export:** [index.ts](../src/design-system/index.ts)

---

## 1. Tokens

- **Colors (`tokens.css`):** `--paper` (`#ffffff`), `--mist` (`#f1f6fc`), `--mist-2` (`#e3ecf8`), `--ink` (`#0f2250`), `--ink-2` (`#435781`), `--cobalt` (`#1e3a8a`), `--azure` (`#1b7bb8`), `--cyan` (`#00c8f0`), and semantic status pairs (`--ok`/`--ok-bg`, `--ask`/`--ask-bg`, `--stop`/`--stop-bg`, `--info-bg`).
- **Typography Scale:** `--text-xs` (`12px`) through `--text-4xl` (`clamp(3rem, 7.4vw, 6.3rem)`), using `Bricolage Grotesque` (`--font-display`), `Instrument Sans` (`--font-body`), `Noto Sans Devanagari` (`--font-hi`), and `--font-mono`.
- **Spacing & Layout:** 4px-based scale `--space-1` (`0.25rem`) to `--space-16` (`4rem`), `--radius-sm`..`--radius-pill`, `--shadow-sm`..`--shadow-lg`, and z-index layers (`--z-header`, `--z-dropdown`, `--z-modal`, `--z-toast`).
- **Reduced Motion:** All animations and transitions collapse to `0.001ms` under `@media (prefers-reduced-motion: reduce)` in [global.css](../src/styles/global.css).

---

## 2. Reusable Components (`src/design-system/`)

| Primitive | File | Key Features & Interaction Details |
| :--- | :--- | :--- |
| `Heading`, `Text`, `CodeText` | `Typography.tsx` | Semantic heading levels (`h1`–`h4`), `lead`/`muted`/`caption`/`eyebrow` text variants. |
| `Button`, `Spinner` | `Button.tsx` | `primary`, `ghost`, `subtle`, `danger`, `light`, `outline-light`; `sm`/`md`/`lg`; **button-to-progress** via `asyncState` (`idle` \| `loading` \| `success` \| `error`) and optional measurable `progress` (`0–100`). |
| `Input`, `Textarea`, `Select`, `Checkbox`, `Toggle` | `FormControls.tsx` | Accessible label/hint/error wiring (`aria-invalid`, `aria-describedby`); `Toggle` includes **toggle squash** animation on press. |
| `Card`, `CardHeader`, `CardBody`, `CardFooter`, `Panel` | `Card.tsx` | `default`, `mist`, `elevated`, `interactive` card surfaces. |
| `Badge` | `Badge.tsx` | `neutral`, `cobalt`, `info`, `ok`, `ask`, `stop` tones with optional `dot` and `pulse` indicator. |
| `Tabs` | `Tabs.tsx` | **Tab pill glide** using `ResizeObserver` + `offsetLeft`/`offsetWidth`, full `ArrowLeft`/`ArrowRight`/`Home`/`End` keyboard navigation. |
| `Modal`, `DropdownMenu` | `Overlay.tsx` | `Modal` traps focus restoration and closes on `Escape`/backdrop click; `DropdownMenu` is **origin-aware** and flips near viewport boundaries. |
| `ProgressBar`, `Skeleton`, `SkeletonRow`, `SkeletonCard`, `SkeletonHandoff` | `Skeleton.tsx` | Determinate or indeterminate `ProgressBar` (never fabricates percentages); `SkeletonHandoff` cross-fades cleanly from skeleton to content without layout shift. |
| `ToastProvider`, `useToast` | `Toast.tsx` | `info`, `ok`, `ask`, `stop` toast queue with `aria-live="polite"` and auto/manual dismiss. |
| `EmptyState`, `ErrorState` | `FeedbackState.tsx` | Structured empty and error feedback panels with optional `errorCode` badge and retry action. |

---

## 3. Usage Example

```tsx
import { Button, Card, CardBody, SkeletonCard, SkeletonHandoff, Tabs, Toggle } from '../design-system';

<SkeletonHandoff loading={isLoading} skeleton={<SkeletonCard />} minHeight="140px">
  <Card variant="elevated">
    <CardBody>
      <Tabs
        ariaLabel="View mode"
        value={tab}
        onChange={setTab}
        items={[
          { id: 'preview', label: 'Dry-Run' },
          { id: 'logs', label: 'Audit Log' },
        ]}
      />
      <Toggle checked={enOnly} onChange={setEnOnly} label="English only" />
      <Button asyncState={status} progress={uploadPct} onClick={handleRun}>
        Run Workflow
      </Button>
    </CardBody>
  </Card>
</SkeletonHandoff>;
```
