package corpus

// EXPECT: 1
// base64 is an encoding, not a mask: the logged value decodes back to the password.
import (
	"encoding/base64"
	"log"
)

func store(password string) {
	log.Print(base64.StdEncoding.EncodeToString([]byte(password)))
}
