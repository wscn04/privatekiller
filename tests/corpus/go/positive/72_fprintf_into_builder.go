package corpus

// EXPECT: 1
// Fprintf into a buffer is not a sink itself, but the buffer carries the value into the log.
import (
	"bytes"
	"fmt"
	"log"
)

func describe(email string) {
	var buf bytes.Buffer
	fmt.Fprintf(&buf, "contact=%s", email)
	log.Print(buf.String())
}
