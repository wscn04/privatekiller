package corpus

// EXPECT: 1
// Third external review: []Record itself does not implement LogValuer.

import "log/slog"

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func audit(records []Record) {
    slog.Info("records", slog.Any("items", records))
}
