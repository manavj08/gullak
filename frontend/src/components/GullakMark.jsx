import logo from '../assets/gullak-logo.png';
import './GullakMark.css';

/**
 * The Gullak brand mark.
 *
 * Kept as a component (rather than an <img> at each call site) so every screen
 * picks up a logo change from one place. The prop shape is unchanged from the
 * old inline SVG version, so existing call sites keep working.
 *
 * `mono` renders a flat white silhouette for use on dark/coloured surfaces —
 * the artwork is a fixed terracotta illustration and can't be recoloured the
 * way the old SVG could.
 */
export default function GullakMark({ size = 32, mono = false, color, className = '' }) {
  // Back-compat: the old API recoloured via `color`. Any light colour now maps
  // to the mono silhouette so the Accounts page's white-on-navy card still reads.
  const isMono = mono || color === '#fff' || color === 'white';

  return (
    <img
      src={logo}
      alt=""
      aria-hidden="true"
      width={size}
      height={size}
      className={`gullak-mark${isMono ? ' gullak-mark--mono' : ''} ${className}`.trim()}
      draggable="false"
    />
  );
}
