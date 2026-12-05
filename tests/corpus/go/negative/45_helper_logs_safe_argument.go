package corpus

// EXPECT: 0
// The logging helper only ever receives an identifier.
import "log"

func logValue(value string) {
	log.Print("value ", value)
}

func ship(orderID string) {
	logValue(orderID)
}
