package corpus

// EXPECT: 1
// Self-masking covers the whole value only; reading the field directly bypasses LogValue.
import "log/slog"

type Account struct {
	ID    string
	Email string
}

func (a Account) LogValue() slog.Value {
	return slog.GroupValue(slog.String("id", a.ID))
}

func audit(a Account) {
	slog.Info("user logged in", "email", a.Email)
}
