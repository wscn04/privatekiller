package corpus

// EXPECT: 1
// Third external review: fmt formats the fields before slog receives the string.

import ("log/slog"; "fmt")

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func audit(r Record) {
    slog.Info("record", slog.Any("item", fmt.Sprintf("%+v", r)))
}
