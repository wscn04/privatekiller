package corpus

// EXPECT: 1
import "fmt"

type Record struct{ Email string }

func validate(record *Record) error {
	return fmt.Errorf("bad email %s", record.Email)
}
