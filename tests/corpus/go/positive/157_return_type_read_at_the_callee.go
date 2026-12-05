package corpus

// EXPECT: 1
// Eighth external review: load's Record is read at load's declaration, not as the caller's local Record.
import "log"

type Record struct { Password string }

func load(read func() string) Record { return Record{read()} }

func audit(read func() string) {
 type Record struct { ID int }
 _ = Record{}
 r := load(read)
 log.Print(r)
}
