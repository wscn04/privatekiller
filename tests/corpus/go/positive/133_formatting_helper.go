package corpus

// EXPECT: 1
// Fourth external review.
import ("log/slog"; "fmt")

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func describe(value Record) string {
    return fmt.Sprintf("%+v", value)
}

func audit(r Record) {
    slog.Info("event", slog.Any("item", describe(r)))
}
