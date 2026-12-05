package corpus

// EXPECT: 0
// A type that implements slog.LogValuer decides its own log representation. The company Go
// logging toolkit (gaming-services-backend-toolkit/logging-go-toolkit-library) recommends this
// for masking, so logging the whole value is the author's explicit choice, not a leak.
import "log/slog"

type Account struct {
	ID    string
	Email string
}

func (a Account) LogValue() slog.Value {
	return slog.GroupValue(slog.String("id", a.ID))
}

func audit(a Account) {
	slog.Info("user logged in", "user", a)
}
