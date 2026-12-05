package corpus

// EXPECT: 0
// Encoding a harmless identifier stays harmless.
import (
	"encoding/base64"
	"log"
)

func cursor(orderID string) {
	log.Print(base64.URLEncoding.EncodeToString([]byte(orderID)))
}
