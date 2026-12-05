package corpus

// EXPECT: 1
// Fourth external review.
import "log/slog"

type Record struct { Password string }

func (r Record) LogValue() slog.Value {
    return slog.StringValue("redacted")
}

func collect(r Record) []Record {
    return []Record{r}
}

func audit(r Record) {
    var records []Record = collect(r)
    slog.Info("event", slog.Any("items", records))
}
