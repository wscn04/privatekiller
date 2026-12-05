package corpus

// EXPECT: 1
// The element variable of a range loop carries the collection's data.
import "log"

func rotate(apiKeys []string) {
	for _, current := range apiKeys {
		log.Print("rotating ", current)
	}
}
