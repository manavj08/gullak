import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import SplashScreen from './SplashScreen';
import { shouldShowIntro } from '../utils/intro';

// If the session check hasn't resolved this long after the animation ends,
// stop waiting and let the router sort it out. A backend that's down must not
// leave anyone staring at a splash screen.
const AUTH_WAIT_CEILING_MS = 4000;

/**
 * Plays the intro once, then hands the user off to wherever they actually
 * belong instead of dropping them wherever the app happened to boot.
 *
 * The animation doubles as the boot loader: it holds until the session check
 * has finished, so nobody sees the landing page flash before being redirected
 * to Home.
 */
export default function IntroGate() {
  const { user, loading, locked } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [showIntro, setShowIntro] = useState(shouldShowIntro);
  const [animationDone, setAnimationDone] = useState(false);
  const [waitedLongEnough, setWaitedLongEnough] = useState(false);
  const routedRef = useRef(false);

  const handleAnimationDone = useCallback(() => setAnimationDone(true), []);

  // Start the ceiling clock only once the animation is out of the way.
  useEffect(() => {
    if (!animationDone) return undefined;
    const timer = window.setTimeout(() => setWaitedLongEnough(true), AUTH_WAIT_CEILING_MS);
    return () => window.clearTimeout(timer);
  }, [animationDone]);

  useEffect(() => {
    if (!showIntro || !animationDone || routedRef.current) return;
    // Hold the splash while the session is still being checked, unless we've
    // already waited too long.
    if (loading && !waitedLongEnough) return;

    routedRef.current = true;

    // Only redirect from the app's entry route. A deep link — a shared
    // settlement, a QR scan — must survive the intro untouched.
    if (location.pathname === '/') {
      if (user && locked && user.has_mpin) {
        navigate('/unlock', { replace: true });
      } else if (user) {
        navigate('/home', { replace: true });
      }
      // No session: the landing page is the right place to be, so stay put.
      // Its Sign in / Get started buttons take it from there.
    }

    setShowIntro(false);
  }, [showIntro, animationDone, loading, waitedLongEnough, user, locked, location.pathname, navigate]);

  if (!showIntro) return null;
  return <SplashScreen onDone={handleAnimationDone} />;
}
