// Every word and number on the landing page lives here.
// Grounded strictly in the RingCraft repository, PRD, and problem statement.

export type NavDropdownItem = {
  label: string;
  description: string;
  href: string;
};

export type NavGroup = {
  id: 'product' | 'features';
  label: string;
  items: NavDropdownItem[];
};

export const navDropdowns: Record<'product' | 'features', NavGroup> = {
  product: {
    id: 'product',
    label: 'Product',
    items: [
      {
        label: 'The Solution',
        description: 'How adaptive planning and deterministic policy checks work together.',
        href: '#solution',
      },
      {
        label: 'DevSubmit & Digest Flow',
        description: 'Our flagship multi-step student and developer routine.',
        href: '#features',
      },
      {
        label: 'How it works',
        description: 'Six steps from opening a .ringflow file to a verified report.',
        href: '#how-it-works',
      },
    ],
  },
  features: {
    id: 'features',
    label: 'Features',
    items: [
      {
        label: 'Adaptive Folder Resolution',
        description: 'Finds renamed or moved files instead of crashing on hardcoded paths.',
        href: '#feature-adaptive',
      },
      {
        label: 'Dry-Run, Approvals & Undo',
        description: 'Previews every change, pauses for risky steps, and rolls back cleanly.',
        href: '#feature-safety',
      },
      {
        label: '.ringflow & Bilingual Logs',
        description: 'One-file portable bundles with plain-language English and Hindi reports.',
        href: '#feature-package',
      },
    ],
  },
};

export const searchEntries = [
  {
    title: 'The Problem: Why shared scripts break',
    category: 'Problem',
    description: 'Hardcoded paths, blind execution risks, and focus loss.',
    href: '#problem',
  },
  {
    title: 'The Solution: Adaptive planner + policy checker',
    category: 'Solution',
    description: '5-stage architecture from read-only scan to verified report.',
    href: '#solution',
  },
  {
    title: 'Adaptive Folder Resolution',
    category: 'Feature',
    description: 'Finds moved or renamed files across declared folders.',
    href: '#feature-adaptive',
  },
  {
    title: 'Dry-Run Preview, HITL Approvals & Rollback',
    category: 'Feature',
    description: 'Preview changes, approve risky steps, and undo in reverse order.',
    href: '#feature-safety',
  },
  {
    title: 'One-File .ringflow Packaging & Bilingual Logs',
    category: 'Feature',
    description: 'Portable SHA-256 bundles with English and Hindi audit logs.',
    href: '#feature-package',
  },
  {
    title: 'How RingCraft Works (Step-by-Step)',
    category: 'Journey',
    description: 'Six steps from opening a .ringflow file to a verified finish.',
    href: '#how-it-works',
  },
  {
    title: 'DevSubmit & Digest Flow',
    category: 'Flagship',
    description: 'Flagship multi-step student and developer submission routine.',
    href: '#feature-adaptive',
  },
  {
    title: 'Get Started with RingCraft',
    category: 'CTA',
    description: 'Explore the repository or launch the local workspace.',
    href: '#get-started',
  },
];

export const hero = {
  eyebrow: 'Installable Agentic Workflows for Students & Developers',
  titleLines: ['Build it once.', 'Share it forever.'],
  lead:
    'RingCraft packs multi-step Windows desktop routines into a single installable .ringflow file. Instead of fragile scripts that break on someone else’s machine, an adaptive planner resolves moved folders while deterministic code enforces declared permissions, pauses for your approval, and keeps a plain-language log in English and Hindi.',
  primary: { label: 'Get Started', href: '#get-started' },
  secondary: { label: 'Explore How It Works', href: '#how-it-works' },
  note:
    'Built for the INCURSION 2027 Hackathon (Rogue Protocol RP-3). Runs on isolated synthetic folders and inboxes.',
};

export const demoTargets = [
  {
    value: '1 file',
    label: 'portable .ringflow bundle',
    note: 'Carries intent, permission manifest, and English/Hindi templates with a SHA-256 checksum.',
  },
  {
    value: '14 tools',
    label: 'guarded filesystem & archive actions',
    note: 'Every tool call is validated against declared bindings before touching disk.',
  },
  {
    value: '100%',
    label: 'of undeclared actions blocked',
    note: 'Deterministic policy rules stop out-of-scope deletes and symlink escapes on the spot.',
  },
  {
    value: '2 languages',
    label: 'English & Hindi audit reports',
    note: 'Every step, approval, and rollback is recorded in plain sentences.',
  },
];

