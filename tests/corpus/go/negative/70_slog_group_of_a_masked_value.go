package corpus

// EXPECT: 0
// Third external review: slog resolves the nested LogValuer.

import "log/slog"

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func audit(r Record) {
    slog.Info("record", slog.Group("group", slog.Any("item", r)))
}
