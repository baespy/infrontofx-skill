# Optimize

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Performance is a feature. Identify the actual bottleneck for THIS interface, fix it, then measure. Don't optimize what isn't slow.

## Assess Performance Issues

Understand current performance and identify problems:

1. **Measure current state**:
   - **Runtime performance**: Frame rate with the page open, memory usage, CPU usage (measure with `perf-forge/SKILL.md`)
   - **Idle cost**: What still runs while the page is closed
   - **Weight**: Size of scripts, styles, fonts, images
   - **Messages**: How often Lua sends `SendNUIMessage`, and how large

2. **Identify bottlenecks**:
   - What's slow? (Opening? Interactions? Animations?)
   - What's causing it? (Large images? Expensive JavaScript? Layout thrashing? Too many messages?)
   - How bad is it? (Perceivable? Annoying? Blocking?)
   - Who's affected? (All players? Weak PCs? Only with many items?)

Measure before and after. Optimizing without a measurement spends effort on things that do not matter.

## Optimization Strategy

Create systematic improvement plan:

### Loading Performance

**Optimize Images**:
- Use WebP
- Proper sizing (don't load 3000px image for 300px display)
- `loading="lazy"` for long item lists
- All files local, listed in `files`

**Reduce JavaScript**:
- Remove unused code and dependencies

**Optimize CSS**:
- Remove unused CSS
- Use CSS containment for independent regions

**Optimize Fonts**:
- Local files, fetched with `node ui-forge/scripts/get-font.mjs`
- Limit font weights loaded

### Rendering Performance

**Avoid Layout Thrashing**: the first loop below is bad (read and write in turn), the second is good (batch reads, then batch writes).
```javascript
elements.forEach(el => {
  const height = el.offsetHeight;
  el.style.height = height * 2;
});

const heights = elements.map(el => el.offsetHeight);
elements.forEach((el, i) => {
  el.style.height = heights[i] * 2;
});
```

**Optimize Rendering**:
- Use CSS `contain` property for independent regions
- Minimize DOM depth (flatter is faster)
- Reduce DOM size (fewer elements)
- Use `content-visibility: auto` for long lists
- Virtual scrolling for very long lists

**Reduce Paint & Composite**:
- Use `transform` and `opacity` for reliable movement, but allow blur, filters, masks, clip paths, shadows, and color shifts when they create meaningful polish
- Avoid casual animation of layout-driving properties (`width`, `height`, `top`, `left`, margins)
- Use `will-change` sparingly for known expensive operations
- Bound expensive paint areas for blur/filter/shadow effects (smaller and isolated is faster); no full-screen `backdrop-filter`

### Animation Performance

**GPU Acceleration**: the first rule below runs on the GPU (fast), the second on the CPU (slow).
```css
.animated {
  transform: translateX(100px);
  opacity: 0.5;
}

.animated {
  left: 100px;
  width: 300px;
}
```

**Smooth 60fps**:
- Target 16ms per frame (60fps)
- Use `requestAnimationFrame` for JS animations
- Debounce/throttle scroll handlers
- Use CSS animations when possible; stop every loop and timer when the page closes
- Avoid long-running JavaScript during animations

### Framework Optimization

- Minimize re-renders
- Update text and classes on existing nodes instead of rebuilding lists
- Memoize computed values
- Debounce expensive operations

### Message Optimization

- Send only what changed, not the whole list every tick
- Send HUD values only when they differ
- Lua side: see `perf-forge/SKILL.md`

## Performance Monitoring

**Tools to use**:
- `perf-forge/SKILL.md` and its NUI idle measure
- Chrome DevTools Performance panel, or the FiveM NUI devtools

**Key metrics**:
- Frame time with the page open and closed
- Work while hidden (target none)
- Messages per second

Measure in the game on the owner's machine; desktop Chrome alone isn't representative.

**Avoid**:
- Optimize without measuring (premature optimization)
- Sacrifice readability for performance
- Break functionality while optimizing
- Use `will-change` everywhere (creates new layers, uses memory)
- Optimize micro-optimizations while ignoring major issues (optimize the biggest bottleneck first)
- Forget about weak PCs running the game at the same time

## Verify Improvements

Test that optimizations worked:

- **Before/after metrics**: Compare the same measure
- **No regressions**: Ensure functionality still works
- **Player perception**: Does it *feel* faster?

When the numbers move, hand off to `references/impeccable/polish.md` for the final pass.
