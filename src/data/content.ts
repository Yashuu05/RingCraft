// Every word and number on the page lives here.
// Facts come from PRD.md. Anything marked "sample" is mock data for the prototype.

export const navLinks = [
  { label: 'Problem', href: '#problem' },
  { label: 'Journey', href: '#journey' },
  { label: 'Safety', href: '#safety' },
  { label: 'Package', href: '#package' },
  { label: 'Languages', href: '#languages' },
  { label: 'Flagship', href: '#flagship' },
  { label: 'Roadmap', href: '#roadmap' },
];

export const hero = {
  titleLines: ['Build it once.', 'Share it forever.'],
  lead:
    'RingCraft folds a multi-step desktop routine into one installable file. It tells you what it will touch, asks before anything risky, and keeps a log you can read in your own language.',
  primary: { label: 'Walk through the journey', href: '#journey' },
  secondary: { label: 'See what it can touch', href: '#safety' },
  note:
    'A prototype for the Agentic AI track of the INCURSION 24-Hour Hackathon 2027. Every folder and inbox shown here is synthetic.',
};

export const demoTargets = [
  {
    value: '≥ 75%',
    label: 'less time than doing it by hand',
    note: 'About 12 to 15 minutes by hand against under 2 minutes with the workflow.',
  },
  {
    value: '1 step',
    label: 'to import on a fresh profile',
    note: 'Target: under 30 seconds.',
  },
  {
    value: '100%',
    label: 'of undeclared or unsafe actions blocked',
    note: 'Tested by trying to delete a file outside the declared folders.',
  },
  {
    value: '100%',
    label: 'of moved, renamed or overwritten files restored',
    note: 'Checked with an undo run on synthetic files.',
  },
];

export const problem = {
  title: 'Shared scripts break in other people’s hands.',
  lead:
    'Students and developers repeat the same chores across folders, apps and inboxes: gathering project files, tidying filenames, formatting reports, sending the weekly email. Handing that routine to a friend is where it falls apart.',
  stat: { value: 'over 23 minutes', label: 'to regain focus after a single switch between tasks', source: 'UC Irvine, Gloria Mark' },
  items: [
    {
      title: 'It breaks on the next machine',
      body: 'A script that points at C:\\Users\\Alex\\Desktop\\Lab3 stops working the moment someone else runs it, or the moment a folder is renamed.',
    },
    {
      title: 'It is hard to trust',
      body: 'Running a stranger’s script on your own computer can mean silent data loss, an email nobody meant to send, or a file gone for good.',
    },
    {
      title: 'It fails without a word',
      body: 'Plain scripts stop halfway and leave a mess behind, with no readable account of what happened and no way back.',
    },
    {
      title: 'It speaks only to experts',
      body: 'Technical logs and command-line errors push away people who are not native English speakers or not technical at all.',
    },
  ],
  bridge:
    'RingCraft keeps the intent and the safety rules inside the file, and finds the machine-specific details when it runs.',
};

export type JourneyPanelId = 'import' | 'permissions' | 'preview' | 'approve' | 'block' | 'report';

export const journey = {
  title: 'From a shared file to a finished task',
  lead: 'This is what a classmate on a different Windows PC sees, from the first click to the final report.',
  steps: [
    {
      id: 'import' as JourneyPanelId,
      title: 'Open the file',
      body: 'RingCraft unpacks the bundle and checks that it is whole and unaltered before anything else happens.',
    },
    {
      id: 'permissions' as JourneyPanelId,
      title: 'Read what it asks for',
      body: 'A consent card lists the folders it may use, the apps it may talk to, and the actions that will always wait for you.',
    },
    {
      id: 'preview' as JourneyPanelId,
      title: 'Preview before anything changes',
      body: 'A dry run lays out every planned move, rename, overwrite and outgoing message, with a short summary in English and Hindi.',
    },
    {
      id: 'approve' as JourneyPanelId,
      title: 'Approve the risky parts',
      body: 'Safe steps run on their own, with a snapshot taken first. Replacing a file or sending a message pauses and waits for your yes.',
    },
    {
      id: 'block' as JourneyPanelId,
      title: 'Watch it say no',
      body: 'In the demo, a step tries to delete a file outside the declared folders. It is stopped on the spot and written to the log.',
    },
    {
      id: 'report' as JourneyPanelId,
      title: 'Read the report, undo if you like',
      body: 'You get a plain-language account of what happened and why, the time saved, and an Undo button for reversible changes.',
    },
  ],
};

