# CareLink communication upgrade checklist

Status is recorded only after implementation and an actual verification command.

## Phase 1

- [x] Audio calling and bounded WebRTC signaling
- [x] Video calling controls and media-track validation
- [x] TURN credential endpoint (optional relay configuration)
- [x] Persistent call-history schema and API
- [x] Durable message reactions, edit/delete metadata, presence, notifications and conversation preferences APIs
- [x] Incoming/outgoing/connected call tones (Web Audio, browser-gesture dependent)
- [x] Incoming call overlay and answer/decline actions in both authenticated workspace layouts.
- [x] Persistent message and call sound preferences, browser permission, appointment reminders, and do not disturb.
- [x] Missed-call history and generic notification events for expired offers.
- [x] Connection quality derived from selected ICE RTT and inbound audio jitter and packet loss.
- [x] Online/offline presence updates for authorized conversations
- [x] Camera enable/disable and front/rear switching; minimize/restore call dialog

## Phase 2

- [x] Instagram-inspired two-column messaging layout and mobile navigation
- [x] Emoji reactions and double-click heart reaction
- [x] Quoted replies
- [x] Message edit/copy/delete
- [x] Inline image previews and PDF metadata cards
- [x] Pausable voice recording, preview, waveform and playback speed controls
- [x] Message search
- [x] Profile picture preview, crop, replacement and removal. Avatars are available through the authenticated API in workspace navigation, appointment views, messaging, calls and doctor discovery.
- [x] Pin/mute/archive conversation preferences
- [x] Shared media/document gallery with authorization through conversation APIs
- [x] Composer attachment and emoji picker

## Verification blockers

- Apply migrations through `u4e5f6a7b890` to the verified production Neon connection.
  Existing routes use their existing user schema. Communication settings depend on
  the new table.
- While a call is active, workspace links open a separate tab so the media
  connection stays in its original tab. Reloading or closing that tab ends the call.
- One visible workspace tab claims each incoming call through Web Locks when
  available. Browsers may suppress sounds until the user interacts with the page.
- Browser alerts and 30-minute appointment reminders run while CareLink is open.
- Two-browser audio/video and mobile layout acceptance require synthetic accounts.
