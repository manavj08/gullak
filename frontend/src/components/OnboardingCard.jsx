import { useState } from 'react';
import { Link } from 'react-router-dom';
import { updateMe } from '../api/endpoints';
import { useAuth } from '../context/AuthContext';
import { evaluateOnboarding } from '../utils/onboarding';
import { Card, Button } from './ui';
import './OnboardingCard.css';

/**
 * The persistent half of first-run setup: a compact checklist on Home for
 * anyone who skipped the welcome screen or only got part-way through.
 *
 * Renders nothing once the user has dismissed it, so it can never nag a
 * long-standing user. Progress is derived from live data, so steps tick
 * themselves off as the user works through the app normally.
 */
export default function OnboardingCard({ accounts, goals, gullakTotal }) {
  const { user, refreshUser } = useAuth();
  const [dismissing, setDismissing] = useState(false);
  const [hidden, setHidden] = useState(false);

  const { steps, doneCount, total, complete } = evaluateOnboarding({ accounts, goals, gullakTotal });

  if (hidden || user?.onboarding_dismissed) return null;

  const dismiss = async () => {
    setDismissing(true);
    // Hide immediately — the flag is a convenience, not something worth making
    // the user wait on, and a failed request shouldn't leave the card stuck.
    setHidden(true);
    try {
      await updateMe({ onboarding_dismissed: true });
      await refreshUser();
    } catch {
      /* non-fatal: it'll be offered again next session */
    } finally {
      setDismissing(false);
    }
  };

  const nextStep = steps.find((s) => !s.done);

  return (
    <Card className={`onboarding-card${complete ? ' onboarding-card--complete' : ''}`}>
      <div className="onboarding-card__head">
        <div>
          <p className="onboarding-card__title">
            {complete ? "You're all set 🎉" : 'Finish setting up'}
          </p>
          <p className="onboarding-card__sub">
            {complete
              ? 'Your account, Gullak and first goal are ready.'
              : `${doneCount} of ${total} done`}
          </p>
        </div>
        <button
          type="button" className="onboarding-card__dismiss" onClick={dismiss}
          disabled={dismissing} aria-label="Dismiss setup checklist"
        >
          ✕
        </button>
      </div>

      <ul className="onboarding-card__list">
        {steps.map((step) => (
          <li key={step.key} className={step.done ? 'is-done' : ''}>
            <span className="onboarding-card__tick" aria-hidden="true">{step.done ? '✓' : ''}</span>
            {step.done ? (
              <span>{step.title}</span>
            ) : (
              <Link to={step.href}>{step.title}</Link>
            )}
          </li>
        ))}
      </ul>

      <div className="onboarding-card__actions">
        {complete ? (
          <Button size="sm" onClick={dismiss} disabled={dismissing}>Got it</Button>
        ) : (
          <>
            <Link to={nextStep.href}>
              <Button size="sm">{nextStep.cta}</Button>
            </Link>
            <Link to="/welcome" className="onboarding-card__all-link">See all steps</Link>
          </>
        )}
      </div>
    </Card>
  );
}
