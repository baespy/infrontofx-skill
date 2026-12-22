# Harden

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Designs that only work with perfect data aren't production-ready. Harden the interface against the inputs, errors, language, and server conditions that real players will throw at it.

## Assess Hardening Needs

Identify weaknesses and edge cases:

1. **Test with extreme inputs**:
   - Very long text (names, descriptions, titles)
   - Very short text (empty, single character)
   - Special characters (emoji, quotes, `<` in player names)
   - Large numbers (millions, billions)
   - Many items (1000+ list items, 50+ options)
   - No data (empty states)

2. **Test error scenarios**:
   - Slow or missing server reply
   - Server refusal (not enough money, out of stock, too far, cooldown)
   - Validation errors
   - Permission errors
   - Throttling
   - Concurrent operations

3. **Test language**:
   - Long Thai names and lines without spaces
   - Thai mixed with English and numbers
   - Number formats (one `toLocaleString` format per page)
   - Currency wording

Designs that only work with perfect data aren't production-ready.

## Hardening Dimensions

Systematically improve resilience:

### Text Overflow & Wrapping

**Long text handling**:
```css
.truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.line-clamp {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.wrap {
  word-wrap: break-word;
  overflow-wrap: break-word;
  hyphens: auto;
}
```

**Flex/Grid overflow**:
```css
.flex-item {
  min-width: 0;
  overflow: hidden;
}

.grid-item {
  min-width: 0;
  min-height: 0;
}
```

**Text sizing**:
- Size with `calc(N * var(--px))`
- Set minimum readable sizes (11 or larger for information)
- Ensure containers expand with text

### Thai and player text

- `line-height: 1.35` or more on every line that can hold Thai, no letter-spacing
- Test Thai lines without spaces for wrapping
- Player and item names go into the page with `textContent`, never `innerHTML`
- Number formatting:

```javascript
new Intl.NumberFormat("en-US").format(1234567);
```

### Error Handling

**Server replies**:
- Show a busy state until the reply arrives
- Time out and release the button if no reply comes
- Player error messages go through the server notify on the Lua side, not a toast inside the page

**Form validation errors**:
- Inline errors near fields
- Clear, specific messages
- Suggest corrections
- Don't block submission unnecessarily
- Preserve user input on error

**Refusals from the server**:
- Show the reason on the disabled control when it is known before the click
- Keep the page in a usable state after a refused action

**Graceful degradation**:
- Missing images fall back to a placeholder
- A missing or empty field in the payload does not break the page

### Edge Cases & Boundary Conditions

**Empty states**:
- No items in list
- No search results
- No notifications
- No data to display
- Provide clear next action

**Loading states**:
- Initial load
- Pagination load
- Refresh
- Show what's loading ("กำลังโหลดรายการ")
- Time estimates for long operations

**Large datasets**:
- Pagination or virtual scrolling
- Search/filter capabilities
- Performance optimization
- Don't load all 10,000 items at once

**Concurrent operations**:
- Prevent double-submission (disable button while loading)
- Handle race conditions
- The server decides every value; the page shows what it replies
- Conflict resolution

**Interrupted gestures** (custom sliders, drag surfaces, scrollable control strips):
- A second mouse button lands mid-drag: the first drag keeps its pointer or ends cleanly, never jumps to the new one
- The gesture is cancelled (`pointercancel`), capture is lost (`lostpointercapture`), the pointer is released outside the control, or the page loses focus or closes mid-drag: clear the dragging state and release capture
- After each of these, the next click or drag works without a reload

**Permission states**:
- No permission to view
- No permission to edit
- Read-only mode
- Clear explanation of why

**CEF compatibility**:
- The oldest target is Chromium 103: no `:popover-open`, `@starting-style`, or View Transitions there
- Fallbacks for unsupported CSS
- Feature detection (not browser detection)

### Input Validation & Sanitization

**Client-side validation**:
- Required fields
- Format and range validation (whole positive amounts)
- Length limits

**Server-side validation** (always):
- Never trust the page: the Lua server validates every payload
- Rate limiting

**Constraint handling**:
```html
<input 
  type="text"
  maxlength="100"
  pattern="[A-Za-z0-9]+"
  required
/>
<small>
  Letters and numbers only, up to 100 characters
</small>
```

### Input Resilience

**Keyboard**:
- ESC closes the open dialog first, then the page
- `Tab` is drawn or blocked, never left on the browser default

**Not colour alone**:
- Provide a second visual cue for every state

### Performance Resilience

**Slow replies**:
- Skeleton or busy state
- No duplicate requests while one is pending

**Memory leaks**:
- Clean up event listeners
- Remove `message` listeners added per open
- Clear timers/intervals
- Drop replies that arrive after the page closed

**Throttling & Debouncing**:
```javascript
const debouncedSearch = debounce(handleSearch, 300);

const throttledScroll = throttle(handleScroll, 100);
```

## Testing Strategies

**Screenshot testing**:
- One scenario entry each for longest text, many items, no items, busy, failed, not allowed
- `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>`

**In game** (the owner):
- Spam click, ESC mid-action, reopen, two players on the same stock

**Avoid**:
- Assume perfect input (validate everything)
- Ignore long Thai text
- Leave error messages generic ("Error occurred")
- Forget the no-reply case
- Trust client-side validation alone
- Use fixed widths for text
- Assume English-length text
- Block entire interface when one component errors

## Verify Hardening

Test thoroughly with edge cases:

- **Long text**: Try names with 100+ characters
- **Emoji**: Use emoji in all text fields
- **Thai**: Test long Thai names and tone marks
- **No reply**: Leave a callback unanswered
- **Large datasets**: Test with 1000+ items
- **Concurrent actions**: Click submit 10 times rapidly
- **Interrupted gestures**: Release outside the control, press ESC mid-drag; then drag again
- **Errors**: Force server refusals, test all error states
- **Empty**: Remove all data, test empty states

For gestures, say what produced the evidence (ui-shot scenario, in-game test) and name what stayed untested.

When edge cases are covered, hand off to `references/impeccable/polish.md` for the final pass.
