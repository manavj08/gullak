import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { fetchAccounts, fetchGoals, fetchGullakSummary, updateMe } from '../api/endpoints';
import { useAuth } from '../context/AuthContext';
import { evaluateOnboarding } from '../utils/onboarding';
import { getApiError } from '../utils/apiError';
import { Button, Banner, Spinner, ErrorState } from '../components/ui';
import GullakMark from '../components/GullakMark';
import './WelcomePage.css';

/**
 * First-run setup. Deliberately not a wizard that traps you: each step links
 * out to the real screen for that job, and this page re-checks progress every
 * time you come back to it. Skippable at any point.
 */
export default function WelcomePage() {
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [finishing, setFinishing] = useState(false);

  const load = useCallback(async () => {
    setLoadError('');
    try {
      const [accountsRes, goalsRes, summaryRes] = await Promise.all([
        fetchAccounts({ is_archived: false }),
        fetchGoals(),
        fetchGullakSummary(),
      ]);
      setData({
        accounts: accountsRes.data.results ?? accountsRes.data,
        goals: goalsRes.data.results ?? goalsRes.data,
        gullakTotal: summaryRes.data.gullak_total,
      });
    } catch (err) {
      setLoadError(getApiError(err, 'Could not load your setup progress.'));
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // Re-check when the tab regains focus, so returning from another screen
  // shows the step already ticked off.
  useEffect(() => {
    const onFocus = () => load();
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, [load]);

  const finish = async (destination = '/home') => {
    setError('');
    setFinishing(true);
    try {
      await updateMe({ onboarding_dismissed: true });
      await refreshUser();
      navigate(destination, { replace: true });
    } catch (err) {
      // Never let a failed flag update trap someone on the welcome screen.
      setError(getApiError(err, "Couldn't save that, but you can carry on."));
      navigate(destination, { replace: true });
    } finally {
      setFinishing(false);
    }
  };

  if (loadError) return <ErrorState message={loadError} onRetry={load} />;
  if (!data) return <Spinner label="Getting things ready" />;

  const { steps, doneCount, total, complete } = evaluateOnboarding(data);
  const percent = Math.round((doneCount / total) * 100);
  const firstName = (user?.username || '').split(' ')[0];

  return (
    <div className="welcome">
      <header className="welcome__head">
        <GullakMark size={52} />
        <h1>{firstName ? `Welcome, ${firstName}` : 'Welcome to Gullak'}</h1>
        <p className="welcome__sub">
          {complete
            ? "That's everything — your Gullak is set up."
            : "Three quick things and you're set up. You can do them in any order, or skip and come back later."}
        </p>
      </header>

      {error && <Banner tone="warn">{error}</Banner>}

      <div className="welcome__progress">
        <div className="welcome__progress-track">
          <div className="welcome__progress-fill" style={{ width: `${percent}%` }} />
        </div>
        <span className="welcome__progress-label">{doneCount} of {total} done</span>
      </div>

      <ol className="welcome__steps">
        {steps.map((step, i) => (
          <li key={step.key} className={`welcome-step${step.done ? ' welcome-step--done' : ''}`}>
            <span className="welcome-step__marker" aria-hidden="true">
              {step.done ? <CheckIcon /> : i + 1}
            </span>
            <div className="welcome-step__body">
              <h2>{step.title}</h2>
              <p>{step.body}</p>
              {step.done ? (
                <span className="welcome-step__done-tag">Done</span>
              ) : (
                <Link to={step.href}>
                  <Button size="sm" variant="secondary">{step.cta}</Button>
                </Link>
              )}
            </div>
          </li>
        ))}
      </ol>

      <div className="welcome__actions">
        <Button size="lg" onClick={() => finish('/home')} disabled={finishing}>
          {finishing ? 'Saving…' : complete ? 'Start using Gullak' : 'Go to Home'}
        </Button>
        {!complete && (
          <button type="button" className="welcome__skip" onClick={() => finish('/home')} disabled={finishing}>
            Skip setup — I'll do this later
          </button>
        )}
      </div>
    </div>
  );
}

function CheckIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
      <path d="M5 13l4 4L19 7" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
