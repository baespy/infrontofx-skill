# Voice

Built-in voice (Mumble) on FiveM Legacy: proximity, radio, phone, instances, mutes. Facts read from the FiveM source, not tested on this server. An existing voice resource stays the owner: use its exports before touching these natives.

## How A Voice Reaches Someone

1. The server sends it to the speaker's channel, or to the selected target.
2. Each listener's client then applies distance or a volume override.

A radio needs both steps: a target, and `MumbleSetVolumeOverrideByServerId(speaker, 1.0)` on every listener while the speaker transmits (`-1.0` when it ends).

## Rules

- Before voice is connected these natives do nothing. Set up on `mumbleConnected`, and once at start when `MumbleIsConnected()` is already true. Voice needs OneSync and the player's voice chat on.
- Restore on **every** `mumbleConnected` and ignore its second argument. Lost each time: target contents, listens, volume overrides, the server mute.
- To renew a listen: remove it, wait more than 500 ms, add it. Both in one tick cancel out.
- Voice ignores routing buckets: an instance gets its own channel.
- Create every channel at server start with `MumbleCreateChannel(id)`. Players already connected cannot use one made later. Leave with `MumbleClearVoiceChannel()`, never with channel 0.
- Range is the smaller of the speaker's input and the listener's output distance. Whisper and shout change only `MumbleSetAudioInputDistance`; output stays at the largest mode. `0.0` means no limit, not silence.
- Targets are 1 to 30 and 0 is the own channel. While a target is chosen, only it hears the speaker, so add nearby players to the radio target too. Contents reach the server every 500 ms: fill the target early and only switch the number on the key.
- When a member leaves, clear the target and add the rest again. A stale entry can reach the next player.
- Submixes need `setr voice_useNativeAudio true`, take a server id, and stay until `-1`. The mixer holds 40 in total: one per effect, never one per player. No override fades per frame.
- `voice_*` settings are `setr` in `server.cfg`.
- A mute or a channel is not security: modified clients can listen. `MumbleSetPlayerMuted` is gone after a voice reconnect, so keep a list in `ServerState` and apply it again every few seconds.
- Nothing is undone when the resource stops: targets, channel, listens, overrides and submixes go in `onResourceStop`.
