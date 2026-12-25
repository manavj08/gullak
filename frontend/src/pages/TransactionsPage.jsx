import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { fetchTransactions, exportTransactionsCsv, settleTransaction, fetchAccounts } from '../api/endpoints';
import { formatMoney, formatMoneyPrecise, categoryLabel } from '../utils/money';
import { Card, Spinner, EmptyState, Button, Banner, ErrorState } from '../components/ui';
import { getApiError } from '../utils/apiError';
import GullakMark from '../components/GullakMark';
import './TransactionsPage.css';

const FILTERS = [
  { value: '', label: 'All' },
  { value: 'income', label: 'Income' },
  { value: 'expense', label: 'Expense' },
  { value: 'lend', label: 'Lend' },
  { value: 'borrow', label: 'Borrow' },
  { value: 'transfer', label: 'Transfer' },
];

export default function TransactionsPage() {
  const navigate = useNavigate();
  const [txns, setTxns] = useState(null);
  const [filter, setFilter] = useState('');
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState('');
  const [loadError, setLoadError] = useState('');
  const [settlingId, setSettlingId] = useState(null);
  const [settleError, setSettleError] = useState('');
  const [accountNames, setAccountNames] = useState({});
  const [openId, setOpenId] = useState(null);

  // Transactions reference an account by id only, so names are looked up once.
  useEffect(() => {
    fetchAccounts({ is_archived: false })
      .then((res) => {
        const rows = res.data.results ?? res.data;
        setAccountNames(Object.fromEntries(rows.map((a) => [a.id, a.name])));
      })
      .catch(() => {});
  }, []);

  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const pageRef = useRef(1);

  // The API paginates at 20 per page. Without this the list silently stopped at
  // the 20 most recent transactions with nothing on screen to say so — older
  // entries looked as though they'd vanished.
  const load = (type) => {
    setTxns(null);
    setLoadError('');
    setHasMore(false);
    pageRef.current = 1;
    const params = { ordering: '-timestamp', page: 1 };
    if (type) params.type = type;
    fetchTransactions(params)
      .then((res) => {
        setTxns(res.data.results ?? res.data);
        setHasMore(Boolean(res.data.next));
      })
      .catch((err) => setLoadError(getApiError(err, 'Could not load your transactions.')));
  };

  const loadMore = async () => {
    setLoadingMore(true);
    try {
      const params = { ordering: '-timestamp', page: pageRef.current + 1 };
      if (filter) params.type = filter;
      const res = await fetchTransactions(params);
      const rows = res.data.results ?? res.data;
      pageRef.current += 1;
      setTxns((prev) => [...(prev || []), ...rows]);
      setHasMore(Boolean(res.data.next));
    } catch (err) {
      setLoadError(getApiError(err, 'Could not load more transactions.'));
    } finally {
      setLoadingMore(false);
    }
  };

  useEffect(() => { load(filter); }, [filter]);

  // Lend/borrow rows displayed "Unsettled" with no way to ever change it — the
  // settle endpoint existed but nothing called it. The row now updates in place
  // from the server's response, so the label flips immediately.
  const handleToggleSettled = async (txn) => {
    setSettleError('');
    setSettlingId(txn.id);
    try {
      const { data } = await settleTransaction(txn.id, !txn.settled);
      setTxns((prev) => (prev || []).map((t) => (t.id === txn.id ? { ...t, settled: data.settled } : t)));
    } catch (err) {
      setSettleError(getApiError(err, 'Could not update that transaction.'));
    } finally {
      setSettlingId(null);
    }
  };

  const handleExport = async () => {
    setExportError(''); setExporting(true);
    try {
      const params = {};
      if (filter) params.type = filter;
      const response = await exportTransactionsCsv(params);
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'text/csv' }));
      const link = document.createElement('a');
      link.href = url;
      const match = /filename="(.+)"/.exec(response.headers['content-disposition'] || '');
      link.download = match ? match[1] : 'gullak_transactions.csv';
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      setExportError('Could not export transactions. Try again.');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="transactions-page">
      <div className="filter-row" role="group" aria-label="Filter by transaction type">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            type="button"
            className={`filter-chip${filter === f.value ? ' active' : ''}`}
            onClick={() => setFilter(f.value)}
            aria-pressed={filter === f.value}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="transactions-page__actions">
        <Button variant="secondary" size="sm" onClick={handleExport} disabled={exporting || txns === null}>
          {exporting ? 'Exporting…' : 'Export CSV'}
        </Button>
      </div>

      {exportError && <Banner tone="warn">{exportError}</Banner>}
      {settleError && <Banner tone="warn">{settleError}</Banner>}

      {loadError ? (
        <ErrorState message={loadError} onRetry={() => load(filter)} />
      ) : txns === null ? (
        <Spinner label="Loading transactions" />
      ) : txns.length === 0 ? (
        <EmptyState
          icon={<GullakMark size={56} />}
          title="No transactions"
          message={filter ? `No ${filter} transactions yet.` : 'Nothing logged yet — add your first transaction.'}
          action={<Button onClick={() => navigate('/add')}>Add transaction</Button>}
        />
      ) : (
        <Card className="txn-list">
          {txns.map((t) => {
            const isSettleable = t.type === 'lend' || t.type === 'borrow';
            const isOpen = openId === t.id;
            return (
              <div className={`txn-row${isOpen ? ' txn-row--open' : ''}`} key={t.id}>
                <button
                  type="button"
                  className="txn-row__summary"
                  onClick={() => setOpenId(isOpen ? null : t.id)}
                  aria-expanded={isOpen}
                >
                  <span className="txn-row__main">
                    <span className="txn-row__note">{t.note || categoryLabel(t.category)}</span>
                    <span className="txn-row__meta">
                      <span className={`txn-type-badge txn-type-badge--${t.type}`}>{t.type}</span>
                      {' · '}{new Date(t.timestamp).toLocaleDateString()}
                      {/* Who the money was with is the first thing you want to
                          see on a loan row, so it sits in the summary line. */}
                      {isSettleable && t.counterparty
                        ? ` · ${t.type === 'lend' ? 'to' : 'from'} ${t.counterparty}`
                        : ''}
                      {isSettleable ? (t.settled ? ' · Settled' : ' · Unsettled') : ''}
                    </span>
                  </span>
                  <span className={`txn-row__amount txn-row__amount--${signClass(t.type)}`}>
                    {sign(t.type)}{formatMoney(t.amount)}
                  </span>
                  <span className={`txn-row__chevron${isOpen ? ' txn-row__chevron--open' : ''}`} aria-hidden="true">
                    <ChevronIcon />
                  </span>
                </button>

                {isOpen && (
                  <dl className="txn-detail">
                    <div><dt>Amount</dt><dd>{formatMoneyPrecise(t.amount)}</dd></div>
                    <div><dt>Type</dt><dd>{TYPE_LABEL[t.type] || t.type}</dd></div>
                    {isSettleable && (
                      <div>
                        <dt>{t.type === 'lend' ? 'Lent to' : 'Borrowed from'}</dt>
                        <dd>{t.counterparty || <span className="muted">Not recorded</span>}</dd>
                      </div>
                    )}
                    <div><dt>Account</dt><dd>{accountNames[t.account] || '—'}</dd></div>
                    {!isSettleable && <div><dt>Category</dt><dd>{categoryLabel(t.category)}</dd></div>}
                    <div>
                      <dt>Date</dt>
                      <dd>{new Date(t.timestamp).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</dd>
                    </div>
                    {isSettleable && (
                      <div><dt>Status</dt><dd>{t.settled ? 'Settled' : 'Not settled yet'}</dd></div>
                    )}
                    {t.note && <div><dt>Note</dt><dd>{t.note}</dd></div>}
                    {isSettleable && (
                      <div className="txn-detail__action">
                        <Button
                          size="sm" variant="secondary"
                          onClick={() => handleToggleSettled(t)}
                          disabled={settlingId === t.id}
                        >
                          {settlingId === t.id
                            ? 'Saving…'
                            : t.settled ? 'Mark as unsettled' : 'Mark as settled'}
                        </Button>
                      </div>
                    )}
                  </dl>
                )}
              </div>
            );
          })}
        </Card>
      )}

      {hasMore && !loadError && (
        <div className="transactions-page__more">
          <Button variant="secondary" onClick={loadMore} disabled={loadingMore}>
            {loadingMore ? 'Loading…' : 'Load older transactions'}
          </Button>
        </div>
      )}
    </div>
  );
}

const TYPE_LABEL = {
  income: 'Income', expense: 'Expense', lend: 'Lend', borrow: 'Borrow', transfer: 'Transfer',
};

function ChevronIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
      <path d="M6 9l6 6 6-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function sign(type) {
  return ['income', 'borrow'].includes(type) ? '+' : ['expense', 'lend'].includes(type) ? '−' : '';
}
function signClass(type) {
  return ['income', 'borrow'].includes(type) ? 'positive' : ['expense', 'lend'].includes(type) ? 'negative' : 'neutral';
}
