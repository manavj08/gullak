// First-run setup steps.
//
// Completion is *derived from real data*, never stored as its own checklist —
// so a step ticks itself the moment the user does the thing, whether they did
// it from the welcome screen, the bottom nav, or on another device. The only
// thing persisted server-side is whether they've dismissed the prompt
// (`user.onboarding_dismissed`).

export const ONBOARDING_STEPS = [
  {
    key: 'account',
    title: 'Add your first account',
    body: "A UPI wallet, bank account, cash — wherever your money actually sits. Everything else builds on this.",
    cta: 'Add an account',
    to: '/accounts/new',
    isDone: ({ accounts }) => accounts.some((a) => a.category !== 'gullak'),
  },
  {
    key: 'gullak',
    title: 'Put something in your Gullak',
    body: 'Block a little money aside from an account. It stays yours — you can pull it back in an emergency.',
    cta: 'Open my Gullak',
    // Resolved at render time: the Gullak account's own detail page is where
    // blocking happens, and its id differs per user.
    to: ({ accounts }) => {
      const gullak = accounts.find((a) => a.category === 'gullak');
      return gullak ? `/accounts/${gullak.id}` : '/accounts';
    },
    isDone: ({ gullakTotal }) => Number(gullakTotal || 0) > 0,
  },
  {
    key: 'goal',
    title: 'Set a savings goal',
    body: 'Something you\u2019re saving towards — a phone, a trip, an emergency fund. Then allocate your Gullak to it.',
    cta: 'Create a goal',
    to: '/goals',
    isDone: ({ goals }) => goals.length > 0,
  },
];

/**
 * @param {{accounts: Array, goals: Array, gullakTotal: number|string}} data
 * @returns {{steps: Array, doneCount: number, total: number, complete: boolean}}
 */
export function evaluateOnboarding(data) {
  const steps = ONBOARDING_STEPS.map((step) => ({
    ...step,
    href: typeof step.to === 'function' ? step.to(data) : step.to,
    done: step.isDone(data),
  }));
  const doneCount = steps.filter((s) => s.done).length;
  return {
    steps,
    doneCount,
    total: steps.length,
    complete: doneCount === steps.length,
  };
}

/**
 * Whether this account still looks untouched — used to decide if a first-time
 * user should be taken to the welcome screen rather than dropped on Home.
 */
export function isFreshAccount(data) {
  return evaluateOnboarding(data).doneCount === 0;
}
