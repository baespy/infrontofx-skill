# HTTP And Files

Server-side web requests, endpoints and saved files. Secrets and exposure: `skills/common/server-hardening.md`. Facts read from the FiveM source.

## Calling A Service

- Put your own timer around every request: a silent server can hold `PerformHttpRequestAwait` for ever.
- Status `0` and your own timeout mean unknown, not failed. A payment or grant is retried only with a request id that stays the same.
- For 400 and above `body` is `nil`; the text is in the fourth argument (`HTTP 429: ...`). Headers are empty, so use a fixed backoff.
- Send text only: the body ends at the first NUL byte. Base64 for pictures.
- Use the final address for a POST: a redirect drops the body.
- Lower-case header names before reading them.
- An `https` answer alone never grants value and is never passed to `load()`.

## Answering (`SetHttpHandler`)

- Exactly one answer on every path, errors included. `writeHead` comes right before `send`, after the slow work.
- Refuse a request without `Content-Length`, cap it, and check the method, path and token before the body.
- `setDataHandler` fires once with the whole body and never without one. Decode, check for `nil`, wrap the work in `pcall`.
- Throttle inside the handler: everything behind a local proxy skips the built-in limit. `request.address` is `ip:port`: strip the port.
- No resource that serves HTTP has a name starting with `client`, `files` or `perf`: those paths win.

## Saving Files

- File names built from input match `^[%w_-]+$` with a length cap.
- `SaveResourceFile(name, path, data, #data)` with exactly that length. It returns `1` or `false`; `false` often means a missing folder: `os.createdir("@resource/data")` first.
- `1` does not prove that the data is on disk: keep a `.bak` of the last good copy, read the file back, and fall back when `json.decode` gives `nil`.
- On Linux `os.rename` returns `nil` on success: read the target instead.
- `io.lines(path)` yields nothing. Split the text of `LoadResourceFile`. Rewrite whole files, never patch in place.
- Every resource can read every file of every other one: a server file is no secret from them.
- Changed `files {}` reach players only after a restart: live data goes by event or state bag.

## Limits

- `{ followLocation = false }` as the sixth argument of `PerformHttpRequest` hands you the redirect instead of following it.
- A request stays open 300 seconds, but only 5 after the last packet or write. A body that comes after its headers leaves 5 seconds for the database work.
- A body above 5 MiB is cut off after the handler ran, without a status. Only `request.setCancelHandler` fires: stop the work there.
- Check every `f:write`: `io.open(path, "w")` on a file of another resource without permission returns a handle that only reads.
- Manifest globs cannot leave anything out and match hidden files: `files { "**/*" }` ships server scripts, `.env` and `.git` to every player. The manifest itself is always shipped, so nothing secret goes into it.
