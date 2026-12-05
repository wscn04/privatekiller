package corpus

// EXPECT: 1
// Seventh external review: a local struct's field type is the local Piece visible at its declaration.
import ("log/slog"; "io"; "encoding/json")

type Piece struct { ID int }

func audit(reader io.Reader) {
 type Piece struct { Password string }
 type Envelope struct { Data Piece }
 var r Envelope
 if err := json.NewDecoder(reader).Decode(&r); err != nil { return }
 slog.Info("event", slog.Any("item", r))
}