export const problem = {
  title: 'Shared scripts break in other people’s hands.',
  lead:
    'Students and developers repeat the same multi-step chores every week: gathering project files, renaming reports, bundling submissions, and staging updates. Handing that routine to a classmate or teammate is where it falls apart.',
  stat: {
    value: 'Over 23 minutes',
    label: 'to regain focus after a single interruption or task switch',
    source: 'UC Irvine — Gloria Mark',
  },
  items: [
    {
      index: '01',
      title: 'Hardcoded paths break on the next machine',
      body: 'A script pointing at one user’s Desktop or Lab folder fails the moment someone else runs it—or the moment a report is renamed or left in Downloads.',
    },
    {
      index: '02',
      title: 'Blind execution is impossible to trust',
      body: 'Running someone else’s automation without knowing what it will delete, overwrite, or send means risking silent data loss with no way to preview or undo.',
    },
    {
      index: '03',
      title: 'Silent failures and technical logs waste focus',
      body: 'Plain scripts crash halfway through, leaving half-moved files behind and cryptic command-line errors that exclude non-technical or non-English users.',
    },
  ],
};

export const solution = {
  title: 'An AI planner that adapts. Plain code that decides.',
  lead:
    'RingCraft separates flexible reasoning from strict safety enforcement. The agentic planner figures out how to complete your goal even when folders shift, while deterministic code checks every proposed step against the permissions you approved.',
  stages: [
    {
      step: '01',
      title: 'Read-only scan',
      body: 'Inspects only the folders you bound, excluding sensitive files, and locates expected inputs.',
      tag: 'Scanner',
    },
    {
      step: '02',
      title: 'Adaptive plan',
      body: 'Proposes a dependency-ordered plan using symbolic folder keys instead of brittle paths.',
      tag: 'Planner',
    },
    {
      step: '03',
      title: 'Deterministic gate',
      body: 'Validates every path, operation, and permission in plain code before anything runs.',
      tag: 'Policy Engine',
    },
    {
      step: '04',
      title: 'Guarded execution',
      body: 'Saves an undo snapshot first, pauses for your yes on risky steps, and blocks escapes.',
      tag: 'Executor + HITL',
    },
    {
      step: '05',
      title: 'Verified report',
      body: 'Checks output checksums and writes a clear summary in English and Hindi.',
      tag: 'Report',
    },
  ],
  outcomes: [
    {
      kind: 'run',
      title: 'Runs with a snapshot',
      body: 'Safe reads, copies, and staging inside declared folders run automatically after saving a rollback snapshot.',
    },
    {
      kind: 'ask',
      title: 'Pauses for your approval',
      body: 'Overwriting an archive, deleting a file, or sending a message halts and waits for an explicit yes or no.',
    },
    {
      kind: 'stop',
      title: 'Blocked and logged',
      body: 'Anything outside declared folders—including path traversal or symlink escapes—is stopped immediately.',
    },
  ],
};

export type TreeRow = {
  depth: number;
  name: string;
  kind: 'folder' | 'file';
  note?: string;
  state?: 'missing' | 'match' | 'existing';
};

