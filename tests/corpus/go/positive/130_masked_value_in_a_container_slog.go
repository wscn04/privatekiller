package corpus

// EXPECT: 1
// Fourth external review.
import "log/slog"

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func audit(r Record, password string) {
    slog.Info("event", slog.Any("items", []any{r, password}))
}
