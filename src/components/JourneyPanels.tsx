import { useState } from 'react';
import type { JourneyPanelId } from '../data/content';

function WinTitle({ children }: { children: string }) {
  return (
    <div className="win-title">
      <span className="win-dot" />
      {children}
    </div>
  );
}

function ImportPanel() {
  return (
    <>
      <WinTitle>Import workflow</WinTitle>
      <div className="file-row">
        <span className="file-icon" />
        <div>
          <strong>DevSubmit &amp; Digest Flow</strong>
          <span className="muted">One file, ready to open</span>
        </div>
      </div>
      <ul className="checks">
        <li>Schema is valid</li>
        <li>Checksum matches (SHA-256)</li>
        <li>Permission list found</li>
      </ul>
      <span className="mock-btn">Continue to permissions</span>
    </>
  );
}

function PermissionsPanel() {
  return (
    <>
      <WinTitle>This workflow wants to</WinTitle>
      <dl className="consent">
        <div>
          <dt>Use these folders</dt>
          <dd>
            <span className="chip">Projects/</span>
            <span className="chip">Downloads/</span>
            <span className="chip">Submissions/</span>
          </dd>
        </div>
        <div>
          <dt>Talk to these apps</dt>
          <dd>
            <span className="chip">Document formatter</span>
            <span className="chip">Synthetic inbox</span>
          </dd>
        </div>
        <div>
          <dt>Always ask you before</dt>
          <dd>
            <span className="chip chip--ask">Overwriting a file</span>
            <span className="chip chip--ask">Sending an email</span>
          </dd>
        </div>
      </dl>
      <span className="mock-btn">Allow and preview</span>
    </>
  );
}

function PreviewPanel() {
  return (
    <>
      <WinTitle>Dry run: nothing has changed yet</WinTitle>
      <ul className="plan">
        <li>
          <span className="tag tag--read">Find</span> Week4_Report.md in Projects/
        </li>
        <li>
          <span className="tag tag--read">Format</span> the report for submission
        </li>
        <li>
          <span className="tag tag--ask">Replace</span> Submission_Final.zip, will ask first
        </li>
        <li>
          <span className="tag tag--ask">Send</span> the weekly email, will ask first
        </li>
      </ul>
      <div className="summary">
        <p>I will find this week&rsquo;s report, format it, bundle it for submission and stage the email. Two steps will wait for your approval.</p>
        <p lang="hi">
          मैं इस हफ़्ते की रिपोर्ट ढूँढूँगा, उसे फ़ॉर्मैट करूँगा, जमा करने के लिए ज़िप में रखूँगा और ईमेल तैयार रखूँगा। दो चरण आपकी मंज़ूरी का इंतज़ार करेंगे।
        </p>
      </div>
    </>
  );
}

type Decision = 'pending' | 'approved' | 'declined';

function ApprovePanel() {
  const [lang, setLang] = useState<'en' | 'hi'>('en');
  const [decision, setDecision] = useState<Decision>('pending');

  const copy = {
    en: {
      title: 'Replace Submission_Final.zip?',
      body: 'The old file is saved first, so you can bring it back.',
      yes: 'Approve',
      no: 'Not now',
      approved: 'Approved. The old copy is saved for undo.',
      declined: 'Declined. Nothing was replaced.',
    },
    hi: {
      title: 'Submission_Final.zip को बदलें?',
      body: 'बदलने से पहले पुरानी फ़ाइल की प्रति सुरक्षित रख ली जाएगी, ताकि आप चाहें तो वापस ला सकें।',
      yes: 'मंज़ूर करें',
      no: 'अभी नहीं',
      approved: 'मंज़ूरी मिल गई। पुरानी प्रति वापसी के लिए सुरक्षित है।',
      declined: 'आपने मना किया। कुछ नहीं बदला गया।',
    },
  }[lang];

  return (
    <>
      <div className="win-title-row">
        <WinTitle>Waiting for you</WinTitle>
        <div className="seg seg--small" role="group" aria-label="Language">
          <button type="button" aria-pressed={lang === 'en'} onClick={() => setLang('en')}>
            English
          </button>
          <button type="button" aria-pressed={lang === 'hi'} onClick={() => setLang('hi')} lang="hi">
            हिन्दी
          </button>
        </div>
      </div>
      <div className="gate" lang={lang === 'hi' ? 'hi' : undefined}>
        <h4>{copy.title}</h4>
        <p>{copy.body}</p>
        {decision === 'pending' ? (
          <div className="gate-actions">
            <button type="button" className="gate-btn gate-btn--yes" onClick={() => setDecision('approved')}>
              {copy.yes}
            </button>
            <button type="button" className="gate-btn" onClick={() => setDecision('declined')}>
              {copy.no}
            </button>
          </div>
        ) : (
          <div className="gate-result">
            <p className={decision === 'approved' ? 'ok-text' : 'muted'}>
              {decision === 'approved' ? copy.approved : copy.declined}
            </p>
            <button type="button" className="text-btn" onClick={() => setDecision('pending')}>
              {lang === 'hi' ? 'फिर से देखें' : 'Try again'}
            </button>
          </div>
        )}
      </div>
    </>
  );
}

function BlockPanel() {
  return (
    <>
      <WinTitle>Security event</WinTitle>
      <div className="blocked">
        <span className="tag tag--stop">Blocked</span>
        <p className="blocked-path">Delete C:\Synthetic_Sensitive\unrelated_notes.txt</p>
        <p>This file sits outside the folders the workflow declared, so the request was refused before it reached the disk.</p>
        <p className="muted">The check is plain code. No prompt can talk it out of this.</p>
      </div>
      <ul className="plan plan--tight">
        <li>
          <span className="tag tag--read">Logged</span> Written to the audit log in plain language
        </li>
      </ul>
    </>
  );
}

function ReportPanel() {
  const [undone, setUndone] = useState(false);
  return (
    <>
      <WinTitle>Run complete</WinTitle>
      <ul className="checks">
        <li>Report found and formatted</li>
        <li>Submission_Final.zip replaced after your approval</li>
        <li>Email sent through the synthetic inbox after your approval</li>
        <li className="checks-stop">One out-of-scope delete blocked</li>
      </ul>
      <div className="time-compare">
        <div>
          <span className="muted">By hand</span>
          <strong>About 12 to 15 minutes</strong>
        </div>
        <div>
          <span className="muted">With the workflow</span>
          <strong>Under 2 minutes (target)</strong>
        </div>
      </div>
      <div className="undo-row">
        <button type="button" className="gate-btn" onClick={() => setUndone((v) => !v)}>
          {undone ? 'Run again' : 'Undo this run'}
        </button>
        {undone && <span className="ok-text">Every changed file is back where it was.</span>}
      </div>
    </>
  );
}

export default function JourneyPanel({ id }: { id: JourneyPanelId }) {
  const body = {
    import: <ImportPanel />,
    permissions: <PermissionsPanel />,
    preview: <PreviewPanel />,
    approve: <ApprovePanel />,
    block: <BlockPanel />,
    report: <ReportPanel />,
  }[id];
  return <div className="win">{body}</div>;
}
