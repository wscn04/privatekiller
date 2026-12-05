package corpus

// EXPECT: 1
// switch v := x.(type): v holds x in every clause.
import "log"

func audit(password any) {
	switch v := password.(type) {
	case string:
		log.Print(v)
	}
}
