import type { AuditLogItem } from '../../api/dashboard';
import type {
  ExecutionReportResponse,
  RunVerificationResponse,
} from '../../api/workflows';
import {
  Badge,
  Card,
  CardBody,
  CardHeader,
  CodeText,
  Heading,
  Text,
} from '../../design-system';

interface BilingualReportViewerProps {
  verification: RunVerificationResponse | null;
  report: ExecutionReportResponse | null;
  logs: AuditLogItem[];
}

export default function BilingualReportViewer({
  verification,
  report,
  logs,
}: BilingualReportViewerProps) {
  if (!verification && !report) return null;

  return (
    <Card variant="elevated">
      <CardHeader>
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Post-Execution Verification & Audit Report</Text>
            <Heading as="h2" size="h4">
              {report?.objective || 'Execution Summary'}
            </Heading>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {verification && (
              <Badge tone={verification.overall_verified ? 'ok' : 'ask'}>
                {verification.overall_verified ? 'Outputs Verified' : 'Verification Warnings'}
              </Badge>
            )}
            {report && <Badge tone="cobalt">{report.outcome}</Badge>}
          </div>
        </div>
      </CardHeader>

      <CardBody>
        <div style={{ display: 'grid', gap: '1.25rem' }}>
          {report && (
            <div className="dash-two-col">
              <div className="auth-notice" style={{ background: 'var(--mist)', marginBottom: 0 }}>
                <strong>English Summary</strong>
                <p>{report.summary_en}</p>
              </div>
              <div className="auth-notice" style={{ background: 'var(--mist)', marginBottom: 0 }}>
                <strong lang="hi">हिन्दी सारांश</strong>
                <p lang="hi">{report.summary_hi}</p>
              </div>
            </div>
          )}

          {report && report.artifacts.length > 0 && (
            <div>
              <Heading as="h3" size="h4" style={{ marginBottom: '0.65rem' }}>
                Verified Artifacts
              </Heading>
              <ul className="dash-item-list">
                {report.artifacts.map((art) => (
                  <li key={art.id}>
                    <div>
                      <strong>{art.display_name}</strong>{' '}
                      <CodeText>{art.resource_reference}</CodeText>
                      <p className="ds-text--caption">
                        SHA-256: <CodeText>{art.checksum.slice(0, 16)}…</CodeText> ·{' '}
                        {art.size_bytes} bytes
                      </p>
                    </div>
                    <Badge tone={art.verification_status === 'VERIFIED' ? 'ok' : 'neutral'}>
                      {art.verification_status}
                    </Badge>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {logs.length > 0 && (
            <div>
              <Heading as="h3" size="h4" style={{ marginBottom: '0.65rem' }}>
                Sanitised Audit Trail
              </Heading>
              <ul className="dash-log-list">
                {logs.map((log) => (
                  <li key={log.id}>
                    <div className="auth-row-between">
                      <Badge tone="neutral">{log.event_type}</Badge>
                      <span className="ds-text--caption">#{log.sequence_number}</span>
                    </div>
                    <span>{log.message}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </CardBody>
    </Card>
  );
}
