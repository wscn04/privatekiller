package corpus

// EXPECT: 0
// In Go services `address` is a network address, not a postal one.
import "log"

func serve(address string) {
	log.Printf("gRPC server address: %s", address)
}