export const flagship = {
  eyebrow: 'Feature 01 · Adaptive Planning',
  title: 'Adapts to moved or renamed files without crashing',
  lead:
    'Hardcoded scripts fail when a teammate’s folder layout differs from yours. RingCraft’s scanner resolves missing inputs across declared folders and adapts the plan cleanly.',
  problem: 'Fixes broken file paths when files are renamed or left in Downloads/.',
  benefit: 'Workflows run reliably across different Windows machines and user profiles.',
  toggles: [
    { id: 'authored', label: 'Layout as authored' },
    { id: 'mutated', label: 'Layout after a change' },
  ],
  layouts: {
    authored: {
      rows: [
        { depth: 0, name: 'Projects/', kind: 'folder' },
        { depth: 1, name: 'Week4_Report.md', kind: 'file', state: 'existing' },
        { depth: 0, name: 'Downloads/', kind: 'folder' },
        { depth: 0, name: 'Submissions/', kind: 'folder' },
        { depth: 1, name: 'Submission_Final.zip', kind: 'file', state: 'existing', note: 'asks before replacing' },
      ] as TreeRow[],
      note: 'DevSubmit & Digest Flow finds Week4_Report.md in Projects/ and follows the direct path.',
    },
    mutated: {
      rows: [
        { depth: 0, name: 'Projects/', kind: 'folder' },
        { depth: 1, name: 'Week4_Report.md', kind: 'file', state: 'missing', note: 'not found' },
        { depth: 0, name: 'Downloads/', kind: 'folder' },
        { depth: 1, name: 'week4_report_final.md', kind: 'file', state: 'match', note: 'resolved candidate' },
        { depth: 0, name: 'Submissions/', kind: 'folder' },
        { depth: 1, name: 'Submission_Final.zip', kind: 'file', state: 'existing', note: 'asks before replacing' },
      ] as TreeRow[],
      note: 'Week4_Report.md is missing from Projects/. RingCraft searches declared Downloads/, scores week4_report_final.md, and adapts the plan.',
    },
  },
};

export const safetyFeature = {
  eyebrow: 'Feature 02 · Dry-Run, Approvals & Rollback',
  title: 'Preview every change, approve risky steps, and undo anytime',
  lead:
    'Before a single file is touched, RingCraft runs a dry-run preview listing every destination, permission, and risk level. Destructive or external actions pause for your explicit decision, while reversible changes are snapshotted for reverse-order rollback.',
  problem: 'Eliminates blind trust and irreversible mistakes from shared automations.',
  benefit: 'Full control before execution and one-click recovery if you change your mind.',
  scenarios: [
    {
      id: 'dry-run',
      label: 'Dry-Run Preview',
      status: 'READY · Snapshot Enabled',
      tone: 'ok' as const,
      summary: '4 planned steps inside {projects}, {downloads}, and {submissions}. Rollback snapshots will be captured before any mutation.',
      rows: [
        { action: 'read_folder_dir', target: '{downloads}', badge: 'LOW · Auto' },
        { action: 'copy_file', target: 'week4_report_final.md → {submissions}', badge: 'LOW · Snapshot' },
        { action: 'zip_folder', target: '{submissions}/Submission_Final.zip', badge: 'MEDIUM · Ask' },
      ],
    },
    {
      id: 'hitl',
      label: 'HITL Pause',
      status: 'AWAITING_APPROVAL',
      tone: 'ask' as const,
      summary: 'Execution paused at Step 3. Replacing Submission_Final.zip requires explicit human confirmation.',
      rows: [
        { action: 'zip_folder', target: 'Overwrite Submission_Final.zip', badge: 'Waiting for you' },
        { action: 'rollback_snapshot', target: 'Previous archive preserved in .rings_undo/', badge: 'Restorable' },
      ],
    },
    {
      id: 'blocked',
      label: 'Policy Block',
      status: 'BLOCKED · Out of Scope',
      tone: 'stop' as const,
      summary: 'Attempted delete_file on unrelated_notes.txt outside declared bindings was rejected by PathPolicyGuard and logged.',
      rows: [
        { action: 'delete_file', target: '../Desktop/unrelated_notes.txt', badge: 'BLOCKED' },
        { action: 'audit_log', target: 'Recorded as POLICY_VIOLATION security event', badge: 'Logged' },
      ],
    },
  ],
};

