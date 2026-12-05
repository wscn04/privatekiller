package corpus

// EXPECT: 1
// Third external review: the first attribute contains the password.

import "log/slog"

func audit(password string) {
    slog.Info("event", slog.Group("group",
        slog.String("value", password),
        slog.String("state", "ok"),
    ))
}
