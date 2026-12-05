package corpus

// EXPECT: 1
// slog.Group nests key/value pairs; the e-mail inside the group is logged.
import "log/slog"

func invite(email string) {
	slog.Info("invite", slog.Group("user", "address", email))
}
