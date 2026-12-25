import { useCallback, useEffect, useState } from 'react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { fetchUnreadNotificationCount, fetchStreakSummary } from '../api/endpoints';
import { todayLocalISO } from '../utils/money';
import { NOTIFICATIONS_READ_EVENT, STREAK_UPDATED_EVENT } from '../utils/appEvents';
import GullakMark from './GullakMark';
import './PageHeader.css';

// Root-level pages (bottom-nav destinations) show no back arrow — there's nowhere
// "back" to go within the app from these. Every other page gets one.
const ROOT_PATHS = new Set(['/home', '/accounts', '/goals', '/profile', '/shared-accounts', '/splits']);

const TITLES = {
  '/home': 'Home',
  '/welcome': 'Getting started',
  '/accounts': 'Accounts',
  '/accounts/new': 'Add Account',
  '/add': 'Add Transaction',
  '/transactions': 'Transactions',
  '/goals': 'Goals',
  '/goals/split-suggestion': 'Smart Split',
  '/profile': 'Profile',
  '/notifications': 'Notifications',
  '/shared-accounts': 'Shared Accounts',
  '/shared-accounts/new': 'New Shared Account',
  '/splits': 'Split Groups',
  '/splits/new': 'Create Group',
  '/splits/settings': 'UPI Settings',
};

function resolveTitle(pathname) {
  if (TITLES[pathname]) return TITLES[pathname];
  if (/^\/accounts\/\d+$/.test(pathname)) return 'Account';
  if (/^\/shared-accounts\/\d+$/.test(pathname)) return 'Shared Account';
  if (/^\/shared-accounts\/\d+\/expenses$/.test(pathname)) return 'Group Expenses';
  if (/^\/shared-accounts\/\d+\/settlements$/.test(pathname)) return 'Settlements';
  if (/^\/goals\/shared\/\d+$/.test(pathname)) return 'Goal Progress';
  if (/^\/splits\/\d+\/expenses\/new$/.test(pathname)) return 'Add Expense';
  if (/^\/splits\/\d+\/settlements$/.test(pathname)) return 'Settlement';
  if (/^\/splits\/\d+$/.test(pathname)) return 'Group Detail';
  return 'Gullak';
}

export default function PageHeader() {
  const location = useLocation();
  const navigate = useNavigate();
  const [unread, setUnread] = useState(0);
  const [streak, setStreak] = useState(null);

  const refreshUnread = useCallback(() => {
    fetchUnreadNotificationCount()
      .then(({ data }) => setUnread(data.unread_count))
      .catch(() => {});
  }, []);

  const refreshStreak = useCallback(() => {
    fetchStreakSummary(todayLocalISO())
      .then(({ data }) => setStreak(data))
      // Left as null on failure so the chip simply doesn't render — a header is
      // never the right place to surface an error banner.
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshUnread();
    refreshStreak();
    window.addEventListener(NOTIFICATIONS_READ_EVENT, refreshUnread);
    window.addEventListener(STREAK_UPDATED_EVENT, refreshStreak);
    return () => {
      window.removeEventListener(NOTIFICATIONS_READ_EVENT, refreshUnread);
      window.removeEventListener(STREAK_UPDATED_EVENT, refreshStreak);
    };
  }, [location.pathname, refreshUnread, refreshStreak]);

  const isRoot = ROOT_PATHS.has(location.pathname);
  const title = resolveTitle(location.pathname);
  const streakDays = streak?.current_streak ?? null;

  return (
    <header className="page-header">
      {/* Three fixed columns, so the title stays optically centred whatever
          sits on either side of it.

          Left column: on a phone the side rail is hidden, so root pages carry
          the brand here. Deeper pages need the back arrow instead. On desktop
          the brand is hidden by CSS — the side rail already shows it, and
          rendering both put two logos across the top. */}
      <div className="page-header__side">
        {isRoot ? (
          <Link to="/home" className="page-header__brand" aria-label="Gullak home">
            <GullakMark size={26} />
            <span className="page-header__brand-name">Gullak</span>
          </Link>
        ) : (
          <button className="page-header__back" onClick={() => navigate(-1)} aria-label="Go back">
            <BackIcon />
          </button>
        )}
      </div>

      <h1 className="page-header__title">{title}</h1>

      <div className="page-header__actions">
        {streakDays !== null && (
          <Link
            to="/home"
            className={`page-header__streak${streakDays > 0 ? ' page-header__streak--active' : ''}`}
            title={`${streakDays} day streak`}
            aria-label={`${streakDays} day streak`}
          >
            <span className="page-header__streak-flame" aria-hidden="true">🔥</span>
            <span className="page-header__streak-count">{streakDays}</span>
          </Link>
        )}
        <Link to="/notifications" className="page-header__bell" aria-label="Notifications">
          <BellIcon />
          {unread > 0 && <span className="page-header__badge">{unread > 9 ? '9+' : unread}</span>}
        </Link>
      </div>
    </header>
  );
}

function BackIcon() {
  return <svg width="22" height="22" viewBox="0 0 24 24" fill="none"><path d="M15 5l-7 7 7 7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>;
}
function BellIcon() {
  return <svg width="22" height="22" viewBox="0 0 24 24" fill="none"><path d="M6 9a6 6 0 0 1 12 0c0 4 1.5 5.5 1.5 5.5H4.5S6 13 6 9Z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"/><path d="M9.5 17a2.5 2.5 0 0 0 5 0" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/></svg>;
}
