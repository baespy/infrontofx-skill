# Stock Chat

Only for a server that runs the stock `chat` resource. Read from the FiveM source or measured outside this server; not tested here.

- A slash command nobody registered is posted to everybody as a chat line, arguments included. A mistyped command can show a password or a report to the whole server.
- The stock chat puts the real player name on a message but checks neither the type, the length nor the rate, nor the mode name. Do that in a hook from `exports["chat"]:registerMessageHook`.
- One error inside one hook drops every chat message of the server: check the types first in the hook. `hook.cancel()` does not skip the hooks after it.
- Hooks and modes live in the memory of `chat`. Register them again from `onServerResourceStart` when `chat` starts, behind a flag that is cleared when it stops.
- `seObject` of `registerMode` alone does not keep a channel private: when the resource that registered the mode stops, clients keep the mode and their messages go to everybody. Check the ACE again in a hook owned by a resource that stays up.
- Player text goes in `args` or `params` of `chat:addMessage`: both are escaped. `template` and `chat:addTemplate` are raw HTML.
- To hide a command from the suggestions, restrict it with an ACE. `chat:removeSuggestion` does not last: 500 ms after any resource start chat lists all allowed commands again. Take your own suggestions out in `onResourceStop`, chat does not do it.
