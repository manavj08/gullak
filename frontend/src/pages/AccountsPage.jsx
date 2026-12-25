import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchAccounts, fetchGullakSummary } from '../api/endpoints';
import { formatMoney, accountCategoryLabel } from '../utils/money';
import { Card, Spinner, EmptyState, Button, ErrorState } from '../components/ui';
import { getApiError } from '../utils/apiError';
import GullakMark from '../components/GullakMark';
import './AccountsPage.css';

const CATEGORY_ORDER = ['daily_transaction', 'savings', 'revenue_generation', 'loan_debt'];

export default function AccountsPage() {
  const [accounts, setAccounts] = useState(null);
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState('');

  const load = () => {
    setError('');
    setAccounts(null);
    Promise.all([fetchAccounts({ is_archived: false }), fetchGullakSummary()])
      .then(([accountsRes, summaryRes]) => {
        setAccounts(accountsRes.data.results ?? accountsRes.data);
        setSummary(summaryRes.data);
      })
      .catch((err) => setError(getApiError(err, 'Could not load your accounts.')));
  };

  useEffect(() => { load(); }, []);

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (accounts === null || summary === null) return <Spinner label="Loading accounts" />;

  const gullak = accounts.find((a) => a.category === 'gullak');
  const otherAccounts = accounts.filter((a) => a.category !== 'gullak');

  if (otherAccounts.length === 0) {
    return (
      <div className="accounts-page">
        <NetWorthCard summary={summary} />
        {gullak && <GullakCard account={gullak} />}
        <EmptyState
          icon={<GullakMark size={56} />}
          title="No accounts yet"
          message="Add your first account — a UPI wallet, savings account, investment, or credit card."
          action={<Link to="/accounts/new"><Button>Add an account</Button></Link>}
        />
      </div>
    );
  }

  const grouped = CATEGORY_ORDER.map((cat) => ({
    cat,
    items: otherAccounts.filter((a) => a.category === cat),
  })).filter((g) => g.items.length > 0);

  return (
    <div className="accounts-page">
      <div className="accounts-page__head">
        <Link to="/accounts/new"><Button size="sm">+ Add account</Button></Link>
      </div>

      <NetWorthCard summary={summary} />

      {gullak && <GullakCard account={gullak} />}

      {grouped.map((group) => (
        <section key={group.cat} className="accounts-group">
          <h2>{accountCategoryLabel(group.cat)}</h2>
          <div className="accounts-grid">
            {group.items.map((a) => <AccountTile key={a.id} account={a} />)}
          </div>
        </section>
      ))}
    </div>
  );
}

// Everything you own minus everything you owe: spendable balances, money set
// aside in the Gullak, investments at current value, less outstanding debt.
function NetWorthCard({ summary }) {
  return (
    <Card className="net-worth-card">
      <p className="net-worth-card__label">Total net worth</p>
      <p className="net-worth-card__amount">{formatMoney(summary.net_worth)}</p>
      <p className="net-worth-card__sub">
        Includes {formatMoney(summary.gullak_total)} saved in your Gullak
      </p>
    </Card>
  );
}

function GullakCard({ account }) {
  return (
    <Link to={`/accounts/${account.id}`} className="gullak-account-link">
      <Card className="gullak-account-card">
        <GullakMark size={30} mono />
        <div className="gullak-account-card__text">
          <p className="gullak-account-card__label">Gullak</p>
          <p className="gullak-account-card__amount">{formatMoney(account.unblock_balance)}</p>
        </div>
        <ChevronIcon />
      </Card>
    </Link>
  );
}

function AccountTile({ account: a }) {
  return (
    <Link to={`/accounts/${a.id}`} className="account-tile-link">
      <Card className="account-tile">
        <p className="account-tile__type">{a.account_type}</p>
        <p className="account-tile__name">{a.name}</p>
        <div className="account-tile__figures">{renderFigures(a)}</div>
      </Card>
    </Link>
  );
}

function renderFigures(a) {
  if (a.is_block_capable) {
    // Total first, then the split beneath it. `gullak_saved` is derived from the
    // ledger — the account's own block_balance column is always zero, because
    // blocking physically moves the money into the Gullak account.
    return (
      <>
        <p className="figure figure--total">{formatMoney(a.total_balance)}</p>
        <div className="figure-split">
          <span className="figure-split__row">
            <span className="figure-split__dot figure-split__dot--available" />
            <span className="figure-split__label">Available</span>
            <span className="figure-split__value">{formatMoney(a.unblock_balance)}</span>
          </span>
          <span className="figure-split__row">
            <span className="figure-split__dot figure-split__dot--saved" />
            <span className="figure-split__label">Saved</span>
            <span className="figure-split__value">{formatMoney(a.gullak_saved)}</span>
          </span>
        </div>
      </>
    );
  }
  if (a.category === 'revenue_generation') {
    return <p className="figure figure--block">{formatMoney(a.current_value)}</p>;
  }
  if (a.category === 'loan_debt') {
    return <p className="figure figure--warn">{formatMoney(a.amount_owed)} owed</p>;
  }
  return null;
}

function ChevronIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
      <path d="M9 6l6 6-6 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
