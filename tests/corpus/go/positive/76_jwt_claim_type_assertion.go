package corpus

// EXPECT: 1
// A type assertion keeps the asserted value: JWT claims are usually read this way.
import "log"

func audit(claims map[string]interface{}) {
	log.Print("user ", claims["email"].(string))
}
