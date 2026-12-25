// Small cross-component notifications for state the header mirrors but doesn't own.
//
// Kept out of the components themselves so no file exports both a component and
// plain functions — that combination breaks Vite's fast refresh, which makes hot
// reloading behave unpredictably while presenting.

// Opening the Notifications page marks items read on the server. The header
// badge only re-read its count on route change, so it kept showing the stale
// number until the user navigated away.
export const NOTIFICATIONS_READ_EVENT = 'gullak:notifications-read';

// The header shows the streak too, so a check-in on Home has to tell it to
// re-read — otherwise the number sits one behind until the next navigation.
export const STREAK_UPDATED_EVENT = 'gullak:streak-updated';

export function announceNotificationsRead() {
  window.dispatchEvent(new Event(NOTIFICATIONS_READ_EVENT));
}

export function announceStreakUpdated() {
  window.dispatchEvent(new Event(STREAK_UPDATED_EVENT));
}
