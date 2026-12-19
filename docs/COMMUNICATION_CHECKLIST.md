# CareLink communication upgrade checklist

Status is recorded only after implementation and an actual verification command.

## Phase 1

- [x] Audio calling and bounded WebRTC signaling
- [x] Video calling controls and media-track validation
- [x] TURN credential endpoint (optional relay configuration)
- [x] Persistent call-history schema and API
- [x] Durable message reactions, edit/delete metadata, presence, notifications and conversation preferences APIs
- [x] Incoming/outgoing/connected call tones (Web Audio, browser-gesture dependent)
- [ ] Global incoming-call notifications (messaging workspace only; layout-wide overlay remains)
- [ ] Browser notification preferences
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
- [ ] Profile-picture upload and integration
- [x] Pin/mute/archive conversation preferences
- [x] Shared media/document gallery with authorization through conversation APIs
- [x] Composer attachment and emoji picker

## Verification blockers

- Production `DATABASE_URL` is hidden in Vercel and the local clipboard does not
  contain a parseable URL; production revision and migration `r1b2c3d4e567` cannot
  be safely inspected or applied from this workspace.
- Authenticated multi-browser camera/microphone acceptance requires synthetic
  accounts and browser media permissions.
