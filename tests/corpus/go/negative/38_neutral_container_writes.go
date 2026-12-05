package corpus

// EXPECT: 0
// Containers filled only with harmless values.
import "log"

type event struct{ Kind, Source string }

func record(requestID string) {
	details := map[string]string{}
	details["request"] = requestID
	var e event
	e.Kind = "login"
	e.Source = requestID
	log.Print(details, e)
}
