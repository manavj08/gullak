import { useEffect, useRef, useState } from 'react';
import './LoadingAnimation.css';

// Waits this long before showing anything. A cached page load resolves in well
// under this, so fast navigations stay clean instead of flashing an animation
// for 80ms — the loader only appears when something genuinely takes a moment.
const APPEAR_DELAY_MS = 220;

/**
 * The branded loading state: the Gullak intro animation on a loop.
 *
 * Falls back to a plain CSS ring if the video can't play (missing file,
 * unsupported codec, autoplay blocked, reduced-motion). A loading indicator
 * that renders nothing would look like a hung screen, so the fallback is not
 * optional.
 */
export default function LoadingAnimation({ label = 'Loading…', compact = false }) {
  const [visible, setVisible] = useState(false);
  const [useFallback, setUseFallback] = useState(false);
  const videoRef = useRef(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setVisible(true), APPEAR_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (!visible || useFallback) return;
    const video = videoRef.current;
    if (!video) return;
    const attempt = video.play();
    if (attempt && typeof attempt.catch === 'function') {
      attempt.catch(() => setUseFallback(true));
    }
  }, [visible, useFallback]);

  if (!visible) {
    // Reserve the space so the page doesn't jump when the loader appears.
    return <div className={`loading${compact ? ' loading--compact' : ''}`} aria-hidden="true" />;
  }

  return (
    <div
      className={`loading${compact ? ' loading--compact' : ''}`}
      role="status"
      aria-live="polite"
    >
      {useFallback ? (
        <div className="loading__ring" aria-hidden="true" />
      ) : (
        <div className="loading__tile">
          <video
            ref={videoRef}
            className="loading__video"
            src="/gullak-intro.mp4"
            poster="/gullak-intro-poster.jpg"
            muted
            loop
            playsInline
            autoPlay
            preload="auto"
            aria-hidden="true"
            onError={() => setUseFallback(true)}
          />
        </div>
      )}
      <p className="loading__label">{label}</p>
    </div>
  );
}
