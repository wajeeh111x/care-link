# CareLink communication upgrade checklist

Status is recorded only after implementation and an actual verification command.

## Phase 1

- [x] Audio calling and bounded WebRTC signaling
- [x] Video calling controls and media-track validation
- [x] TURN credential endpoint (optional relay configuration)
- [x] Persistent call-history schema and API
- [x] Durable message reactions, edit/delete metadata, presence, notifications and conversation preferences APIs
- [ ] Incoming/outgoing ringtones
- [ ] Global incoming-call notifications
- [ ] Browser notification preferences
- [ ] Online/offline presence and last seen
- [ ] Connection-quality statistics, camera switching, minimize/restore

## Phase 2

- [ ] Instagram-inspired messaging layout and navigation
- [ ] Emoji reactions
- [ ] Quoted replies
- [ ] Message edit/copy/delete/unsend
- [ ] Inline image previews and PDF metadata cards
- [ ] Pausable voice recording and waveform playback speeds
- [ ] Message search and result navigation
- [ ] Profile-picture upload and integration
- [ ] Pin/mute/archive conversation preferences
- [ ] Shared media/document gallery
- [ ] Modern composer and emoji picker

## Verification blockers

- Production `DATABASE_URL` is hidden in Vercel and the local clipboard does not
  contain a parseable URL; production revision and migration `r1b2c3d4e567` cannot
  be safely inspected or applied from this workspace.
- Authenticated multi-browser camera/microphone acceptance requires synthetic
  accounts and browser media permissions.
