package corpus

// EXPECT: 1
import "log"

func warn(email string) {
	log.Printf("user %s not found", email)
}
