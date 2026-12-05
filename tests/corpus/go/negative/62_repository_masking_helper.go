package corpus

// EXPECT: 0
// A repository helper whose name says it masks; its result is not the secret.
import "log"

func maskKey(key string) string {
	if len(key) < 8 {
		return "****"
	}
	return key[:4] + "****"
}

func boot(shaSecretKey string) {
	log.Printf("SHA Secret Key: %s", maskKey(shaSecretKey))
}
