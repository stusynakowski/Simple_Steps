import type { ButtonHTMLAttributes } from 'react';
import { useHoverTip } from './useHoverTip';

/**
 * A button with the app's hover label (useHoverTip) in place of the browser's
 * `title` tooltip, so every header and title-bar button labels itself the way
 * the step menus do.
 */
export default function TipButton({ tip, onMouseEnter, onMouseLeave, onMouseDown, onFocus, onBlur, ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { tip: string }) {
  const { tipProps, tip: label } = useHoverTip(tip);
  return (
    <>
      <button
        type="button"
        {...props}
        onMouseEnter={(e) => { tipProps.onMouseEnter(e); onMouseEnter?.(e); }}
        onMouseLeave={(e) => { tipProps.onMouseLeave(); onMouseLeave?.(e); }}
        onMouseDown={(e) => { tipProps.onMouseDown(); onMouseDown?.(e); }}
        onFocus={(e) => { tipProps.onFocus(e); onFocus?.(e); }}
        onBlur={(e) => { tipProps.onBlur(); onBlur?.(e); }}
      />
      {label}
    </>
  );
}