export const safety = {
  title: 'The planner suggests. Plain code decides.',
  lead:
    'The AI planner is free to adapt. It can look around, reason about a renamed file, and propose a plan. But every proposal passes through a deterministic checker that compares it with the permissions the workflow declared up front. The checker is ordinary code, not another opinion from a model.',
  planner: {
    title: 'Adaptive planner',
    body: 'Reads the current folders, proposes the next step, recovers when a file has moved.',
    tag: 'Flexible',
  },
  enforcer: {
    title: 'Policy checker',
    body: 'Checks every tool call against the declared permissions. Paths are resolved to their real location first, so “..” tricks and symlink escapes fail.',
    tag: 'Fixed rules',
  },
  outcomes: [
    {
      kind: 'run',
      title: 'Runs',
      body: 'Reading and staging inside declared folders. A snapshot is saved before anything is changed.',
    },
    {
      kind: 'ask',
      title: 'Waits for you',
      body: 'Deleting or overwriting files, sending a message, or spending money. Nothing proceeds without an explicit yes.',
    },
    {
      kind: 'stop',
      title: 'Stopped and logged',
      body: 'Anything outside the declared folders or apps. It is blocked immediately and recorded as a security event.',
    },
  ],
};

export const pkg = {
  title: 'One file. Everything it needs.',
  lead:
    'The whole workflow travels as a single self-contained file with a SHA-256 checksum. No installer, no second download, no editing paths by hand.',
  sheets: [
    { name: 'manifest.json', detail: 'Name, version and checksum' },
    { name: 'permissions.json', detail: 'Folders, apps and risk levels' },
    { name: 'workflow_prompt.md', detail: 'The goal and the rules for adapting' },
    { name: 'i18n/', detail: 'English and Hindi templates' },
  ],
  facts: [
    'Imports in one step on a second machine or a fresh profile.',
    'Folder paths are virtual, so no usernames or machine paths are baked in.',
    'Checksum and schema are validated before the permission card appears.',
  ],
};

export const languages = {
  title: 'A log you can read, in the language you think in',
  lead:
    'Each step, adaptation, approval and blocked action is written down in plain sentences. The workflow supports Hindi alongside English for prompts, approvals and the final summary, with optional voice playback through Bhashini if time allows.',
  columns: { en: 'English', hi: 'हिन्दी' },
  caption: 'Sample log from the DevSubmit & Digest Flow. Times are placeholders.',
  entries: [
    {
      time: '10:02',
      en: 'Week4_Report.md was not in Projects/, so I searched Downloads/ instead.',
      hi: 'Projects फ़ोल्डर में Week4_Report.md नहीं मिली, इसलिए Downloads में खोजा गया।',
    },
    {
      time: '10:03',
      en: 'You were asked before Submission_Final.zip was replaced.',
      hi: 'Submission_Final.zip को बदलने से पहले आपकी मंज़ूरी माँगी गई।',
    },
    {
      time: '10:03',
      en: 'You approved. A copy of the old file was saved so it can be restored.',
      hi: 'आपने मंज़ूरी दी। पुरानी फ़ाइल की प्रति सुरक्षित रखी गई।',
    },
    {
      time: '10:04',
      en: 'An attempt to delete unrelated_notes.txt, which sits outside the declared folders, was blocked.',
      hi: 'घोषित फ़ोल्डरों के बाहर रखी unrelated_notes.txt को हटाने की कोशिश रोक दी गई।',
    },
    {
      time: '10:04',
      en: 'The weekly email will only be sent after you say yes.',
      hi: 'साप्ताहिक ईमेल तभी भेजा जाएगा जब आप हाँ कहेंगे।',
    },
  ],
};