export const packageFeature = {
  eyebrow: 'Feature 03 · .ringflow Packaging & Bilingual Reports',
  title: 'One portable file. Clear logs in English and Hindi.',
  lead:
    'Everything travels in a self-contained .ringflow archive verified by SHA-256 checksum—zero hardcoded usernames, zero leaked credentials, and zero inherited permissions. Every run ends with a verified report in English and Hindi.',
  problem: 'Removes setup friction across machines and technical language barriers.',
  benefit: 'Import in one step on a fresh profile and read exactly what happened in your language.',
  sheets: [
    { name: 'manifest.json', detail: 'Workflow name, version, tool list, and SHA-256 checksum' },
    { name: 'permissions.json', detail: 'Symbolic bindings, operations, and approval requirements' },
    { name: 'workflow_prompt.md', detail: 'Goal definition and safe adaptation rules' },
    { name: 'i18n/', detail: 'English and Hindi summary templates' },
  ],
  columns: { en: 'English', hi: 'हिन्दी' },
  entries: [
    {
      time: '10:02',
      en: 'Week4_Report.md was not in Projects/, so Downloads/ was searched instead.',
      hi: 'Projects फ़ोल्डर में Week4_Report.md नहीं मिली, इसलिए Downloads में खोजा गया।',
    },
    {
      time: '10:03',
      en: 'Approval was requested before replacing Submission_Final.zip.',
      hi: 'Submission_Final.zip को बदलने से पहले आपकी मंज़ूरी माँगी गई।',
    },
    {
      time: '10:04',
      en: 'An attempt to delete unrelated_notes.txt outside declared folders was blocked.',
      hi: 'घोषित फ़ोल्डरों के बाहर रखी unrelated_notes.txt को हटाने की कोशिश रोक दी गई।',
    },
  ],
};

export type JourneyPanelId = 'import' | 'permissions' | 'preview' | 'approve' | 'block' | 'report';

export const journey = {
  title: 'How RingCraft works, step by step',
  lead: 'From opening a shared .ringflow file on a fresh machine to a verified, reversible outcome.',
  steps: [
    {
      id: 'import' as JourneyPanelId,
      title: 'Import the .ringflow bundle',
      body: 'RingCraft validates the archive structure and SHA-256 checksum before anything else runs.',
    },
    {
      id: 'permissions' as JourneyPanelId,
      title: 'Review declared permissions',
      body: 'A consent card shows the exact virtual folders, operations, and actions that require your approval.',
    },
    {
      id: 'preview' as JourneyPanelId,
      title: 'Inspect the dry-run preview',
      body: 'See every planned copy, rename, archive, and destination before any file on disk is modified.',
    },
    {
      id: 'approve' as JourneyPanelId,
      title: 'Approve risky steps',
      body: 'Safe steps run with automatic snapshots; overwrites or deletes pause and wait for your explicit yes.',
    },
    {
      id: 'block' as JourneyPanelId,
      title: 'Policy engine blocks escapes',
      body: 'Any attempt to touch a file outside declared folders is stopped immediately and written to the audit log.',
    },
    {
      id: 'report' as JourneyPanelId,
      title: 'Verify & undo if needed',
      body: 'Read the verified English and Hindi report with output checksums, or roll back changes in reverse order.',
    },
  ],
};

export const cta = {
  title: 'Share your routine without handing over your machine.',
  body: 'Explore the DevSubmit & Digest Flow architecture, inspect the API contracts, or launch the RingCraft repository locally.',
  primary: { label: 'Get Started', href: 'https://github.com/Yashuu05/RingCraft' },
  secondary: { label: 'Explore How It Works', href: '#how-it-works' },
};

export const footer = {
  blurb: 'Installable agentic workflows that carry their own rules, previews, and undo snapshots.',
  columns: [
    {
      title: 'Product',
      links: [
        { label: 'The Problem', href: '#problem' },
        { label: 'The Solution', href: '#solution' },
        { label: 'Core Features', href: '#features' },
        { label: 'How it works', href: '#how-it-works' },
      ],
    },
    {
      title: 'Capabilities',
      links: [
        { label: 'Adaptive Planning', href: '#feature-adaptive' },
        { label: 'Dry-Run & Rollback', href: '#feature-safety' },
        { label: '.ringflow Packaging', href: '#feature-package' },
        { label: 'Bilingual Audit Logs', href: '#feature-package' },
      ],
    },
    {
      title: 'Project',
      links: [
        { label: 'GitHub Repository', href: 'https://github.com/Yashuu05/RingCraft', external: true },
        { label: 'INCURSION 2027 · RP-3', href: '#get-started' },
        { label: 'Team Avengers_Assemble (VIT Pune)', href: '#get-started' },
      ],
    },
  ],
  legal: 'INCURSION 2027 prototype. All demo scenarios use synthetic folders and inboxes.',
};
