package corpus

// EXPECT: 0
// A masking helper that returns a constant.
import "log"

func mask(value string) string {
	_ = value
	return "***"
}

func login(token string) {
	log.Print("token ", mask(token))
}
