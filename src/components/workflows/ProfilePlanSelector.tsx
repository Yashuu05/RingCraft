import { useCallback, useEffect, useState } from 'react';
import {
  createLocalProfile,
  createProfileBinding,
  listLocalProfiles,
  listProfileBindings,
  listProfilePlans,
} from '../../api/workflows';
import type {
  EnvironmentBindingRead,
  ExecutionPlanSummaryRead,
  LocalUserProfileRead,
} from '../../api/workflows';
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Select,
  Skeleton,
  Text,
  useToast,
} from '../../design-system';

interface ProfilePlanSelectorProps {
  localToken: string;
  profileId: string;
  planId: string;
  onProfileChange: (nextProfileId: string) => void;
  onPlanChange: (nextPlanId: string) => void;
  onOpenTokenModal?: () => void;
  onBindingsLoaded?: (bindings: EnvironmentBindingRead[]) => void;
  plansRefreshKey?: number;
  profileError?: string;
  planError?: string;
  showPlanSelect?: boolean;
}

export default function ProfilePlanSelector({
  localToken,
  profileId,
  planId,
  onProfileChange,
  onPlanChange,
  onOpenTokenModal,
  onBindingsLoaded,
  plansRefreshKey = 0,
  profileError,
  planError,
  showPlanSelect = true,
}: ProfilePlanSelectorProps) {
  const { notify } = useToast();
  const [profiles, setProfiles] = useState<LocalUserProfileRead[]>([]);
  const [profilesLoading, setProfilesLoading] = useState(false);
  const [profilesLoadError, setProfilesLoadError] = useState<string | null>(null);

  const [plans, setPlans] = useState<ExecutionPlanSummaryRead[]>([]);
  const [plansLoading, setPlansLoading] = useState(false);
  const [plansLoadError, setPlansLoadError] = useState<string | null>(null);

  const [bindings, setBindings] = useState<EnvironmentBindingRead[]>([]);
  const [createProfileOpen, setCreateProfileOpen] = useState(false);
  const [newProfileName, setNewProfileName] = useState('');
  const [creatingProfile, setCreatingProfile] = useState(false);
  const [createProfileError, setCreateProfileError] = useState<string | null>(null);

  const [addBindingOpen, setAddBindingOpen] = useState(false);
  const [bindingKey, setBindingKey] = useState('workspace');
  const [bindingType, setBindingType] = useState<'DIRECTORY' | 'FILE'>('DIRECTORY');
  const [bindingPath, setBindingPath] = useState('');
  const [bindingLabel, setBindingLabel] = useState('Primary Workspace');
  const [creatingBinding, setCreatingBinding] = useState(false);
  const [createBindingError, setCreateBindingError] = useState<string | null>(null);

  const fetchProfiles = useCallback(
    async (signal?: AbortSignal) => {
      if (!localToken) {
        setProfiles([]);
        setProfilesLoadError(null);
        return;
      }
      setProfilesLoading(true);
      setProfilesLoadError(null);
      try {
        const list = await listLocalProfiles(localToken, signal);
        if (signal?.aborted) return;
        setProfiles(list);
        if (list.length > 0 && !list.some((p) => p.id === profileId)) {
          const preferred = list.find((p) => p.status === 'ACTIVE') ?? list[0];
          onProfileChange(preferred.id);
        }
      } catch (err) {
        if (signal?.aborted) return;
        setProfilesLoadError(
          err instanceof Error ? err.message : 'Could not load local profiles.',
        );
      } finally {
        if (!signal?.aborted) setProfilesLoading(false);
      }
    },
    [localToken, profileId, onProfileChange],
  );

  useEffect(() => {
    const controller = new AbortController();
    void fetchProfiles(controller.signal);
    return () => controller.abort();
  }, [fetchProfiles]);

  useEffect(() => {
    if (!localToken || !profileId) {
      setPlans([]);
      setBindings([]);
      setPlansLoadError(null);
      onBindingsLoaded?.([]);
      return;
    }

    const controller = new AbortController();
    setPlansLoading(true);
    setPlansLoadError(null);

    Promise.all([
      listProfilePlans(localToken, profileId, controller.signal),
      listProfileBindings(localToken, profileId, controller.signal).catch(() => []),
    ])
      .then(([planList, bindingList]) => {
        if (controller.signal.aborted) return;
        setPlans(planList);
        setBindings(bindingList);
        onBindingsLoaded?.(bindingList);
        if (planId && !planList.some((p) => p.id === planId)) {
          onPlanChange('');
        }
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setPlansLoadError(
          err instanceof Error ? err.message : 'Could not load execution plans.',
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setPlansLoading(false);
      });

    return () => controller.abort();
  }, [localToken, profileId, plansRefreshKey, planId, onPlanChange, onBindingsLoaded]);

  const handleCreateProfile = async () => {
    if (!newProfileName.trim()) {
      setCreateProfileError('Enter a profile display name.');
      return;
    }
    setCreatingProfile(true);
    setCreateProfileError(null);
    try {
      const created = await createLocalProfile(localToken, {
        display_name: newProfileName.trim(),
      });
      setProfiles((prev) => [created, ...prev]);
      onProfileChange(created.id);
      onPlanChange('');
      setNewProfileName('');
      setCreateProfileOpen(false);
      notify({ title: 'Local profile created', tone: 'ok' });
    } catch (err) {
      setCreateProfileError(
        err instanceof Error ? err.message : 'Could not create profile.',
      );
    } finally {
      setCreatingProfile(false);
    }
  };

  const handleCreateBinding = async () => {
    if (!profileId || !bindingKey.trim() || !bindingPath.trim() || !bindingLabel.trim()) {
      setCreateBindingError('All binding fields are required.');
      return;
    }
    setCreatingBinding(true);
    setCreateBindingError(null);
    try {
      const created = await createProfileBinding(localToken, profileId, {
        binding_key: bindingKey.trim(),
        resource_type: bindingType,
        local_reference: bindingPath.trim(),
        display_label: bindingLabel.trim(),
      });
      const updated = [...bindings, created];
      setBindings(updated);
      onBindingsLoaded?.(updated);
      setBindingPath('');
      setAddBindingOpen(false);
      notify({ title: 'Environment binding added', tone: 'ok' });
    } catch (err) {
      setCreateBindingError(
        err instanceof Error ? err.message : 'Could not add environment binding.',
      );
    } finally {
      setCreatingBinding(false);
    }
  };

  if (!localToken) {
    return (
      <EmptyState
        title="Local API token required"
        description="Set your session X-RingCraft-Token to load local profiles, environment bindings, and execution plans."
        action={
          onOpenTokenModal ? (
            <Button size="sm" variant="primary" onClick={onOpenTokenModal}>
              Set Local Token
            </Button>
          ) : undefined
        }
      />
    );
  }

  return (
    <div className="rc-selector-grid">
      <div className="rc-selector-col">
        {profilesLoading && profiles.length === 0 ? (
          <div className="ds-field">
            <span className="ds-label">Local Profile</span>
            <Skeleton height="2.6rem" />
          </div>
        ) : profilesLoadError ? (
          <ErrorState
            title="Could not load profiles"
            message={profilesLoadError}
            action={
              <Button size="sm" variant="subtle" onClick={() => void fetchProfiles()}>
                Retry
              </Button>
            }
          />
        ) : profiles.length === 0 ? (
          <EmptyState
            title="No local profiles found"
            description="Create a local profile first to bind workspaces and generate execution plans."
            action={
              <Button size="sm" variant="primary" onClick={() => setCreateProfileOpen(true)}>
                + New Profile
              </Button>
            }
          />
        ) : (
          <div style={{ display: 'grid', gap: '0.5rem' }}>
            <Select
              label="Local Profile"
              value={profileId}
              onChange={(e) => {
                const next = e.target.value;
                onProfileChange(next);
                onPlanChange('');
              }}
              error={profileError}
              hint={
                bindings.length > 0
                  ? `${bindings.length} bound environment${bindings.length === 1 ? '' : 's'}: ${bindings.map((b) => b.display_label).join(', ')}`
                  : profileId
                    ? 'No environment bindings configured for this profile yet.'
                    : undefined
              }
            >
              <option value="">Select a local profile…</option>
              {profiles.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.display_name} ({p.preferred_language} · {p.status})
                </option>
              ))}
            </Select>
            <div className="dash-row-actions">
              <Button size="sm" variant="ghost" onClick={() => setCreateProfileOpen(true)}>
                + New Profile
              </Button>
              {profileId && (
                <Button size="sm" variant="subtle" onClick={() => setAddBindingOpen(true)}>
                  + Add Environment Binding
                </Button>
              )}
            </div>
          </div>
        )}
      </div>

      {showPlanSelect && (
        <div className="rc-selector-col">
          {plansLoading ? (
            <div className="ds-field">
              <span className="ds-label">Execution Plan</span>
              <Skeleton height="2.6rem" />
            </div>
          ) : plansLoadError ? (
            <ErrorState title="Could not load plans" message={plansLoadError} />
          ) : !profileId ? (
            <Select label="Execution Plan" value="" disabled>
              <option value="">Select a profile first…</option>
            </Select>
          ) : plans.length === 0 ? (
            <div className="rc-empty-plan-box">
              <Text variant="caption">
                No execution plans for this profile yet. Generate one from a natural-language goal above.
              </Text>
            </div>
          ) : (
            <Select
              label="Execution Plan"
              value={planId}
              onChange={(e) => onPlanChange(e.target.value)}
              error={planError}
              hint={`${plans.length} persisted plan${plans.length === 1 ? '' : 's'} available`}
            >
              <option value="">Select an execution plan…</option>
              {plans.map((pl) => (
                <option key={pl.id} value={pl.id}>
                  Rev {pl.plan_revision} · {pl.status} · {pl.plan_hash.slice(0, 10)}… ({pl.id.slice(0, 8)})
                </option>
              ))}
            </Select>
          )}
          {profileId && bindings.length > 0 && (
            <div className="rc-binding-pills" aria-label="Profile environment bindings">
              {bindings.map((b) => (
                <Badge key={b.id} tone="neutral">
                  {b.binding_key}: {b.resource_type}
                </Badge>
              ))}
            </div>
          )}
        </div>
      )}

      <Modal
        open={createProfileOpen}
        onClose={() => setCreateProfileOpen(false)}
        title="Create Local Profile"
      >
        <div style={{ display: 'grid', gap: '0.9rem' }}>
          <Input
            label="Profile Display Name"
            placeholder="e.g., Akhil Workspace"
            value={newProfileName}
            onChange={(e) => setNewProfileName(e.target.value)}
            error={createProfileError ?? undefined}
          />
          <div className="auth-row-between">
            <Button variant="ghost" onClick={() => setCreateProfileOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              asyncState={creatingProfile ? 'loading' : 'idle'}
              loadingLabel="Creating…"
              onClick={handleCreateProfile}
            >
              Create Profile
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        open={addBindingOpen}
        onClose={() => setAddBindingOpen(false)}
        title="Add Environment Binding"
      >
        <div style={{ display: 'grid', gap: '0.9rem' }}>
          <Input
            label="Binding Key"
            placeholder="workspace"
            value={bindingKey}
            onChange={(e) => setBindingKey(e.target.value)}
          />
          <Select
            label="Resource Type"
            value={bindingType}
            onChange={(e) => setBindingType(e.target.value as 'DIRECTORY' | 'FILE')}
          >
            <option value="DIRECTORY">DIRECTORY</option>
            <option value="FILE">FILE</option>
          </Select>
          <Input
            label="Local Directory / File Path"
            placeholder="C:\\path\\to\\workspace"
            value={bindingPath}
            onChange={(e) => setBindingPath(e.target.value)}
          />
          <Input
            label="Display Label"
            placeholder="Primary Workspace"
            value={bindingLabel}
            onChange={(e) => setBindingLabel(e.target.value)}
          />
          {createBindingError && (
            <ErrorState title="Binding validation failed" message={createBindingError} />
          )}
          <div className="auth-row-between">
            <Button variant="ghost" onClick={() => setAddBindingOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              asyncState={creatingBinding ? 'loading' : 'idle'}
              loadingLabel="Validating…"
              onClick={handleCreateBinding}
            >
              Save Binding
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
