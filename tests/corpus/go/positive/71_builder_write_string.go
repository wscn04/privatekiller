package corpus

// EXPECT: 1
// A strings.Builder written to and then logged.
import (
	"log"
	"strings"
)

func describe(password string) {
	var b strings.Builder
	b.WriteString("user=x ")
	b.WriteString(password)
	log.Print(b.String())
}
