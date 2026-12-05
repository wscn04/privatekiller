package corpus

// EXPECT: 1
// Fourth external review.
import "log/slog"

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func audit(r Record) {
    slog.Info("event", slog.Any("item", struct { Item Record }{Item: r}))
}
