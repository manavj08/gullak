// Whether the branded intro animation should play on this app load.
//
// Kept out of SplashScreen.jsx so that file only exports a component — mixing
// components and plain functions in one module breaks Vite's fast refresh.

const STORAGE_KEY = 'gullak_intro_played';

/**
 * Plays once per browser, not once per tab: the flag lives in localStorage, so
 * a reload or a new tab mid-demo won't replay 8 seconds of animation.
 *
 * Append `?intro=1` to the URL to force it to play again — useful for
 * rehearsing, or for showing the intro deliberately during a presentation
 * without having to clear site data.
 */
export function shouldShowIntro() {
  try {
    if (new URLSearchParams(window.location.search).get('intro') === '1') return true;
    return !localStorage.getItem(STORAGE_KEY);
  } catch {
    // Private mode / storage disabled: skip rather than risk replaying forever.
    return false;
  }
}

export function markIntroPlayed() {
  try {
    localStorage.setItem(STORAGE_KEY, '1');
  } catch {
    /* non-fatal */
  }
}
