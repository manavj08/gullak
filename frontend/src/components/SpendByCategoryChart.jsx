import { useEffect, useState } from 'react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Cell } from 'recharts';
import { fetchSpendByCategory } from '../api/endpoints';
import { formatMoney, formatMoneyPrecise } from '../utils/money';
import { Card, Spinner, Banner } from './ui';
import './SpendByCategoryChart.css';

// One consistent color per category, cycling if more categories appear later.
const PALETTE = ['#2C5F8A', '#1F8A5F', '#C0552E', '#8A5FA6', '#A67C1F', '#5C6A64'];

// Mirrors the Net Worth chart's ranges. The endpoint already accepted a `days`
// parameter, but the value was hardcoded to 30 and nothing could change it.
const RANGE_OPTIONS = [
  { label: '30d', days: 30 },
  { label: '90d', days: 90 },
  { label: '1y', days: 365 },
];

export default function SpendByCategoryChart() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError('');
    fetchSpendByCategory(days)
      .then(({ data: rows }) => {
        if (cancelled) return;
        setData(rows.map((r) => ({ category: r.category, amount: Number(r.amount) })));
      })
      .catch(() => {
        if (cancelled) return;
        setError('Could not load spend by category.');
        setData([]);
      });
    return () => { cancelled = true; };
  }, [days]);

  const total = data ? data.reduce((sum, r) => sum + r.amount, 0) : 0;

  return (
    <Card className="spend-category-chart">
      <div className="spend-category-chart__head">
        <div>
          <p className="spend-category-chart__title">Spend by Category</p>
          <p className="spend-category-chart__sub">
            {days === 365 ? 'Last 12 months' : `Last ${days} days`}
          </p>
        </div>
        <div className="spend-category-chart__range">
          {RANGE_OPTIONS.map((opt) => (
            <button
              key={opt.days} type="button"
              className={`spend-category-chart__range-btn${days === opt.days ? ' active' : ''}`}
              onClick={() => setDays(opt.days)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {error && <Banner tone="warn">{error}</Banner>}

      {data === null ? (
        <Spinner label="Loading spend by category" compact />
      ) : data.length === 0 ? (
        <p className="spend-category-chart__empty">
          No expenses logged in {days === 365 ? 'the last 12 months' : `the last ${days} days`}.
        </p>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={Math.max(120, data.length * 34)}>
            <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, left: 0, bottom: 0 }}>
              <XAxis type="number" hide />
              <YAxis
                type="category" dataKey="category" width={90}
                tick={{ fontSize: 12, fill: '#1E2A28' }} tickLine={false} axisLine={false}
              />
              <Tooltip
                formatter={(value) => [formatMoneyPrecise(value), 'Spent']}
                contentStyle={{ borderRadius: 10, borderColor: '#E8E2D3', fontSize: 13 }}
                cursor={{ fill: '#F3EEE2' }}
              />
              <Bar dataKey="amount" radius={[0, 6, 6, 0]} barSize={18}>
                {data.map((entry, i) => (
                  <Cell key={entry.category} fill={PALETTE[i % PALETTE.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="spend-category-chart__total">Total: {formatMoney(total)}</p>
        </>
      )}
    </Card>
  );
}
