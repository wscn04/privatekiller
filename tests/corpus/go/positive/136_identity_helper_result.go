package corpus

// EXPECT: 1
// Reported by design: a call result is not evidence of the value's type, even when the helper
// returns its argument unchanged (masking is granted on evidence only).
import "log/slog"

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func describe(value Record) Record {
    return value
}

func audit(r Record) {
    slog.Info("event", slog.Any("item", describe(r)))
}
