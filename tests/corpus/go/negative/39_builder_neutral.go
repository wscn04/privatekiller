package corpus

// EXPECT: 0
// A builder with harmless content.
import (
	"log"
	"strings"
)

func describe(orderID string) {
	var b strings.Builder
	b.WriteString("order=")
	b.WriteString(orderID)
	log.Print(b.String())
}
