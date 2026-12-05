package corpus

// EXPECT: 1
// A neutral struct filled field by field; the secret goes in before three more writes.
import "log"

type event struct {
	Kind, Value, Source, Region string
}

func record(token string) {
	var e event
	e.Value = token
	e.Kind = "login"
	e.Source = "api"
	e.Region = "eu"
	log.Printf("%+v", e)
}
