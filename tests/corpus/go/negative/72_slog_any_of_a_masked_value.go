package corpus

// EXPECT: 0
// Third external review: a direct Record implements LogValuer.

import "log/slog"

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func audit(r Record) {
    slog.Info("record", slog.Any("item", r))
}
