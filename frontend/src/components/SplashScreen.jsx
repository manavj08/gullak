import { useCallback, useEffect, useRef, useState } from 'react';
import { markIntroPlayed } from '../utils/intro';
import './SplashScreen.css';

// The animation runs ~7.9s. If the file 404s, the codec is unsupported, or the
// browser blocks autoplay and never fires `ended`, this dismisses the splash
// anyway. Nothing here is ever allowed to trap the user on a black screen.
const FAILSAFE_MS = 9000;
const FADE_MS = 400; // matches the CSS transition

export default function SplashScreen({ onDone }) {
  const videoRef = useRef(null);
  const doneRef = useRef(false);
  const fadeTimerRef = useRef(null);
  const [leaving, setLeaving] = useState(false);

  // One exit path for every way this can end: video finished, video errored,
  // autoplay refused, failsafe elapsed, or the user tapped Skip.
  const finish = useCallback(() => {
    if (doneRef.current) return;
    doneRef.current = true;
    markIntroPlayed();
    setLeaving(true);
    fadeTimerRef.current = window.setTimeout(onDone, FADE_MS);
  }, [onDone]);

  useEffect(() => {
    // Reset on (re)mount. React's StrictMode mounts, cleans up, then mounts
    // again in development; a guard left set to true by the first cleanup made
    // every exit path — including the Skip button — silently do nothing.
    doneRef.current = false;

    const failsafe = window.setTimeout(finish, FAILSAFE_MS);
    const video = videoRef.current;

    if (video) {
      video.addEventListener('ended', finish);
      video.addEventListener('error', finish);
      // Muted + playsInline satisfies mobile autoplay policies. If a browser
      // still refuses, the rejected promise lands here and we skip ahead.
      const attempt = video.play();
      if (attempt && typeof attempt.catch === 'function') attempt.catch(finish);
    } else {
      finish();
    }

    return () => {
      window.clearTimeout(failsafe);
      // Clear the pending fade rather than poisoning doneRef — that's what
      // stops a late timer calling onDone after unmount.
      if (fadeTimerRef.current) window.clearTimeout(fadeTimerRef.current);
      if (video) {
        video.removeEventListener('ended', finish);
        video.removeEventListener('error', finish);
      }
    };
  }, [finish]);

  return (
    <div
      className={`splash${leaving ? ' splash--leaving' : ''}`}
      role="presentation"
      onClick={finish}
    >
      <video
        ref={videoRef}
        className="splash__video"
        src="/gullak-intro.mp4"
        poster="/gullak-intro-poster.jpg"
        muted
        playsInline
        autoPlay
        preload="auto"
        aria-hidden="true"
      />
      <p className="splash__wordmark">Gullak</p>
      <button
        type="button"
        className="splash__skip"
        onClick={(e) => { e.stopPropagation(); finish(); }}
      >
        Skip
      </button>
    </div>
  );
}
