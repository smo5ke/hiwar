# No external notifications

No FCM, push provider, notification channels, POST_NOTIFICATIONS request, launcher badge updates or notification-producing foreground service in MVP. When app is visible and unlocked, maintain authenticated connection and synchronize; disconnect on lock or background according to lifecycle. On next open, retrieve pending encrypted messages. Unread counters and security alerts exist inside the app only.

Android can suspend or terminate background processes. Incoming calls while closed are not supported; initial calls, when added, must remain in foreground if background operation requires notification. Do not bypass OS restrictions or hide required indicators. Android system-generated camera/microphone privacy indicators are outside application control and must remain visible.

Acceptance: inspect manifest and dependencies; test notification shade, lock screen, launcher badges, force-stop, Doze, backgrounding and reconnect on physical Android devices. No such runtime tests have yet been performed.

Reference: https://developer.android.com/develop/background-work/services