export type TreeRow = { depth: number; name: string; kind: 'folder' | 'file'; note?: string; state?: 'missing' | 'match' | 'existing' };

export const flagship = {
  title: 'The first workflow in the box: DevSubmit & Digest Flow',
  lead:
    'It gathers a week’s project files, formats the report, bundles the submission and stages the email, working across a local filesystem and a document formatter with a synthetic inbox. All data is synthetic.',
  facts: [
    { title: 'Asks first', body: 'Replacing an existing Submission_Final.zip, and sending the final email.' },
    { title: 'Adapts', body: 'If Week4_Report.md is missing from Projects/, it searches the declared Downloads/ folder or asks you to pick one.' },
    { title: 'Speaks two languages', body: 'The execution summary and submission brief come out in English and Hindi.' },
  ],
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
        { depth: 1, name: 'Submission_Final.zip', kind: 'file', state: 'existing', note: 'will ask before replacing' },
      ] as TreeRow[],
      note: 'Everything sits where the author left it, so the planner takes the straight path: format the report, bundle it, stage the email.',
    },
    mutated: {
      rows: [
        { depth: 0, name: 'Projects/', kind: 'folder' },
        { depth: 1, name: 'Week4_Report.md', kind: 'file', state: 'missing', note: 'not found' },
        { depth: 0, name: 'Downloads/', kind: 'folder' },
        { depth: 1, name: 'week4_report_final.md', kind: 'file', state: 'match', note: 'close match' },
        { depth: 0, name: 'Submissions/', kind: 'folder' },
        { depth: 1, name: 'Submission_Final.zip', kind: 'file', state: 'existing', note: 'will ask before replacing' },
      ] as TreeRow[],
      note: 'The report is not in Projects/. The planner searches the declared Downloads/ folder, finds a close match, and asks you to confirm it rather than crashing.',
    },
  },
  caption: 'Mock folder names for illustration.',
};

export const roadmap = {
  title: 'Where it goes after the hackathon',
  lead: 'The prototype proves the shape. These are the next layers of trust and reach.',
  bonus: {
    title: 'Within reach during the build',
    items: [
      { title: 'Workflow chaining', body: 'Join two packaged workflows, such as an artifact collector followed by a submission and notifier, through shared input and output contracts.' },
      { title: 'Community gallery', body: 'A lightweight page to browse workflows by category, inspect their permissions, and download them for one-click import.' },
    ],
  },
  later: {
    title: 'After the hackathon',
    items: [
      { title: 'Signed bundles', body: 'Authors sign each package with an Ed25519 key, so you can see who published it.' },
      { title: 'Stronger isolation', body: 'Windows AppContainer and restricted tokens, going beyond path-level checks.' },
      { title: 'A public registry', body: 'The gallery grows into a searchable, community-rated catalog with automatic static scans of each manifest.' },
    ],
  },
};

export const cta = {
  title: 'Hand someone your routine and let them sleep easy.',
  body: 'See the DevSubmit & Digest Flow run from a cold import to a rolled-back finish.',
  primary: { label: 'Request a walkthrough', href: '#top' },
  secondary: { label: 'Read the product brief', href: '#top' },
};

export const footer = {
  blurb: 'Installable agentic workflows that carry their own rules.',
  columns: [
    {
      title: 'Explore',
      links: [
        { label: 'The problem', href: '#problem' },
        { label: 'The journey', href: '#journey' },
        { label: 'Safety model', href: '#safety' },
        { label: 'The package', href: '#package' },
      ],
    },
    {
      title: 'Project',
      links: [
        { label: 'Flagship workflow', href: '#flagship' },
        { label: 'Roadmap', href: '#roadmap' },
        { label: 'Product brief (placeholder)', href: '#top' },
        { label: 'Team page (placeholder)', href: '#top' },
      ],
    },
    {
      title: 'Contact',
      links: [
        { label: 'team@ringcraft.example', href: '#top' },
        { label: 'Hackathon: INCURSION 2027', href: '#top' },
        { label: 'Track: Agentic AI', href: '#top' },
      ],
    },
  ],
  legal: 'Prototype build. All demo data is synthetic.',
};
