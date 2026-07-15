# Privacy implementation notes

Mana Koratlagudem stores account, profile, social, media, notification, and message data in the configured MongoDB-backed API so village members can use the same account across devices.

- Passwords are hashed with bcrypt; plaintext passwords are never stored.
- Android stores the signed session token in app-private preferences.
- Media selection uses Android's system picker and uploads only the item explicitly selected.
- Sharing uses Android's system share sheet only after the member taps Share.
- The app requests internet access but does not request contacts, precise location, microphone, camera, or broad storage permissions.
- MongoDB GridFS stores uploaded media; Render's ephemeral filesystem is not used for resident content.
- Report records are persisted for moderator review.

Before public launch, publish final legal privacy, retention, deletion, child-safety, community standards, and support policies. Configure restricted Atlas credentials and network access, monitor security events, and establish a documented moderation and appeal process.
