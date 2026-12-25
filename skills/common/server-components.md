# Native Server Components

Only when somebody wants to add a compiled component through `components.json`. Read from the FiveM source or measured outside this server; not tested here.

- A component is a library plus a JSON file next to `FXServer` and one line in `components.json`. Taking the line out removes it. It is loaded only when the whole process starts, not by a resource restart and not by Restart in txAdmin.
- Never replace the official `citizen-server-impl` library with one built from the public source: the licence check fails and the server does not start.
- A component fits one artifact. It is built from exactly the commit in the artifact's address and rebuilt for every update, because a changed class layout damages memory without an error message.
- A careful component compares the build ids of the libraries it relies on and refuses to load when they differ. Ask for that before using one from somebody else.
- The txAdmin process loads the same components but never creates a game server, so everything a component sets up in `OnServerCreate` is missing there. Code without that check crashes txAdmin with SIGSEGV before the first log line, and going back to an older artifact does not help: take the line out of `components.json`.
- Without a licence key no resource ever starts, so a test without a key shows only that the component loads.
