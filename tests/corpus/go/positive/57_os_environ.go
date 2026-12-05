package corpus

// EXPECT: 1
// The whole process environment holds database passwords and API keys.
import (
	"log"
	"os"
)

func startup() {
	log.Println("env:", os.Environ())
}
