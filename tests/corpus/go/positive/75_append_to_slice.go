package corpus

// EXPECT: 1
// append keeps the appended element in the slice.
import "log"

func collect(token string) {
	values := []string{"a"}
	values = append(values, token)
	log.Print(values)
}
