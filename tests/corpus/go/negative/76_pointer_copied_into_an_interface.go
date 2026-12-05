package corpus

// EXPECT: 0
// Fourth external review.
import "log/slog"

type Record struct { Password string }

func (r *Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func audit(r *Record) {
    var value any = r
    slog.Info("event", slog.Any("item", value))
}
