package corpus

// EXPECT: 0
// A harmless claim read by type assertion.
import "log"

func audit(claims map[string]interface{}) {
	log.Print("subject ", claims["sub_id"].(string))
}
