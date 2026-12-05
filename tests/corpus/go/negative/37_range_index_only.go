package corpus

// EXPECT: 0
// With one loop variable over a slice, the variable is the index, not the element.
import "log"

func rotate(apiKeys []string) {
	for position := range apiKeys {
		log.Print("rotating key number ", position)
	}
}
